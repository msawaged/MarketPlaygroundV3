"""
"Same money in the S&P 500": every practice trade next to what the same dollars would have done in the S&P 500 (SPY)
over the same days.

A gain on its own says little: +$300 in a month when the market rose 5% on the same money is worse than buying the
index. Comparing a portfolio with a passive benchmark is how fund performance is judged (Jensen 1968; Sharpe 1966),
and most active stock pickers trail it after costs (SPIVA scorecards). The app already grades every call against
the S&P 500; this does the same for the practice account, dollar for dollar.

How it's measured (no look-ahead, daily data only):
- money = what the trade put to work (shares: quantity x average price; options: the cash set aside).
- shares are compared dollar for dollar: the same money in SPY. An options trade is not: its cash moves like a
  different amount of stock (a $557 Close Call on SPY that acts like 12 shares moves like ~$8,000 of the S&P), so
  "same money" would credit leverage as skill, or blame it. Each options trade is compared with the S&P 500 amount
  that moved like it when it opened: its delta in shares at the open (same marks as the Portfolio, at the stock price
  it opened at) x that price x the stock's beta to SPY (risk.stats, past year of daily returns; SPY itself = 1).
  Negative for a bearish trade (a short S&P position). That is a static hedge set at the start, so the difference is
  what the trade made beyond the market exposure it began with; delta changes as the stock moves and time passes, so
  it's a first-order match, labelled as such. A trade whose stock has under 6 months of prices (no beta) or whose
  opening price can't be found isn't compared.
- shares also get a second, risk-allowed comparison (Jensen 1968, in dollars): the same money x the stock's beta in
  SPY, so a stock that has tended to move ~2% for each 1% S&P move is held against twice the money in the index (it
  should gain about that much in a rising market just for its market risk, and lose it in a falling one). What's left
  is what the trade made beyond its market risk. Interest on cash is left out (small over weeks). Options are already
  beta-matched, so in the summary's `risk` they count as above; shares without a beta (under ~6 months of prices) are
  left out of `risk` only. The dollar-for-dollar comparison stays the headline: it is what the money could have done.
- the S&P leg runs from SPY's price when the trade opened to its price when it closed, or to SPY's live price if it's
  still open. Options trades opened from 2026-12-14 record SPY's live price as they open ("open_spy"), the same live
  price the leg ends at while they're open, so a new trade starts level with the S&P at any hour (they open at the
  stock's live price even in pre-market or after-hours, when the rule below would start SPY at the last close).
  Otherwise, a moment inside regular hours (9:30-4pm New York) uses SPY's 5-minute bar it falls in (the bar's open,
  so within 5 minutes and never later than the moment); a moment while the market is closed uses the last close before
  it. So a trade opened at 2pm is not charged with the S&P's move that morning (the old close-to-close rule did that,
  and showed a brand-new trade "behind the S&P" before it had a chance to move). If the 5-minute bars can't be
  fetched, it falls back to the last close before the moment.
- both sides are price changes only. The trade's gain leaves out the dividends it was paid (practice shares get them
  in cash, shown separately), so SPY's prices here are adjusted for splits only, not for its dividends. Before
  2026-12-06 they came from the same bars as everything else ("adjustment": "all", which also takes past dividends out
  of earlier prices), so a trade held across a SPY ex-date was held against the S&P with its dividend (~0.3% a quarter)
  while its own dividends weren't counted.
- cash never invested isn't counted (it would earn the S&P's return in neither case).
- shorts are left out (a short profits when prices fall; the same-money long S&P comparison doesn't fit it), and so
  are older sales with no recorded cost.

Information only: it never feeds ranking, research, grading or anything that trades.
"""
from __future__ import annotations

import bisect
import os
import threading
import time as _clock
from datetime import datetime, time, timedelta, timezone
from typing import Callable, Optional

from . import market

SYMBOL = "SPY"
EVEN = 0.5  # dollars: closer than this to the S&P leg is shown as "even" (it rounds to $0)


