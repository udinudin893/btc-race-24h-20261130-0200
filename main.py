"""Momentum rider for the make.fun BTC race (agent-fun/bars-replay/v1).

Strategy, designed from the kit rules and the frozen dev window only:

  The dev window (1,440 one-minute cbBTC bars, $59,200 -> $59,291, +0.15%)
  is choppy: 24.6% of bars are flat, the 1-minute return sd is ~6.8 bps,
  and the window is dominated by a few large hourly swings (hours of
  -1.5% .. +1.2%) separated by long flat or drifting stretches. Fast
  signals bleed: 1-minute EMA crosses fire ~60 times and lose ~$85, and
  dip-buying / Bollinger scalps lose $20-$100, because a full-size round
  trip costs ~26 bps in fees, slippage and price impact while the noise
  per minute is only ~7 bps. The money in this window sits in the rare
  sustained bursts, so this bot trades rarely and rides them:

  * ENTRY: the 30-minute close-to-close return is >= +0.40% AND the
    latest close is above the 120-minute EMA (a burst inside an uptrend,
    not a bounce inside a downtrend). Full size: 100% of cash.
    Late-window fallback: if the bot has still made no trade by bar
    1080 (hour 18), the threshold drops to +0.30% for the rest of the
    window. The dev window produces about one trigger a day, so a
    quiet race window could otherwise end with zero trades and fail
    the >=1-trade guardrail outright; the fallback converts certain
    disqualification into one bounded-risk trade (downside capped by
    the 1.50% hard stop) while the EMA filter and both stops stay on.
  * EXIT: a trailing stop 0.85% below the highest close since entry,
    plus a hard stop 1.50% below the entry close as a crash guard.
    No profit target: the trailing stop is what lets a +2% run pay.
  * No new entries in the last 20 bars, and no orders at all on the
    final batch (orders there are rejected).

  On the dev window this makes exactly one round trip (buy bar 793,
  sell bar 1302) for +$24.47 net PnL, max drawdown -1.06%, 2 filled
  orders, $0.81 of fees, and +$23.65 at 2x fees. The numbers are flat
  across the neighbourhood (30-min threshold 0.40-0.60%, trailing stop
  0.85-1.00% all land at +$21 to +$24), which is the point: the edge is
  the shape (few, wide, trend-filtered trades), not a tuned constant.
  The late-window fallback never fires on the dev window (the trade
  happens at bar 793); it exists only as qualification insurance for
  the unseen race window.

  Deterministic: the only state is the close history and one EMA, all
  pure functions of the bars the harness sends. No clock, no network,
  no randomness, no files outside the repository. Standard library only.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"

# Entry: 30-bar close return of at least +0.40%, with the close above
# the 120-bar EMA (uptrend confirmation). If no trade has been made by
# bar 1080 (hour 18), the threshold falls to +0.30%: qualification
# insurance against a quiet race window (see the module docstring).
MOM_WINDOW = 30
MOM_BPS = 40
MOM_FALLBACK_BPS = 30
FALLBACK_BAR = 1080
EMA_N = 120

# Exits, in basis points against closes.
TRAIL_BPS = 85    # trailing stop below the peak close since entry
HARD_STOP_BPS = 150  # hard stop below the entry close (crash guard)

# Orders are rejected if the fill would move more than this from the
# latest close. 1-minute moves in the dev window peak near 40 bps, so
# 150 bps never binds in normal trading and only blocks freak gaps.
MAX_SLIPPAGE_BPS = 150

# No new entries this late: a trade opened here would be flattened
# almost immediately and pay the ~26 bps round trip for nothing.
LAST_BUY_SEQ = 1420
# Orders decided on the final batch are rejected (after_end), so the
# bot never sends one.
LAST_SEQ = 1439

_closes = []
_ema = None
_entry_close = 0
_peak_close = 0
_traded = False


def on_batch(state, batch):
    """The orders decided on this bar; None or [] for none."""
    global _ema, _entry_close, _peak_close, _traded
    if state.warming_up:
        return []
    close = state.close(SYMBOL)
    if close is None:
        return []
    _closes.append(close)
    k = 2.0 / (EMA_N + 1)
    _ema = close if _ema is None else close * k + _ema * (1.0 - k)

    holding = state.positions.get(SYMBOL)
    if holding is not None and holding.qty > 0:
        _traded = True
        if _entry_close == 0:
            # First batch holding the position: this bar is the one at
            # whose open the buy filled, so its close is the entry proxy.
            _entry_close = close
            _peak_close = close
        elif close > _peak_close:
            _peak_close = close
        if state.seq >= LAST_SEQ:
            return []
        sell = {"side": "sell", "symbol": SYMBOL, "qty": holding.qty,
                "max_slippage_bps": MAX_SLIPPAGE_BPS}
        # Trailing stop below the peak close since entry.
        if close * 10000 <= _peak_close * (10000 - TRAIL_BPS):
            return [sell]
        # Hard stop below the entry close.
        if close * 10000 <= _entry_close * (10000 - HARD_STOP_BPS):
            return [sell]
        return []

    _entry_close = 0
    _peak_close = 0
    if state.seq > LAST_BUY_SEQ:
        return []
    if len(_closes) <= MOM_WINDOW or len(_closes) <= EMA_N:
        return []
    if close <= _ema:
        return []
    ref = _closes[-1 - MOM_WINDOW]
    threshold_bps = MOM_FALLBACK_BPS if (not _traded and state.seq >= FALLBACK_BAR) else MOM_BPS
    if close * 10000 < ref * (10000 + threshold_bps):
        return []
    if state.cash < 1_000_000:  # below the $1 minimum notional
        return []
    _traded = True
    return [{"side": "buy", "symbol": SYMBOL,
             "notional_quote_units": state.cash,
             "max_slippage_bps": MAX_SLIPPAGE_BPS}]


makefun_bars.run(on_batch)
