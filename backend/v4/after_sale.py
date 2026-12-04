"""
"After you sold": what each sold practice share trade did next, next to the S&P 500 over the same days, and a plain
tally of which trades were sold at a gain vs a loss.

Why: most investors sell winners quickly and keep losers (the disposition effect; Odean 1998, "Are Investors
Reluctant to Realize Their Losses?", Journal of Finance 53(5): 14.8% of paper gains realized vs 9.8% of paper losses,
and the winners sold went on to beat the losers kept). A practice account should let people look back at a sell
decision, measured the way the app grades calls: against the S&P 500 over the same days.

How it's measured (daily closes only, no look-ahead):
- from the stock's close on the New York day of the sale (a sale before the 9:30 open starts from the close before;
  a weekend sale from Friday's close) to its latest close, frozen 90 days after the sale (the brain holds a pick ~90 days);
- the S&P 500 (SPY) over exactly the same two dates;
- nothing is shown until there's at least one close after the sale day;
- shorts show the stock's own move (they gain when it falls) and are left out of the tally; older sales with no
  recorded cost are left out of the tally too.

Descriptive only: no advice to hold or sell. Information only: it never feeds ranking, research, grading or anything
that trades.
"""
from __future__ import annotations

import bisect
from datetime import date, datetime, timedelta, timezone
from typing import Callable, Optional

from . import market

SYMBOL = "SPY"
HOLD_DAYS = 90       # calendar days after the sale before the comparison freezes
MIN_TALLY = 10       # sold trades with a measured "after" before averages are shown
MIN_GROUP = 3        # ...and at least this many in a group (winners / losers) for its average
MAX_TICKERS = 20     # distinct stocks looked up per portfolio load (each is one cached daily-bars request)


def _ny_day_raw(ts) -> Optional[date]:
    d = _ny_moment(ts)
    return d.date() if d else None


def _ny_moment(ts) -> Optional[datetime]:
    if not ts:
        return None
    try:
        d = datetime.fromisoformat(str(ts).replace("Z", "+00:00").replace(" ", "T"))
    except ValueError:
        return None
    d = d if d.tzinfo else d.replace(tzinfo=timezone.utc)  # bare practice times are the server's UTC clock
    return d.astimezone(market.NY) if market.NY else d - timedelta(hours=5)


def _ny_day(ts) -> Optional[date]:
    """The day whose close the lookback starts from."""
    ny = _ny_moment(ts)
    if ny is None:
        return None
    # before the 9:30 open the sale went at yesterday's price, so it starts from the close before
    return ny.date() if (ny.hour, ny.minute) >= (9, 30) else ny.date() - timedelta(days=1)


def since_sale(closed_at, dates: list[str], closes: list[float], sdates: list[str], scloses: list[float],
               today: Optional[date] = None) -> Optional[dict]:
    """The stock's and SPY's moves from the sale day's close to the latest close (frozen HOLD_DAYS after the sale).
    None until a close after the sale day exists, or if either series lacks the dates."""
    day = _ny_day(closed_at)
    if day is None or not dates or not sdates:
        return None
    today = today or market.today()
    i = bisect.bisect_right(dates, day.isoformat()) - 1
    if i < 0:
        return None
    sold = _ny_day_raw(closed_at)
    stop = min(today, sold + timedelta(days=HOLD_DAYS))
    j = bisect.bisect_right(dates, stop.isoformat()) - 1
    if j <= i or closes[i] <= 0 or closes[j] <= 0:
        return None
    a, b = dates[i], dates[j]
    si, sj = bisect.bisect_left(sdates, a), bisect.bisect_left(sdates, b)
    if si >= len(sdates) or sj >= len(sdates) or sdates[si] != a or sdates[sj] != b or scloses[si] <= 0:
        return None
    stock = closes[j] / closes[i] - 1.0
    spy = scloses[sj] / scloses[si] - 1.0
    stock_pct, spy_pct = round(stock * 100, 1), round(spy * 100, 1)
    return {"from": a, "to": b, "days": (date.fromisoformat(b) - date.fromisoformat(a)).days,
            "stock_pct": stock_pct, "spy_pct": spy_pct,
            "vs_spy": round(stock_pct - spy_pct, 1),  # the gap of the moves as shown, so the numbers add up on screen
            "final": today >= sold + timedelta(days=HOLD_DAYS)}


def _avg(xs: list[float]) -> Optional[float]:
    return round(sum(xs) / len(xs), 1) if xs else None


def tally(closed: list[dict], positions: list[dict]) -> Optional[dict]:
    """Sold long share trades with a known cost: how many at a gain vs a loss, and (with MIN_TALLY+ measured) what
    each group did after the sale vs the S&P. Plus open long positions at a gain vs a loss right now."""
    sold = [c for c in closed if c.get("kind") == "shares" and c.get("position_type") != "short"
            and c.get("pnl") is not None]
    if not sold:
        return None
    won = [c for c in sold if float(c["pnl"]) >= 0.005]
    lost = [c for c in sold if float(c["pnl"]) <= -0.005]
    held = [p for p in positions if p.get("position_type") != "short"]
    measured = [c for c in sold if c.get("after")]
    out = {"sold": len(sold), "sold_gain": len(won), "sold_loss": len(lost),
           "even": len(sold) - len(won) - len(lost),
           "open_gain": sum(1 for p in held if float(p.get("unrealized_pnl") or 0) >= 0.005),
           "open_loss": sum(1 for p in held if float(p.get("unrealized_pnl") or 0) <= -0.005),
           "measured": len(measured), "min_tally": MIN_TALLY,
           "winners_after": None, "losers_after": None, "winners_n": 0, "losers_n": 0}
    if len(measured) >= MIN_TALLY:
        w = [c["after"]["vs_spy"] for c in measured if float(c["pnl"]) >= 0.005]
        l = [c["after"]["vs_spy"] for c in measured if float(c["pnl"]) <= -0.005]
        out["winners_n"], out["losers_n"] = len(w), len(l)
        if len(w) >= MIN_GROUP:
            out["winners_after"] = _avg(w)
        if len(l) >= MIN_GROUP:
            out["losers_after"] = _avg(l)
    return out


def attach(portfolio: dict, bars: Optional[Callable] = None, today: Optional[date] = None) -> dict:
    """Adds `after` to each sold share trade it can measure, and portfolio["after_sale"] (the tally or None)."""
    bars = bars or market.daily_closes
    closed = portfolio.get("closed_trades") or []
    shares = [c for c in closed if c.get("kind") == "shares" and c.get("closed_at")]
    if not shares:
        portfolio["after_sale"] = None
        return portfolio
    try:
        sdates, scloses = bars(SYMBOL)
    except Exception:
        sdates, scloses = [], []
    series: dict[str, Optional[tuple]] = {}
    for c in shares:  # newest first, so the trades people see first get looked up first
        t = str(c.get("ticker") or "").upper()
        if not t:
            continue
        if t not in series:
            if len(series) >= MAX_TICKERS:
                c["after"] = None
                continue
            try:
                series[t] = bars(t)
            except Exception:
                series[t] = None
        s = series[t]
        c["after"] = since_sale(c["closed_at"], s[0], s[1], sdates, scloses, today) if s and sdates else None
    portfolio["after_sale"] = tally(closed, portfolio.get("positions") or [])
    return portfolio