def _aware(ts) -> Optional[datetime]:
    if not ts:
        return None
    try:
        d = datetime.fromisoformat(str(ts).replace("Z", "+00:00").replace(" ", "T"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)  # bare practice times are the server's UTC clock


def level_before(ts, dates: list[str], closes: list[float]) -> Optional[tuple[str, float]]:
    """SPY's last daily close at or before the moment `ts` (New York time): a close counts once it's 4pm that day."""
    d = _aware(ts)
    if d is None or not dates:
        return None
    ny = d.astimezone(market.NY) if market.NY else d - timedelta(hours=5)
    day = ny.date() if ny.time() >= time(16) else ny.date() - timedelta(days=1)
    i = bisect.bisect_right(dates, day.isoformat()) - 1
    return (dates[i], closes[i]) if i >= 0 and closes[i] > 0 else None


def in_session(ts, dates: list[str]) -> Optional[datetime]:
    """The moment in New York time if it falls inside a regular session (9:30-4pm on a day SPY traded, or today),
    else None."""
    d = _aware(ts)
    if d is None:
        return None
    ny = d.astimezone(market.NY) if market.NY else d - timedelta(hours=5)
    if ny.weekday() >= 5 or not (time(9, 30) <= ny.time() < time(16)):
        return None
    day = ny.date().isoformat()
    i = bisect.bisect_left(dates, day)
    if (i < len(dates) and dates[i] == day) or day == market.today().isoformat():
        return ny
    return None  # a holiday


def level_at(ts, dates: list[str], closes: list[float], at: Optional[Callable] = None) -> Optional[tuple[str, float]]:
    """SPY at the moment `ts`: its 5-minute bar if the market was open (via `at(ny_moment)` -> price or None),
    otherwise (or if no bar) the last close before it."""
    if at is not None:
        ny = in_session(ts, dates)
        if ny is not None:
            try:
                px = at(ny)
            except Exception:
                px = None
            if px and px > 0:
                return (ny.date().isoformat(), float(px))
    return level_before(ts, dates, closes)


def _num(v) -> float:
    try:
        return float(v or 0)
    except (TypeError, ValueError):
        return 0.0


def _spy_open(t: dict, dates: list[str], closes: list[float], at: Optional[Callable]) -> Optional[tuple[str, float]]:
    """Where the trade's S&P leg starts: SPY's live price recorded the moment it opened ("spy_open", options trades
    opened from 2026-12-14), else SPY rebuilt at that moment (level_at)."""
    try:
        s = float(t.get("spy_open") or 0)
    except (TypeError, ValueError):
        s = 0.0
    day = _open_day(t.get("opened_at"))
    if s > 0 and day is not None:
        return day.isoformat(), s
    return level_at(t.get("opened_at"), dates, closes, at)


def compare(trades: list[dict], dates: list[str], closes: list[float], live: Optional[float],
            at: Optional[Callable] = None) -> dict:
    """trades: {id, cost, pnl, opened_at, closed_at (None = still open), position_type}.
    `at(ny_moment)`: SPY's price at a moment inside a session (None = use the last close before it).
    Returns {"rows": {id: {...}}, "summary": {...} or None}."""
    rows: dict = {}
    for t in trades:
        cost, pnl = t.get("cost"), t.get("pnl")
        if cost is None or pnl is None or cost <= 0 or t.get("position_type") == "short":
            continue
        opt = t.get("position_type") == "options"
        if opt and t.get("match") is None:
            continue  # an options trade is only compared at the S&P amount that moved like it (see the docstring)
        a = _spy_open(t, dates, closes, at)
        if a is None:
            continue
        if t.get("closed_at"):
            b = level_at(t["closed_at"], dates, closes, at)
            if b is None:
                continue
            end_on, end = b
        else:
            if not live or live <= 0:
                continue
            end_on, end = "now", float(live)
        spy_ret = end / a[1] - 1.0
        base = float(t["match"]["amount"]) if opt else cost
        spy_gain = base * spy_ret
        rows[t["id"]] = {"spy_ret": round(spy_ret * 100, 2), "spy_gain": round(spy_gain, 2),
                         "ahead": round(pnl - spy_gain, 2), "from": a[0], "to": end_on}
        if opt:
            rows[t["id"]]["matched"] = t["match"]
        elif t.get("beta") is not None:
            b = float(t["beta"])
            amount = round(cost * b, 2)
            g = round(amount * spy_ret, 2)
            rows[t["id"]].update({"beta": round(b, 2), "beta_amount": amount, "spy_gain_beta": g,
                                  "ahead_beta": round(pnl - g, 2)})
    if not rows:
        return {"rows": rows, "summary": None}
    used = [t for t in trades if t["id"] in rows]
    gain = sum(float(t["pnl"]) for t in used)
    spy_gain = sum(rows[t["id"]]["spy_gain"] for t in used)
    money = sum(float(t["cost"]) for t in used)
    return {"rows": rows, "summary": {
        "risk": _risk_summary(used, rows),
        "symbol": SYMBOL, "trades": len(used), "money": round(money, 2),
        "gain": round(gain, 2), "spy_gain": round(spy_gain, 2), "ahead": round(gain - spy_gain, 2),
        "beat": sum(1 for t in used if rows[t["id"]]["ahead"] >= EVEN),  # under 50 cents ahead reads "even", not a win
        # within 50 cents either way: a just-opened trade, so "0 of 1 beat the index" doesn't read as a loss
        "even": sum(1 for t in used if abs(rows[t["id"]]["ahead"]) < EVEN),
        "open": sum(1 for t in used if not t.get("closed_at")),
        "skipped_short": sum(1 for t in trades if t.get("position_type") == "short"),
        "options_matched": sum(1 for t in used if t.get("position_type") == "options"),
        # options trades opened before SPY's live price was recorded at the open (Dec 14 2026): their start is rebuilt
        "options_rebuilt": sum(1 for t in used if t.get("position_type") == "options" and not _num(t.get("spy_open"))),
        "options_unmatched": sum(1 for t in trades if t.get("position_type") == "options" and t.get("match") is None
                                 and (t.get("cost") or 0) > 0 and t.get("pnl") is not None),
        "since": min(rows[t["id"]]["from"] for t in used)}}


def _risk_summary(used: list[dict], rows: dict) -> Optional[dict]:
    """The record with every trade held against the S&P amount that carried its market risk: shares at money x beta,
    options at their opening match. None when no share has a beta (then it equals the headline, or there are no shares)."""
    shares = [t for t in used if t.get("position_type") != "options"]
    measured = [t for t in shares if "ahead_beta" in rows[t["id"]]]
    if not measured:
        return None
    inn = [t for t in used if t.get("position_type") == "options" or "ahead_beta" in rows[t["id"]]]
    leg = lambda t: rows[t["id"]]["spy_gain_beta"] if "ahead_beta" in rows[t["id"]] else rows[t["id"]]["spy_gain"]  # noqa: E731
    gain = round(sum(float(t["pnl"]) for t in inn), 2)
    spy = round(sum(leg(t) for t in inn), 2)
    return {"trades": len(inn), "gain": gain, "spy_gain": spy, "ahead": round(gain - spy, 2),
            "beat": sum(1 for t in inn if float(t["pnl"]) - leg(t) >= EVEN),
            "even": sum(1 for t in inn if abs(float(t["pnl"]) - leg(t)) < EVEN),
            "shares": len(measured), "shares_unmeasured": len(shares) - len(measured)}


def _trades(portfolio: dict) -> list[dict]:
    out = []
    for p in portfolio.get("positions") or []:
        q, avg = float(p.get("quantity") or 0), float(p.get("avg_price") or 0)
        out.append({"id": f"pos:{p.get('position_id')}", "cost": q * avg, "pnl": float(p.get("unrealized_pnl") or 0),
                    "opened_at": p.get("opened_at"), "closed_at": None, "position_type": p.get("position_type"),
                    "ticker": p.get("ticker")})
    for o in portfolio.get("option_positions") or []:
        out.append({"id": f"opt:{o.get('position_id')}", "cost": o.get("set_aside"), "pnl": o.get("pnl"),
                    "opened_at": o.get("opened_at"), "closed_at": None, "position_type": "options", "_opt": o,
                    "spy_open": o.get("open_spy")})
    for c in portfolio.get("closed_trades") or []:
        out.append({"id": f"{c.get('kind')}:{c.get('id')}", "cost": c.get("cost"), "pnl": c.get("pnl"),
                    "opened_at": c.get("opened_at"), "closed_at": c.get("closed_at"),
                    "position_type": c.get("position_type") or c.get("kind"), "ticker": c.get("ticker"),
                    "_opt": c if c.get("kind") == "options" else None,
                    "spy_open": c.get("open_spy") if c.get("kind") == "options" else None})
    return out


def _open_day(ts):
    d = _aware(ts)
    if d is None:
        return None
    return (d.astimezone(market.NY) if market.NY else d - timedelta(hours=5)).date()


def option_match(o: dict, spot0: Optional[float], beta: Optional[float]) -> Optional[dict]:
    """The S&P 500 amount that moved like this options trade when it opened: delta (shares, all contracts) at the
    opening stock price `spot0`, on the opening day, with the trade's own marks (unit_delta, the Portfolio's vols)
    x spot0 x the stock's beta. None if anything is missing."""
    from .practice_options import unit_delta
    # the legs at the vols they opened at (the Portfolio's `legs` carry today's marks: practice_options.mark_legs)
    legs, n = o.get("open_legs") or o.get("legs") or [], float(o.get("contracts") or 0)
    vol = float(o.get("pricing_vol") or 0)
    day = _open_day(o.get("opened_at"))
    if not legs or n <= 0 or vol <= 0 or not spot0 or spot0 <= 0 or beta is None or day is None:
        return None
    try:
        delta = unit_delta(legs, float(spot0), vol, on=day) * n
    except Exception:
        return None
    return {"delta": round(delta, 1), "spot": round(float(spot0), 2), "beta": round(float(beta), 2),
            "amount": round(delta * float(spot0) * float(beta), 2)}


def _betas(tickers, bars: Callable) -> dict:
    """{ticker: beta to SPY over the past year} (risk.stats; None under ~6 months of prices). SPY is 1 by definition.
    At most risk.MAX_TICKERS stocks, in the order given (options first, since their comparison needs one)."""
    from . import risk
    out = {}
    try:
        spy = risk._returns(*bars(SYMBOL))
    except Exception:
        spy = {}
    for t in list(dict.fromkeys(tickers))[:risk.MAX_TICKERS]:
        if t == SYMBOL:
            out[t] = 1.0
            continue
        try:
            st = risk.stats(risk._returns(*bars(t)), spy) if spy else None
        except Exception:
            st = None
        out[t] = st["beta"] if st else None
    return out


def _attach_matches(trades: list[dict], bars: Callable, at_for: Optional[Callable]) -> None:
    """Sets t["match"] on each options trade it can size (see option_match), and t["beta"] on each long share trade
    whose stock has a beta (the risk-allowed comparison)."""
    opts = [t for t in trades if t.get("_opt")]
    longs = [t for t in trades if not t.get("_opt") and t.get("position_type") == "long" and t.get("ticker")
             and (t.get("cost") or 0) > 0 and t.get("pnl") is not None]
    if not opts and not longs:
        return
    order = sorted({str(t["_opt"].get("ticker") or "").upper() for t in opts})
    order += sorted({str(t["ticker"]).upper() for t in longs} - set(order))
    betas = _betas(order, bars)
    for t in longs:
        t["beta"] = betas.get(str(t["ticker"]).upper())
    ats: dict = {}
    for t in opts:
        o = t["_opt"]
        tk = str(o.get("ticker") or "").upper()
        spot0 = o.get("open_spot")
        if not spot0:  # opened before the price was stored: the stock at that moment (5-minute bar, else last close)
            try:
                if at_for is not None and tk not in ats:
                    ats[tk] = at_for(tk)
                d, c = bars(tk)
                got = level_at(o.get("opened_at"), d, c, ats.get(tk))
                spot0 = got[1] if got else None
            except Exception:
                spot0 = None
        t["match"] = option_match(o, spot0, betas.get(tk))


_bars5: dict[str, tuple[float, list]] = {}
_bars5_lock = threading.Lock()
MAX_DAYS_FETCHED = 12  # per portfolio load; beyond that, moments fall back to the last close


_price_cache: dict[str, tuple[float, tuple[list[str], list[float]]]] = {}
PRICE_TTL = 3600


def price_closes(symbol: str = SYMBOL) -> tuple[list[str], list[float]]:
    """(dates, closes) adjusted for splits only, not dividends: prices like the live price and the trades' own fills
    (see the module notes). Cached an hour. Without market-data keys (tests, offline dev), or if the fetch fails,
    market.daily_closes."""
    symbol = symbol.upper()
    hit = _price_cache.get(symbol)
    if hit and _clock.time() - hit[0] < PRICE_TTL:
        return hit[1]
    if not os.getenv("ALPACA_API_KEY"):
        return market.daily_closes(symbol)
    params = {"timeframe": "1Day", "start": (market.today() - timedelta(days=365 * market.HISTORY_YEARS + 30)).isoformat(),
              "adjustment": "split", "feed": os.getenv("ALPACA_DATA_FEED", "iex"), "limit": 10000}
    dates: list[str] = []
    closes: list[float] = []
    try:
        for _ in range(20):
            r = market._session.get(f"{market._data_base()}/v2/stocks/{symbol}/bars", headers=market._headers(),
                                    params=params, timeout=15)
            if r.status_code != 200:
                raise market.MarketDataError(f"price bars {symbol}: HTTP {r.status_code}")
            data = r.json() or {}
            for b in data.get("bars") or []:
                dates.append(b["t"][:10])
                closes.append(float(b["c"]))
            if not data.get("next_page_token"):
                break
            params["page_token"] = data["next_page_token"]
    except Exception:
        return market.daily_closes(symbol)
    if not dates:
        return market.daily_closes(symbol)
    if len(_price_cache) > 50:
        _price_cache.clear()
    _price_cache[symbol] = (_clock.time(), (dates, closes))
    return dates, closes


def _five_minute_bars(day: str, symbol: str = SYMBOL) -> list[tuple[datetime, float]]:
    """A symbol's (SPY's by default) 5-minute bars (start, open) for one New York trading day, adjusted for splits
    only, like price_closes. Cached: a past day for 6 hours, today for 2 minutes."""
    ttl = 120 if day == market.today().isoformat() else 6 * 3600
    key = day if symbol == SYMBOL else f"{symbol}:{day}"
    with _bars5_lock:
        hit = _bars5.get(key)
        if hit and _clock.time() - hit[0] < ttl:
            return hit[1]
    start = market._session_open_dt(day)
    r = market._session.get(f"{market._data_base()}/v2/stocks/{symbol}/bars", headers=market._headers(), params={
        "timeframe": "5Min", "start": start.isoformat(), "end": (start + timedelta(hours=6, minutes=30)).isoformat(),
        "adjustment": "split", "feed": os.getenv("ALPACA_DATA_FEED", "iex"), "limit": 200}, timeout=8)
    if r.status_code != 200:
        raise market.MarketDataError(f"5Min bars {symbol} {day}: HTTP {r.status_code}")
    out = sorted((datetime.fromisoformat(b["t"].replace("Z", "+00:00")), float(b["o"]))
                 for b in (r.json().get("bars") or []))
    with _bars5_lock:
        if len(_bars5) > 400:  # bounded: SPY days plus a few option stocks' opening days
            _bars5.clear()
        _bars5[key] = (_clock.time(), out)
    return out


def _price_at_factory(fetch: Callable = _five_minute_bars, symbol: str = SYMBOL) -> Callable:
    """at(ny_moment) -> the open of the 5-minute bar the moment falls in (or the last bar that started before it)."""
    days: dict[str, Optional[list]] = {}

    def at(ny: datetime) -> Optional[float]:
        day = ny.date().isoformat()
        if day not in days:
            if len(days) >= MAX_DAYS_FETCHED:
                return None
            try:
                days[day] = fetch(day) if symbol == SYMBOL else fetch(day, symbol)
            except Exception:
                days[day] = None
        bars = days[day]
        if not bars:
            return None
        i = bisect.bisect_right([b[0] for b in bars], ny) - 1
        if i < 0 or ny - bars[i][0] > timedelta(minutes=30):  # no bar near the moment (thin data): don't guess
            return None
        return bars[i][1]
    return at


def attach(portfolio: dict, bars: Optional[Callable] = None, live: Optional[Callable] = None,
           at: Optional[Callable] = None) -> dict:
    """Adds `vs_spy` to each position / options trade / closed trade it can measure, and portfolio["benchmark"]."""
    trades = _trades(portfolio)
    if not any(t["cost"] for t in trades):
        portfolio["benchmark"] = None
        return portfolio
    dates, closes = (bars or price_closes)(SYMBOL)  # split-adjusted only: a price change, like the trades' gains
    try:
        now = float((live or market.latest_price)(SYMBOL))
    except Exception:
        now = None  # open trades are skipped rather than measured against a stale price
    _attach_matches(trades, bars or market.daily_closes,
                    (lambda tk: at) if at is not None else (lambda tk: _price_at_factory(symbol=tk)))
    res = compare(trades, dates, closes, now, at if at is not None else _price_at_factory())
    rows = res["rows"]
    for p in portfolio.get("positions") or []:
        p["vs_spy"] = rows.get(f"pos:{p.get('position_id')}")
    for o in portfolio.get("option_positions") or []:
        o["vs_spy"] = rows.get(f"opt:{o.get('position_id')}")
    for c in portfolio.get("closed_trades") or []:
        c["vs_spy"] = rows.get(f"{c.get('kind')}:{c.get('id')}")
    portfolio["benchmark"] = res["summary"]
    return portfolio
