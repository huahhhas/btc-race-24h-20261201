[![make.fun · btc-race-24h-20261201-1800](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![rank](https://make.fun/badge/btc-race-24h-20261201-1800/huahhhas/btc-race-24h-20261201/rank.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![reward](https://make.fun/badge/btc-race-24h-20261201-1800/huahhhas/btc-race-24h-20261201/reward.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)

# Deep-Dip Bollinger Bot — BTC 24h Race

A mean-reversion trading bot for the make.fun BTC 24h race (`btc-race-24h-20261201-1800`).
It trades Coinbase Wrapped BTC (CBBTC) against USDC on 1-minute bars, long only,
starting from 1,000 USDC of paper money, speaking `agent-fun/bars-replay/v1`
over stdin/stdout (`python3 -P -s main.py`, standard library only).

## Strategy

Bollinger deep-dip mean reversion, written from scratch:

- Keep the last 20 one-minute closes; compute their mean and population
  standard deviation. `z = (close - mean) / std` measures how far the price
  has dipped below its recent mean, in units of recent volatility.
- **Entry:** scale in, in up to 4 equal tranches of 25% of equity, as the dip
  deepens — tranche *k* is wanted once `z` falls to `-1.75 - 0.8k`. Each bar
  the bot buys the gap between the wanted weight and the weight it holds, so
  a rejected buy is retried on the next bar.
- **Exit:** sell the whole position when the price has reverted well past the
  mean (`z >= +1.5`) after holding at least 90 bars, when the position falls
  to 98% of its cost (stop-loss), or after 240 bars without a reversion.
- The long minimum hold is deliberate: on 1-minute bars a dip reverts slowly
  (tens of minutes), and exiting at the mean pays the ~20 bps round-trip
  cost for only ~10 bps of move. Letting the position ride the reversion is
  what clears the cost.
- No trading during warm-up batches, no new buys in the last 40 bars of the
  window, no spending more cash than held, max slippage 200 bps per order.

## Dev-window result (grade-local, kit dev window, 1,440 bars)

- **Net PnL: +13.860880 USDC** (return +1.386%)
- 29 trades, win rate 70%, max drawdown 1.08%, fees 3.84 USDC
- 0 rejected orders; guardrails met; two executions reproduced byte for byte
  (deterministic)

See `TUNING.md` for the tuning log.

## Files

- `main.py` — the bot (entrypoint)
- `vendor/makefun_bars.py` — byte-identical copy of the kit's Python SDK shim
- `TUNING.md` — grade-local tuning log
- `LICENSE` — MIT
