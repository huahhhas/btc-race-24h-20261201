# Tuning log — btc-race-24h-20261201-1800

Dev window: 1,440 one-minute CBBTC bars, BTC +2.87% over the window,
1-min log-return stdev ~7.25 bps, 145 flat bars.

Method: an offline simulator replicating the documented fill model
(4 bps fee, 2 bps slippage, constant-product impact 1 + a/D against the
fill bar's o_depth, fill at next bar's open, final flatten at last close)
drove the bot for coarse tuning; every shortlisted config was then verified
with the kit's `grade-local`. The simulator matched grade-local exactly on
the final config (+13.8609 vs +13.860880 USDC).

Key data findings that shaped the strategy:
- 1-min returns are positively autocorrelated at lag 1 (+0.12): no fast
  mean reversion. A deep dip (z <= -2 vs the 20-bar mean) reverts only
  ~+10 bps in the next 15 min and ~+23 bps in 60 min — below the ~20 bps
  round-trip cost for small tranches. Exiting at the mean loses money.
- Letting positions ride the reversion (min hold 60–90 bars, exit at
  z >= +1.0/+1.5) is what clears the cost: the reversion plus the drift
  over 90+ minutes is ~30 bps gross per trade.
- A trend filter (only buy when close >= 60/120-bar SMA) and a prior-return
  filter both hurt: they block the very dip entries that make money, trading
  dev profit for downtrend protection ~1:1. Both were tried and dropped.
- Robustness was checked on a mirrored (log-inverted) copy of the dev
  window, a -2.79% downtrend with identical volatility structure. The
  chosen config loses -$17.90 there vs -$25.19 for the highest-dev config,
  at a dev cost of $3.45 — the better expected value across drift signs.

## Simulator grid results (offline, dev window only)

| Config (W / ZB / Z_STEP / Z_EXIT / MIN_HOLD / STOP) | Net PnL | Trades | Max DD |
|---|---|---|---|
| v1: 20 / -0.9 / 0.5 / 0.0 / 0 / 0.97 | -54.17 | 111 | 5.64% |
| grid best (fast exit): 20 / -2.0 / 0.8 / 1.0 / 0 / 0.99 | +0.19 | 47 | 0.66% |
| 20 / -1.5 / 0.8 / 1.5 / 90 / 0.99 | +17.31 | 35 | 1.13% |
| 20 / -2.0 / 0.5 / 1.5 / 60 / 0.99 | +17.24 | 31 | 0.79% |
| 20 / -1.5 / 0.5 / 1.5 / 90 / 0.99 | +16.65 | 37 | 1.69% |
| **chosen: 20 / -1.75 / 0.8 / 1.5 / 90 / 0.98** | **+13.86** | **29** | **1.08%** |

(TRANCHES=4, MAX_HOLD_BARS=240 throughout. Full grids in the builder's
scratch scripts; only the shortlist is recorded here.)

## grade-local verification (ground truth)

Command (run from inside the kit dir):

```
node cli/makefun.mjs grade-local --kit . --bot /home/hatch/workspace/makefun/bountyhawk/btc-race-24h-20261201-build --driver process
```

Note: this machine has no docker and no python3.13 on PATH by default;
grade-local's process driver needs python3.13, so a standalone CPython
3.13.18 was installed at `~/workspace/makefun/bountyhawk/py313/` and
symlinked as `/usr/local/bin/python3.13` for the grading runs. The bot
itself uses only the standard library and runs under the pinned Python
3.13 in the grader's sandbox.

Run 1 (final config):
- net PnL **+13.860880 USDC** (return 0.013860880), 29 trades, win rate 0.70,
  max drawdown 0.010785066, exposure 0.290, Sharpe 0.034, 0 rejected
- fees 3.844464 USDC; net PnL at 2x fees +10.012135 USDC
- guardrails met (trades ok, symbols ok, drawdown ok)
- action_log_sha256 e3017860f4362dfb630294acf5b33cc797369033e65ef3a24be4860a5ba4bd04
- result_sha256 ca7d2679c7f2cba4cab18e13579e73a0aa676d940a98ab91448d043e38494801
- L1 regrade reproduced byte for byte

Run 2 (determinism check, same command): identical net PnL, identical
action_log_sha256 and result_sha256. Deterministic.

Dev gate: PASS with margin — PnL +13.86 > 0, 29 trades >= 20, max DD 1.08% <= 25%.
