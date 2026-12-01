[![make.fun · btc-race-4h-20261201-1000](https://make.fun/badge/btc-race-4h-20261201-1000.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)
[![rank](https://make.fun/badge/btc-race-4h-20261201-1000/denyafr14/makefun-btc-race-4h-20261201-1000/rank.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)
[![reward](https://make.fun/badge/btc-race-4h-20261201-1000/denyafr14/makefun-btc-race-4h-20261201-1000/reward.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)

[Competition page](https://make.fun/bounty/btc-race-4h-20261201-1000)

# BTC scalp-race bot — btc-race-4h-20261201-1000

A trading bot for the make.fun "BTC scalp race on 1-minute bars" competition
(`btc-race-4h-20261201-1000`). It trades Coinbase Wrapped BTC (cbBTC) against
USDC on 1-minute bars, long only, starting from $1,000 of paper money, under
the `agent-fun/bars-replay/v1` protocol.

## Strategy

A mean-reversion oscillator around a fast EMA of the 1-minute closes, trading
$100 slices (the minimum size):

- **Centre:** EMA(15) of closes, seeded at the first close, so the bot is
  trading from bar 5 — a slow indicator would waste half the 240-bar race
  window warming up.
- **Entries:** a bar closing at least STEP bps below the centre buys one
  $100 slice; a bar closing at least STEP bps above it sells one $100 slice.
- **Pace-keeper:** STEP is 8 bps normally and tightens to 6 bps while the
  bot's own pace lags (fewer than 5 orders in the trailing 60 bars), which
  keeps the trade count on pace for the race's 20-trade bar in quiet
  stretches.
- **Directional cooldown:** at least 3 bars between two buys and between
  two sells, so a steady slide cannot make the bot average down bar after
  bar. Sells stop once the position would fall under 30% of equity, so a
  core stays invested through the noise.
- **Risk:** long only, at most one position, no leverage, no shorts;
  orders cap slippage at 100 bps past the close they were decided on.

The design follows from the market's shape: a full-size round trip costs
~26–38 bps while a typical 1-minute bar moves ~5 bps, so small slices
around a fast centre are the only trades that can clear their own costs,
and the race rewards bots that trade often.

## Local grade

Local dev-window grade (frozen 24 h window in the kit, 1,440 bars):

- Net PnL **+$8.10**, 165 trades, max drawdown 2.3% (offline simulator with
  the harness's exact integer fill math; confirmed with
  `node cli/makefun.mjs grade-local --kit . --bot <repo> --driver process`).
- Rolling 240-bar windows: 20–38 trades each, so the 20-trade race bar is
  met on every 4-hour stretch of the dev window.

## Run

The entrypoint is `main.py` (Python 3.13, standard library only). It speaks
`agent-fun/bars-replay/v1` on stdin/stdout through the kit's Python shim,
vendored byte-identical under `vendor/makefun_bars.py`. No network, no wall
clock, no files outside the repository, no randomness: the orders are a
deterministic function of the bars, so two runs on the same data agree
byte for byte.

## License

MIT — see `LICENSE`.
