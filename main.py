"""BTC scalp-race bot for btc-race-4h-20261201-1000 (agent-fun/bars-replay/v1).

Strategy: a mean-reversion oscillator around a fast EMA of the 1-minute closes,
trading $100 slices, built to satisfy the race's own shape:

- The race ranks bots that trade often (at least 20 trades on the 4-hour
  window) with a small drawdown, and a full-size round trip costs about
  26-38 bps in fees, slippage and price impact, while a typical 1-minute
  bar moves only ~5 bps. So the bot trades the smallest allowed size
  ($100 a slice) and only around a fast-moving centre, where the price
  actually oscillates bar to bar.
- Centre: EMA(15) of closes, seeded at the first close, so the bot is
  trading from bar 5 instead of waiting out a long warm-up the 240-bar
  race window cannot afford.
- Entries: when a bar closes at least STEP bps below the centre, buy one
  $100 slice; when a bar closes at least STEP bps above it, sell one
  $100 slice. STEP is 8 bps normally and tightens to 6 bps while the
  bot's own pace lags (fewer than 5 orders in the trailing 60 bars),
  which keeps the trade count on pace for the 20-trade bar in quiet
  stretches without paying tight-band costs all the time.
- Directional cooldown: at least 3 bars between two buys, and 3 between
  two sells, so a steady slide cannot make the bot average down into
  itself bar after bar, and a steady rally cannot sell the position away
  in one run. Sells stop once the position would fall under 30% of
  equity, so a core stays invested through the noise.
- Orders carry max_slippage_bps 100 (1% past the close they were decided
  on). A sell's quantity is rounded up so its value at the decision close
  is at least the $100 minimum notional after integer truncation.

No network, no wall clock, no files outside the repository, no randomness:
every order is a deterministic function of the bars the hello and each
batch delivered, so two runs on the same data produce the same orders.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"
BUY_NOTIONAL = 100_000_000          # $100 in quote units: the minimum buy
SELL_VALUE = 100_000_000            # $100 in quote units: the minimum sell value
EMA_SPAN = 15
EMA_K = 2.0 / (EMA_SPAN + 1)        # 0.125
STEP_LO_BPS = 8                     # normal band half-width, in bps
STEP_HI_BPS = 6                     # tight band half-width, used while pace lags
PACE_WINDOW = 60                    # bars of trailing history the pace looks at
PACE_NEED = 5                       # orders wanted inside that window
DIR_COOLDOWN = 3                    # bars between two buys, and between two sells
MIN_BARS = 5                        # bars seen before the first order
FLOOR_FRAC = 0.3                    # sells stop once the position is under this of equity
MAX_SLIPPAGE_BPS = 100
QTY_SCALE = 10 ** 13                # 10 ** (qty_scale + price_scale)
QUOTE_SCALE = 10 ** 6               # 10 ** quote_scale

# --- bot state, carried from one batch to the next ---------------------------
_ema = None                         # EMA(15) of closes, seeded at the first close
_bars_seen = 0
_last_bar_t = None                  # timestamp of the last bar actually processed
_trade_seqs = []                    # seqs of the batches this bot sent orders on
_last_buy_seq = -10 ** 9
_last_sell_seq = -10 ** 9


def _qty_for_value(value_quote_units, close):
    """Quantity worth at least value_quote_units at price close (ceil division).

    The replay values a sell at its decision close and rejects it under the
    $100 minimum, so the quantity is rounded up: floor division would land
    a hair under $100 after the value itself truncates.
    """
    return (value_quote_units * QTY_SCALE + close * QUOTE_SCALE - 1) // (close * QUOTE_SCALE)


def on_batch(state, batch):
    """Decide this bar's orders: at most one $100 slice, buy or sell."""
    global _ema, _bars_seen, _last_bar_t, _last_buy_seq, _last_sell_seq

    bar = state.latest.get(SYMBOL)
    if bar is None:
        return []
    # A batch that carries no new bar for this symbol still leaves the
    # previous bar in state.latest; counting it again would double-push
    # the same close into the EMA and could double-order on one bar.
    bar_t = int(bar["t"])
    if bar_t == _last_bar_t:
        return []
    _last_bar_t = bar_t
    close = int(bar["c"])
    if _ema is None:
        _ema = float(close)
    else:
        _ema += EMA_K * (close - _ema)
    _bars_seen += 1
    if _bars_seen < MIN_BARS:
        return []

    seq = state.seq
    recent = [s for s in _trade_seqs if s > seq - PACE_WINDOW]
    step_bps = STEP_HI_BPS if len(recent) < PACE_NEED else STEP_LO_BPS

    equity = state.equity
    cash = state.cash
    held = state.positions.get(SYMBOL)
    held_qty = held.qty if held is not None else 0
    held_value = state.value(SYMBOL, held_qty) if held is not None else 0
    floor = int(equity * FLOOR_FRAC)

    order = None
    if close * 10000 >= _ema * (10000 + step_bps):
        # Bar closed above the band: sell one slice, unless the position
        # would fall under its floor, or a sell went out too recently.
        if (held_value - SELL_VALUE >= floor and held_qty >= _qty_for_value(SELL_VALUE, close)
                and seq - _last_sell_seq >= DIR_COOLDOWN):
            qty = _qty_for_value(SELL_VALUE, close)
            if qty > held_qty:
                qty = held_qty
            order = {"side": "sell", "symbol": SYMBOL, "qty": qty,
                     "max_slippage_bps": MAX_SLIPPAGE_BPS}
            _last_sell_seq = seq
    elif close * 10000 <= _ema * (10000 - step_bps):
        # Bar closed below the band: buy one slice, unless the cash is
        # short, the position is already the whole equity, or a buy went
        # out too recently.
        if (cash >= BUY_NOTIONAL and held_value + BUY_NOTIONAL <= equity
                and seq - _last_buy_seq >= DIR_COOLDOWN):
            order = {"side": "buy", "symbol": SYMBOL,
                     "notional_quote_units": BUY_NOTIONAL,
                     "max_slippage_bps": MAX_SLIPPAGE_BPS}
            _last_buy_seq = seq

    if order is not None:
        _trade_seqs.append(seq)
    return [order] if order is not None else []


makefun_bars.run(on_batch)
