# BTC Race 24h — Momentum Rider

Entry for [make.fun's "Race a BTC trading bot live for 24 hours"](https://make.fun/bounty/btc-race-24h-20261130-0200) (`btc-race-24h-20261130-0200`).

A Python 3.13, standard-library-only bot that trades cbBTC/USDC on
1-minute on-chain bars via the `agent-fun/bars-replay/v1` protocol
(`main.py`, with the kit's SDK shim vendored byte-for-byte under
`vendor/makefun_bars.py`).

## Strategy

Trade rarely, ride the few real bursts. The dev window is choppy
(24.6% flat bars, ~7 bps of 1-minute noise) and a full-size round trip
costs ~26 bps, so fast signals and scalps bleed fees. This bot:

- **Buys** 100% of cash when the 30-minute close return is ≥ +0.50%
  **and** the close is above the 120-minute EMA (a burst inside an
  uptrend, not a bounce inside a downtrend).
- **Sells** on a trailing stop 0.85% below the highest close since
  entry, with a hard stop 1.50% below the entry close as a crash guard.
  No profit target — the trailing stop is what lets a +2% run pay.
- Sends no new entries in the last 20 bars and no orders on the final
  batch.

## Dev-window grade (frozen 24h window, kit `grade-local`)

| Metric | Value |
|---|---|
| Net PnL | **+$22.60** |
| Trades (filled orders) | 2 (one round trip: buy bar 794, sell bar 1347) |
| Max drawdown | -1.13% |
| Fees | $0.81 |
| Net PnL at 2× fees | +$21.38 |
| Per-6h-block PnL | $0.00 / $0.00 / +$18.77 / +$4.09 |
| Rejected orders | 0 |
| Determinism | two `grade-local` runs, byte-identical action logs |

The numbers are flat across the neighbourhood (30-min threshold
0.40–0.60%, trailing stop 0.85–1.00% all land at +$21 to +$24), so the
edge is the shape — few, wide, trend-filtered trades — not a tuned
constant.

## Run it

```sh
node <kit>/cli/makefun.mjs grade-local --kit <kit> --bot . --driver process
```

## License

MIT — see `LICENSE`.
