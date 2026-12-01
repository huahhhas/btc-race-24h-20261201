"""Bollinger deep-dip mean-reversion bot for the BTC 24h race (agent-fun/bars-replay/v1).

Strategy, written from scratch:
  - Track the last W one-minute closes of CBBTC; compute their mean and population
    standard deviation (a Bollinger band of W closes).
  - z = (close - mean) / std measures how far the price has dipped below its
    recent mean, in units of recent volatility.
  - Entry: target weight grows as the dip deepens: tranche k (of TRANCHES equal
    tranches of equity) is wanted once z falls to Z_BUY_FIRST - k * Z_STEP.
    Each bar the bot buys the gap between the wanted weight and the weight it
    already holds, so a rejected buy is simply retried on the next bar.
  - Exit the whole position when the price has reverted well past the mean
    (z >= Z_EXIT) after at least MIN_HOLD_BARS bars, when the position falls
    to STOP_LOSS of its cost, or after MAX_HOLD_BARS bars without a reversion.
    The long minimum hold is deliberate: on 1-minute bars the dip reverts
    slowly (tens of minutes), and exiting at the mean pays the ~20 bps
    round-trip cost for only ~10 bps of move; letting the position ride the
    reversion plus the drift is what clears the cost.
  - Never trade during warm-up batches, never buy in the last bars of the
    window (a position opened there would be flattened almost immediately at
    a loss to fees), and never spend more cash than held.

Deterministic: pure arithmetic on the closes seen so far; no randomness, no
clock, no files, no environment. The only float operations are in a fixed
order, so two runs on the same bars produce byte-identical replies.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars

SYMBOL = "CBBTC"

# --- strategy parameters (tuned on the dev window with grade-local) ---
W = 20                 # Bollinger window, in bars
Z_BUY_FIRST = -1.75    # z at which the first tranche is wanted
Z_STEP = 0.8           # extra z-depth per additional tranche
TRANCHES = 4           # tranches per dip (4 x 25% = up to 100% of equity)
Z_EXIT = 1.5           # z at which the whole position is sold (well past the mean)
MIN_HOLD_BARS = 90     # do not exit on reversion before holding this many bars
STOP_LOSS = 0.98       # sell all if position value falls to this share of cost
MAX_HOLD_BARS = 240    # sell all if held this many bars without a reversion
MIN_REL_STD = 0.0004   # only trade when std/mean is at least this (skip dead-flat tape)
MAX_SLIPPAGE_BPS = 200
NO_BUY_AFTER_SEQ = 1400  # window is 1440 bars; do not open near the end


class DeepDipBot:
    def __init__(self):
        self.closes = []        # float closes in USDC, oldest first
        self.hold_since = None  # seq at which the current position was opened

    def _band(self):
        """(mean, std) of the last W closes, or (None, None) before W bars."""
        if len(self.closes) < W:
            return None, None
        window = self.closes[-W:]
        mean = sum(window) / W
        var = sum((x - mean) * (x - mean) for x in window) / W
        return mean, var ** 0.5

    def _target_tranches(self, z):
        target = 0
        for k in range(TRANCHES):
            if z <= Z_BUY_FIRST - k * Z_STEP:
                target = k + 1
        return target

    def on_batch(self, state, batch):
        if state.warming_up:
            return []
        bar = None
        for b in batch["bars"]:
            if b["symbol"] == SYMBOL:
                bar = b
                break
        if bar is None:
            return []

        price_scale = state.symbols[SYMBOL]["price_scale"]
        close = int(bar["c"]) / (10 ** price_scale)
        self.closes.append(close)
        if len(self.closes) > 400:
            del self.closes[:-400]

        mean, std = self._band()
        if mean is None or std is None or std <= 0:
            return []
        z = (close - mean) / std

        held = state.positions.get(SYMBOL)
        qty = held.qty if held else 0
        cost = held.cost if held else 0
        min_notional = int(state.hello["fees"]["min_notional_quote_units"])

        if qty > 0:
            if self.hold_since is None:
                self.hold_since = state.seq
            value = state.value(SYMBOL, qty)
            held_bars = state.seq - self.hold_since
            # --- exit checks: reverted past the mean, stop-loss, or stale hold ---
            stop = value * 1000 <= cost * int(STOP_LOSS * 1000)
            reverted = held_bars >= MIN_HOLD_BARS and z >= Z_EXIT
            stale = held_bars >= MAX_HOLD_BARS
            if stop or reverted or stale:
                self.hold_since = None
                return [{
                    "side": "sell", "symbol": SYMBOL, "qty": qty,
                    "max_slippage_bps": MAX_SLIPPAGE_BPS,
                }]
            # --- scale in deeper while the dip deepens ---
            if std / mean >= MIN_REL_STD and state.seq < NO_BUY_AFTER_SEQ:
                target = self._target_tranches(z)
                want_value = target * state.equity // TRANCHES
                if want_value > value:
                    spend = want_value - value
                    if spend > state.cash:
                        spend = state.cash
                    if spend >= min_notional:
                        return [{
                            "side": "buy", "symbol": SYMBOL,
                            "notional_quote_units": spend,
                            "max_slippage_bps": MAX_SLIPPAGE_BPS,
                        }]
            return []

        # --- flat: look for a dip to buy ---
        self.hold_since = None
        if std / mean < MIN_REL_STD or state.seq >= NO_BUY_AFTER_SEQ:
            return []
        target = self._target_tranches(z)
        if target <= 0:
            return []
        spend = target * state.equity // TRANCHES
        if spend > state.cash:
            spend = state.cash
        if spend < min_notional:
            return []
        self.hold_since = state.seq
        return [{
            "side": "buy", "symbol": SYMBOL,
            "notional_quote_units": spend,
            "max_slippage_bps": MAX_SLIPPAGE_BPS,
        }]


def main():
    bot = DeepDipBot()
    makefun_bars.run(bot.on_batch)


if __name__ == "__main__":
    main()
