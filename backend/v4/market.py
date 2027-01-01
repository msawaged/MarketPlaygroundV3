"""
Market data for v4, from Alpaca.

- asset_info(): is the symbol real, active and tradable on Alpaca?
- daily_closes(): daily close history (cached in-process; one fetch per symbol
  covers both live pricing and historical backfill/grading).
- price_on(): close on or before a date (or the latest trade for "today").
- features(): simple, as-of-date market features for the neural network
  (momentum, volatility, relative strength vs SPY). Only data up to the
  as-of date is used, so backfilled examples never see the future.

Env:
  ALPACA_API_KEY / ALPACA_SECRET_KEY
  ALPACA_BASE_URL      (trading API, default paper)
  ALPACA_DATA_BASE     (default https://data.alpaca.markets)
  ALPACA_DATA_FEED     (iex | sip, default iex — works on the free plan)
"""
from __future__ import annotations

import re

import bisect
import math
import os
import threading
from datetime import date, datetime, timedelta, timezone
from typing import Optional

import requests

_session = requests.Session()
_lock = threading.RLock()
_bars_cache: dict[str, tuple[list[str], list[float]]] = {}
_asset_cache: dict[str, Optional[dict]] = {}
_bars_at: dict[str, float] = {}
BARS_TTL = float(os.getenv("MP_BARS_TTL_SECONDS", str(6 * 3600)))
HISTORY_YEARS = int(os.getenv("MP_HISTORY_YEARS", "5"))


class MarketDataError(RuntimeError):
    pass


def _headers() -> dict:
    return {
        "APCA-API-KEY-ID": os.getenv("ALPACA_API_KEY", ""),
        "APCA-API-SECRET-KEY": os.getenv("ALPACA_SECRET_KEY", ""),
        "accept": "application/json",
    }


def _trading_base() -> str:
    return os.getenv("ALPACA_BASE_URL", "https://paper-api.alpaca.markets").rstrip("/")


def _data_base() -> str:
    return os.getenv("ALPACA_DATA_BASE", "https://data.alpaca.markets").rstrip("/")


NY = None
try:
    from zoneinfo import ZoneInfo
    NY = ZoneInfo("America/New_York")
except Exception:  # pragma: no cover
    pass


def now_ny() -> datetime:
    return datetime.now(NY) if NY else datetime.now(timezone.utc) - timedelta(hours=5)


def today() -> date:
    """The trading calendar's date (New York). UTC rolled over at 6pm Denver and stamped
    evening beliefs with tomorrow's date."""
    return now_ny().date()


def _session_open_dt(d: str) -> datetime:
    """9:30am New York on trading date d (YYYY-MM-DD), as an aware datetime."""
    y, m, dd = (int(x) for x in d.split("-"))
    return datetime(y, m, dd, 9, 30, tzinfo=NY) if NY else datetime(y, m, dd, 14, 30, tzinfo=timezone.utc)


_clock_cache: dict = {"at": 0.0, "v": None}


def _fallback_clock(now: Optional[datetime] = None) -> dict:
    """NYSE sessions 9:30-16:00 New York (13:00 on NYSE_EARLY_CLOSE days, no session on NYSE_HOLIDAYS) when Alpaca's
    clock can't be reached. Until 2026-12-25 it ignored holidays, so on Christmas Day it called the market open."""
    n = now or now_ny()
    if NY and n.tzinfo:
        n = n.astimezone(NY)
    close_h = 13 if n.date().isoformat() in NYSE_EARLY_CLOSE else 16
    is_open = _is_session(n.date()) and (n.hour, n.minute) >= (9, 30) and n.hour < close_h
    d = n.date()
    if not _is_session(d) or (n.hour, n.minute) >= (9, 30):
        d += timedelta(days=1)
    while not _is_session(d):
        d += timedelta(days=1)
    return {"is_open": is_open, "next_open": _session_open_dt(d.isoformat()).isoformat(), "next_close": None, "source": "fallback"}


def clock() -> dict:
    """{'is_open', 'next_open', 'next_close'} from Alpaca's market clock (handles holidays), cached 60s."""
    import time as _t
    with _lock:
        if _clock_cache["v"] and _t.time() - _clock_cache["at"] < 60:
            return _clock_cache["v"]
    v = None
    try:
        r = _session.get(f"{_trading_base()}/v2/clock", headers=_headers(), timeout=6)
        if r.status_code == 200:
            j = r.json()
            v = {"is_open": bool(j.get("is_open")), "next_open": j.get("next_open"), "next_close": j.get("next_close"), "source": "alpaca"}
    except requests.RequestException:
        pass
    v = v or _fallback_clock()
    with _lock:
        _clock_cache.update(at=_t.time(), v=v)
    return v


def is_open() -> bool:
    return bool(clock().get("is_open"))


# US stocks trade 23 hours on weekdays since Sun Dec 6 2026 (Nasdaq and NYSE Arca join the overnight session):
# overnight 9 pm-4 am ET (it counts toward the next day's trading date), pre-market 4-9:30 am, regular 9:30 am-4 pm,
# after-hours 4-8 pm, then a one-hour pause. The week runs Sunday 9 pm to Friday 8 pm. The official close and the
# opening/closing auctions are unchanged, so the brain still grades on the 4 pm close, and `clock()['is_open']` still
# means regular hours. Options are not part of it: they trade in regular hours only.
SESSION_LABELS = {
    "regular": "Regular hours (9:30 am–4 pm ET)",
    "pre": "Pre-market (4–9:30 am ET)",
    "after": "After-hours (4–8 pm ET)",
    "overnight": "Overnight session (9 pm–4 am ET)",
    "pause": "Nightly pause (8–9 pm ET)",
    "closed": "Market closed",
}


# On a 1 pm early-close day (NYSE_EARLY_CLOSE) the same sessions end three hours sooner (2026-12-13, Builder): the
# constant labels said "Regular hours (9:30 am-4 pm ET)" at 2 pm on Dec 24, after the close.
_EARLY_LABELS = {
    "regular": "Regular hours (9:30 am–1 pm ET today, an early close)",
    "after": "After-hours (1–5 pm ET today, after the early close)",
}


def regular_hours_text(d: Optional[date] = None) -> str:
    """Regular trading hours for the New York day `d` (default today), for any sentence that states them: options
    trade only then, and practice share orders outside them wait for the open. "9:30 am–4 pm ET", or on a 1 pm
    early-close day "9:30 am–1 pm ET today, an early close"."""
    if d is None:
        d = now_ny().date()
    return "9:30 am–1 pm ET today, an early close" if d.isoformat() in NYSE_EARLY_CLOSE else "9:30 am–4 pm ET"


def session_at(now: Optional[datetime] = None, regular_open: Optional[bool] = None) -> dict:
    """Which part of the 23/5 trading day `now` (New York) is in: {'session', 'label', 'next_start'}.

    `regular_open` (Alpaca's clock, which knows unscheduled closures) overrides the calendar for regular hours.
    `next_start` (ISO) is when stocks next trade at all, set only while 'closed' or 'pause'. On early-close days
    (1 pm) after-hours runs to 5 pm; those days are always followed by a holiday or a weekend, so no overnight."""
    now = now or now_ny()
    if NY and now.tzinfo:
        now = now.astimezone(NY)
    d = now.date()
    hm = (now.hour, now.minute)
    if regular_open:
        key = "regular"
    elif now.hour >= 21:
        key = "overnight" if _is_session(d + timedelta(days=1)) else "closed"
    elif not _is_session(d):
        key = "closed"
    elif now.hour < 4:
        key = "overnight"
    elif hm < (9, 30):
        key = "pre"
    else:
        close_h = _close_dt(d).hour
        if now.hour < close_h:
            key = "closed" if regular_open is False else "regular"
        elif now.hour < close_h + 4:
            key = "after"
        else:
            key = "pause" if _is_session(d + timedelta(days=1)) else "closed"
    if regular_open is False and key == "regular":   # Alpaca says closed in what the calendar calls regular hours
        key = "closed"
    label = SESSION_LABELS[key]
    if d.isoformat() in NYSE_EARLY_CLOSE and key in _EARLY_LABELS:   # Dec 24: regular hours end at 1 pm, after-hours at 5
        label = _EARLY_LABELS[key]
    out = {"session": key, "label": label, "next_start": None}
    if key in ("closed", "pause"):
        nd = d + timedelta(days=1)
        while not _is_session(nd):
            nd += timedelta(days=1)
        prev = nd - timedelta(days=1)  # the overnight session for trading date nd starts at 9 pm the evening before
        start = datetime(prev.year, prev.month, prev.day, 21, 0, tzinfo=NY) if NY else \
            datetime(prev.year, prev.month, prev.day, 21 + 5, 0, tzinfo=timezone.utc)
        out["next_start"] = start.isoformat()
    return out


def session_now() -> dict:
    """session_at(now), with regular hours taken from Alpaca's (holiday-aware) clock."""
    try:
        reg = bool(clock().get("is_open"))
    except Exception:
        reg = None
    return session_at(regular_open=reg)


_WAIT_WHY = {
    "overnight": "It's the overnight session (9 pm–4 am ET): stocks trade, but thinly and at wider prices",
    "pre": "It's pre-market (4–9:30 am ET): stocks trade, but thinly and at wider prices",
    "after": "It's after-hours (4–8 pm ET): stocks trade, but thinly and at wider prices",
    "pause": "Stock trading is paused for the night (8–9 pm ET)",
    "closed": "The market is closed",
}


def wait_reason(session: Optional[str], d: Optional[date] = None) -> str:
    """Why a practice share order waits for the 9:30 open now (no trailing period). Extended and overnight trading
    usually takes limit orders only, and practice share orders are market orders, so they wait like one would.
    `d` is the New York day (default today): after a 1 pm early close, after-hours runs 1-5 pm."""
    if session == "after" and (d or now_ny().date()).isoformat() in NYSE_EARLY_CLOSE:
        return "It's after-hours (1–5 pm ET today, after the early close): stocks trade, but thinly and at wider prices"
    return _WAIT_WHY.get(session or "closed", _WAIT_WHY["closed"])


# NYSE full-day closures and 1pm early closes, used by quote_years (the option-vol clock), the session labels and
# regular_hours_text (frontend/src/lib/marketHours.js keeps the same early closes; a test checks). Alpaca's clock
# knows holidays too, but only "next open", not when the last session closed.
NYSE_HOLIDAYS = {"2026-01-01", "2026-01-19", "2026-02-16", "2026-04-03", "2026-05-25", "2026-06-19", "2026-07-03",
                 "2026-09-07", "2026-11-26", "2026-12-25", "2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26",
                 "2027-05-31", "2027-06-18", "2027-07-05", "2027-09-06", "2027-11-25", "2027-12-24"}
NYSE_EARLY_CLOSE = {"2026-11-27", "2026-12-24", "2027-11-26"}


def _close_dt(d: date) -> datetime:
    hour = 13 if d.isoformat() in NYSE_EARLY_CLOSE else 16
    return datetime(d.year, d.month, d.day, hour, 0, tzinfo=NY) if NY else \
        datetime(d.year, d.month, d.day, hour + 5, 0, tzinfo=timezone.utc)


def _is_session(d: date) -> bool:
    return d.weekday() < 5 and d.isoformat() not in NYSE_HOLIDAYS


def last_close_dt(now: Optional[datetime] = None) -> datetime:
    """When the most recent regular session closed, at or before `now` (New York)."""
    now = now or now_ny()
    if NY and now.tzinfo:
        now = now.astimezone(NY)
    d = now.date()
    if not (_is_session(d) and now >= _close_dt(d)):
        d -= timedelta(days=1)
        while not _is_session(d):
            d -= timedelta(days=1)
    return _close_dt(d)


def quote_years(expiration: date, now: Optional[datetime] = None, open_now: Optional[bool] = None) -> float:
    """Years from the moment the option quotes were set to the expiration's close (2026-11-22).

    While the market is open that moment is now. When it's closed, the quotes are the last session's closing ones,
    so the clock starts at that close: on a Sunday, Friday's quotes for a Friday expiration still price 7 days of
    risk, not the 5 left on the calendar. Dividing their price by the shorter clock made SPY's one-week options read
    42% yearly volatility on Nov 22 2026 when they were priced for about 35%. 365-day years (the usual option
    convention, the same one the odds use)."""
    now = now or now_ny()
    if open_now is None:
        try:
            open_now = is_open()
        except Exception:
            open_now = False
    start = now if open_now else last_close_dt(now)
    return max(0.0, (_close_dt(expiration) - start).total_seconds()) / (365.0 * 86400.0)


def session_open_after(symbol: str, after: datetime) -> Optional[tuple[str, float]]:
    """(trading date, opening price) of the first regular session that opens at or after `after`
    (aware datetime). None if that session hasn't opened yet. Used to fill orders placed while the
    market was closed at the price they would really have gotten."""
    if after.tzinfo is None:
        after = after.replace(tzinfo=timezone.utc)
    start = (after.astimezone(NY).date() if NY else after.date()) - timedelta(days=1)
    try:
        r = _session.get(f"{_data_base()}/v2/stocks/{symbol.upper()}/bars", headers=_headers(), params={
            "timeframe": "1Day", "start": start.isoformat(), "adjustment": "raw",
            "feed": os.getenv("ALPACA_DATA_FEED", "iex"), "limit": 30}, timeout=10)
    except requests.RequestException as e:
        raise MarketDataError(f"bars fetch failed for {symbol}: {e}") from e
    if r.status_code != 200:
        raise MarketDataError(f"bars {symbol}: HTTP {r.status_code}")
    for b in r.json().get("bars") or []:
        d = b["t"][:10]
        if _session_open_dt(d) >= after and _session_open_dt(d) <= datetime.now(timezone.utc):
            return d, float(b["o"])
    return None


_settle_cache: dict = {}


def session_close_on(symbol: str, d: date) -> Optional[tuple[str, float]]:
    """(trading date, official close) of the last regular session on or before d, as traded that day (raw, not
    adjusted for later splits or dividends: an option settles on the price that printed). None until that session
    is over (d must be before today in New York) or if the bars can't be fetched. Used to settle practice options
    at expiration; a finished day's close never changes, so successes are cached."""
    key = (symbol.upper(), d.isoformat())
    if key in _settle_cache:
        return _settle_cache[key]
    if d >= today():
        return None
    try:
        r = _session.get(f"{_data_base()}/v2/stocks/{symbol.upper()}/bars", headers=_headers(), params={
            "timeframe": "1Day", "start": (d - timedelta(days=7)).isoformat(), "end": d.isoformat(),
            "adjustment": "raw", "feed": os.getenv("ALPACA_DATA_FEED", "iex"), "limit": 30}, timeout=10)
    except requests.RequestException:
        return None
    if r.status_code != 200:
        return None
    bars = [b for b in (r.json().get("bars") or []) if b["t"][:10] <= d.isoformat()]
    if not bars:
        return None
    out = (bars[-1]["t"][:10], float(bars[-1]["c"]))
    _settle_cache[key] = out
    return out


def asset_info(symbol: str) -> Optional[dict]:
    """Return {'symbol','name','tradable','is_etf',...} or None if not a usable US equity."""
    symbol = symbol.upper().strip()
    with _lock:
        if symbol in _asset_cache:
            return _asset_cache[symbol]
    try:
        r = _session.get(f"{_trading_base()}/v2/assets/{symbol}", headers=_headers(), timeout=8)
    except requests.RequestException as e:
        raise MarketDataError(f"asset lookup failed for {symbol}: {e}") from e
    info: Optional[dict] = None
    if r.status_code == 200:
        a = r.json()
        if a.get("class") == "us_equity" and a.get("status") == "active" and a.get("tradable"):
            name = a.get("name") or ""
            info = {
                "symbol": a.get("symbol", symbol),
                "name": name,
                "exchange": a.get("exchange"),
                "tradable": True,
                "fractionable": bool(a.get("fractionable")),
                "is_etf": _looks_like_etf(name),
                "fund": looks_like_fund(name),
            }
    elif r.status_code not in (404, 422):
        raise MarketDataError(f"asset lookup {symbol}: HTTP {r.status_code}")
    with _lock:
        _asset_cache[symbol] = info
    return info


def _looks_like_etf(name: str) -> bool:
    n = name.lower()
    return any(k in n for k in (" etf", "trust", "fund", "ishares", "spdr", "vaneck", "invesco", "proshares"))


# What a reader is told: "fund" vs "stock". Stricter than _looks_like_etf (kept as is: it is a ranker/research input
# and the grader's theme benchmark), which also calls real-estate companies (Digital Realty Trust, Vornado Realty
# Trust, Camden Property Trust), banks (Northern Trust Corporation) and Invesco Ltd itself funds.
_FUND_NAME = re.compile(r"\betfs?\b|exchange[- ]traded|ishares|spdr|proshares|direxion|currencyshares|\bfunds?\b", re.I)
_TRUST_WORD = re.compile(r"\btrust\b", re.I)
_COMPANY_WORD = re.compile(r"\b(inc|corp|corporation|company|ltd|plc|common stock|bancorp|bank|bancshares|financial|realty|"
                           r"property|properties|reit|residential|royalty|holdings)\b", re.I)


def looks_like_fund(name: str) -> bool:
    """True for an ETF or other fund (SPDR S&P 500 ETF Trust, Invesco QQQ Trust, Series 1, United States Oil Fund);
    False for companies whose names say Trust (Digital Realty Trust, Inc.; Northern Trust Corporation) or Invesco."""
    n = name or ""
    if _FUND_NAME.search(n):
        return True
    return bool(_TRUST_WORD.search(n)) and not _COMPANY_WORD.search(n)


def is_fund_info(info: Optional[dict]) -> bool:
    """The reader-facing fund flag for an asset_info dict (from its name; older dicts without one fall back)."""
    if not info:
        return False
    if info.get("name"):
        return looks_like_fund(info["name"])
    return bool(info.get("fund", info.get("is_etf")))


# Bond-fund wording that says "short" without betting against anything ("Short-Term", "Ultra-Short Income").
_NOT_INVERSE = re.compile(r"ultra[- ]short\b|short[- ](term|duration|maturity|treasury|dated)\b", re.I)
_INVERSE_WORD = re.compile(r"\b(short|bear|inverse|ultrashort)\b", re.I)
_FUND_WORD = re.compile(r"\betf\b|\bshares\b|proshares|direxion|\btrust\b|\bfund\b|\b[123]x\b", re.I)


def is_inverse_fund(name: str) -> bool:
    """A fund that rises when its underlying falls (ProShares Short S&P500, Direxion Semiconductor Bear 3X,
    UltraShort 20+ Year Treasury). Bond funds that are merely short-dated and companies with "bear" in the name
    (Build-A-Bear Workshop) are not."""
    n = name or ""
    if not _FUND_WORD.search(n):
        return False
    return bool(_INVERSE_WORD.search(_NOT_INVERSE.sub(" ", n)))


def daily_closes(symbol: str) -> tuple[list[str], list[float]]:
    """(dates ascending as 'YYYY-MM-DD', closes). Cached per process."""
    symbol = symbol.upper()
    import time as _t
    with _lock:
        if symbol in _bars_cache and _t.time() - _bars_at.get(symbol, 0) < BARS_TTL:
            return _bars_cache[symbol]
    start = (today() - timedelta(days=365 * HISTORY_YEARS + 30)).isoformat()
    params = {
        "timeframe": "1Day",
        "start": start,
        "adjustment": "all",
        "feed": os.getenv("ALPACA_DATA_FEED", "iex"),
        "limit": 10000,
    }
    dates: list[str] = []
    closes: list[float] = []
    vols: list[float] = []
    page = None
    for _ in range(20):
        if page:
            params["page_token"] = page
        try:
            r = _session.get(f"{_data_base()}/v2/stocks/{symbol}/bars", headers=_headers(), params=params, timeout=15)
        except requests.RequestException as e:
            raise MarketDataError(f"bars fetch failed for {symbol}: {e}") from e
        if r.status_code != 200:
            raise MarketDataError(f"bars {symbol}: HTTP {r.status_code} {r.text[:120]}")
        data = r.json()
        for b in data.get("bars") or []:
            dates.append(b["t"][:10])
            closes.append(float(b["c"]))
            vols.append(float(b.get("v") or 0.0))
        page = data.get("next_page_token")
        if not page:
            break
    with _lock:
        _bars_cache[symbol] = (dates, closes)
        _vol_cache[symbol] = vols
        _bars_at[symbol] = _t.time()
    return dates, closes


_vol_cache: dict[str, list[float]] = {}


def daily_volumes(symbol: str) -> list[float]:
    """Daily share volume aligned with daily_closes(symbol). [] when unknown."""
    symbol = symbol.upper()
    dates, _ = daily_closes(symbol)
    with _lock:
        v = _vol_cache.get(symbol) or []
    return v if len(v) == len(dates) else []


def volume_profile(symbol: str, as_of: Optional[date] = None, window: int = 120, bins: int = 40) -> Optional[dict]:
    """Where the stock actually traded over the last `window` sessions, from daily bars (a daily approximation of an
    intraday volume profile): the most-traded price (POC) and the value area holding 70% of the volume (VAL..VAH).
    Uses only data up to as_of. None when volume isn't available."""
    dates, closes = daily_closes(symbol)
    vols = daily_volumes(symbol)
    if not vols:
        return None
    i = _index_on_or_before(dates, (as_of or today()).isoformat())
    if i < 40:
        return None
    lo_i = max(0, i - window + 1)
    px, vv = closes[lo_i: i + 1], vols[lo_i: i + 1]
    tot = sum(vv)
    lo, hi = min(px), max(px)
    if tot <= 0 or hi <= lo:
        return None
    w = (hi - lo) / bins
    hist = [0.0] * bins
    for p_, v_ in zip(px, vv):
        hist[min(bins - 1, int((p_ - lo) / w))] += v_
    poc_b = max(range(bins), key=lambda b: hist[b])
    a = b = poc_b
    acc = hist[poc_b]
    while acc < 0.7 * tot and (a > 0 or b < bins - 1):
        left = hist[a - 1] if a > 0 else -1.0
        right = hist[b + 1] if b < bins - 1 else -1.0
        if right >= left:
            b += 1; acc += hist[b]
        else:
            a -= 1; acc += hist[a]
    recent = vols[max(0, i - 4): i + 1]; base = vols[max(0, i - 59): i + 1]
    return {"poc": lo + (poc_b + 0.5) * w, "val": lo + a * w, "vah": lo + (b + 1) * w, "close": closes[i],
            "rvol": (sum(recent) / len(recent)) / (sum(base) / len(base)) if base and sum(base) > 0 else 1.0,
            "window": window}


def vp_features(symbol: str, as_of: Optional[date] = None) -> dict:
    """Volume-profile features (0 when unknown): where today's price sits versus where the stock has traded."""
    try:
        vp = volume_profile(symbol, as_of)
    except Exception:
        vp = None
    if not vp:
        return {"vp_poc_dist": 0.0, "vp_vah_dist": 0.0, "vp_val_dist": 0.0, "vp_above_value": 0.0, "vp_below_value": 0.0, "rvol": 1.0}
    c = vp["close"]
    return {"vp_poc_dist": c / vp["poc"] - 1, "vp_vah_dist": c / vp["vah"] - 1, "vp_val_dist": c / vp["val"] - 1,
            "vp_above_value": 1.0 if c > vp["vah"] else 0.0, "vp_below_value": 1.0 if c < vp["val"] else 0.0,
            "rvol": max(0.1, min(5.0, vp["rvol"]))}


# ---------------------------------------------------------------------------------------------------------------
# Trend lines.
#   SMA 20  - plain 20-day average: every day counts the same, so it turns late.
#   ALMA    - Arnaud Legoux Moving Average (Legoux & Kouzis-Loukas, 2009): weights on a fixed bell curve placed
#             near the newest days (offset 0.85, width n/6). Less lag and less noise than a plain average.
#   MuLine  - MuLabs' trend line. ALMA's bell curve, made adaptive, volume-aware and noise-proof:
#             1. the bell adapts to how cleanly the stock is moving (Kaufman's efficiency ratio over the window):
#                a clean trend pulls it onto the newest days and narrows it (turns sooner); a choppy tape widens
#                it (smoother);
#             2. each day is weighted by its volume versus the window's average (square root, capped 0.5..2x), so
#                moves with real money behind them count more than quiet drifts;
#             3. a noise band: the line's direction only flips once it pulls back from its high (or low) by more
#                than MU_BAND x the stock's normal daily move, so ordinary wiggles don't count as a turn.
#             On simulated markets (tuned on one set, checked on two fresh ones) it turned ~0.3-0.4 days sooner
#             than ALMA with ~15% fewer false turns. trendlab.py races all three on real histories; the Brain page
#             shows that result, whatever it is.
#   Each value uses only that day and the days before it.
TREND_N = 21                                       # days in the window (MuLine and ALMA)
ALMA_N, ALMA_OFFSET, ALMA_SIGMA = TREND_N, 0.85, 6.0
MU_OFFSET = (0.90, 0.99)                           # bell position: choppy .. clean trend (0 oldest, 1 newest)
MU_SIGMA = (6.0, 14.0)                             # bell narrowness (width = n / sigma): choppy .. clean trend
MU_VOL_CAP = (0.5, 2.0)
MU_BAND = 0.25                                     # noise band, in units of the stock's typical daily move
TREND_LOOKBACK = 60                                # days shown on the chart and used to count turns


def alma_weights(n: int = 9, offset: float = 0.85, sigma: float = 6.0) -> list[float]:
    """Normalised bell-curve weights, oldest day first (they sum to 1)."""
    m, s = offset * (n - 1), n / sigma
    w = [math.exp(-((k - m) ** 2) / (2 * s * s)) for k in range(n)]
    tot = sum(w)
    return [x / tot for x in w]


def alma(values: list[float], n: int = 9, offset: float = 0.85, sigma: float = 6.0) -> Optional[float]:
    """ALMA of the last n values (None if there are fewer than n)."""
    if len(values) < n:
        return None
    return sum(w * v for w, v in zip(alma_weights(n, offset, sigma), values[-n:]))


def alma_series(values: list[float], n: int = ALMA_N, offset: float = ALMA_OFFSET, sigma: float = ALMA_SIGMA) -> list[Optional[float]]:
    """ALMA at every day (None until there are n days)."""
    w = alma_weights(n, offset, sigma)
    return [None if t < n - 1 else sum(a * b for a, b in zip(w, values[t - n + 1: t + 1])) for t in range(len(values))]


def sma_series(values: list[float], n: int = 20) -> list[Optional[float]]:
    out, run = [], 0.0
    for t, v in enumerate(values):
        run += v
        if t >= n:
            run -= values[t - n]
        out.append(run / n if t >= n - 1 else None)
    return out


def efficiency(window: list[float]) -> float:
    """Kaufman's efficiency ratio: net move / total distance travelled (1 = straight line, ~0 = going nowhere)."""
    path = sum(abs(b - a) for a, b in zip(window, window[1:]))
    return abs(window[-1] - window[0]) / path if path > 0 else 0.0


def muline_weights(window: list[float], vols: Optional[list[float]] = None) -> list[float]:
    """MuLine's weights for one window (oldest day first, sum 1)."""
    n = len(window)
    er = efficiency(window)
    offset = MU_OFFSET[0] + (MU_OFFSET[1] - MU_OFFSET[0]) * er
    sigma = MU_SIGMA[0] + (MU_SIGMA[1] - MU_SIGMA[0]) * er
    m, s = offset * (n - 1), n / sigma
    w = [math.exp(-((k - m) ** 2) / (2 * s * s)) for k in range(n)]
    if vols and len(vols) == n:
        avg = sum(vols) / n
        if avg > 0:
            w = [x * max(MU_VOL_CAP[0], min(MU_VOL_CAP[1], math.sqrt(max(v, 0.0) / avg))) for x, v in zip(w, vols)]
    tot = sum(w)
    return [x / tot for x in w]


def muline_series(values: list[float], vols: Optional[list[float]] = None, n: int = TREND_N) -> list[Optional[float]]:
    """MuLine at every day (None until there are n days). vols: daily volume aligned with values, or None."""
    use_v = vols if vols and len(vols) == len(values) else None
    out: list[Optional[float]] = []
    for t in range(len(values)):
        if t < n - 1:
            out.append(None)
            continue
        win = values[t - n + 1: t + 1]
        w = muline_weights(win, use_v[t - n + 1: t + 1] if use_v else None)
        out.append(sum(a * b for a, b in zip(w, win)))
    return out


def slope_dirs(line: list[Optional[float]]) -> list[int]:
    """Plain direction of a line each day: +1 up, -1 down (a flat day keeps the last direction), 0 before it starts."""
    out, prev = [], 0
    for t, v in enumerate(line):
        if t and v is not None and line[t - 1] is not None:
            d = 1 if v > line[t - 1] else -1 if v < line[t - 1] else 0
            prev = d or prev
        out.append(prev if v is not None else 0)
    return out


def band_dirs(line: list[Optional[float]], px: list[float], k: float = MU_BAND, win: int = 20) -> list[int]:
    """MuLine's direction each day: it only flips once the line pulls back from its latest high (low) by more than
    k x the stock's typical daily move (stdev of the last `win` daily % changes) x the line's level."""
    out, d, ext = [], 0, None
    for t, v in enumerate(line):
        if v is None:
            out.append(0)
            continue
        if ext is None:
            ext = v
            out.append(0)
            continue
        rets = [px[j] / px[j - 1] - 1 for j in range(max(1, t - win + 1), t + 1) if px[j - 1] > 0]
        if len(rets) > 2:
            m = sum(rets) / len(rets)
            sd = math.sqrt(sum((r - m) ** 2 for r in rets) / len(rets))
        else:
            sd = 0.01
        thr = k * sd * v
        if d >= 0:
            if v > ext:
                ext = v
                d = d or 1
            elif v < ext - thr:
                d, ext = -1, v
        else:
            if v < ext:
                ext = v
            elif v > ext + thr:
                d, ext = 1, v
        out.append(d)
    return out


def dir_turns(dirs: list[int]) -> tuple[int, int, int]:
    """(direction now, days since it last turned, number of turns) from a daily direction list."""
    age, flips, prev = 0, 0, 0
    for d in dirs:
        if d and prev and d != prev:
            flips += 1
            age = 0
        prev = d or prev
        age += 1 if prev else 0
    return prev, age, flips


def _turns(line: list[float]) -> tuple[int, int, int]:
    """(direction now +1/-1/0, days since it last turned, number of turns) for a line with no gaps."""
    age, flips, prev = 0, 0, 0
    for a, b in zip(line, line[1:]):
        d = 1 if b > a else -1 if b < a else 0
        if d and prev and d != prev:  # a flat day neither continues nor breaks the run
            flips += 1
            age = 0
        prev = d or prev
        age += 1
    return prev, age, flips


def trend_state(symbol: str, as_of: Optional[date] = None, chart: bool = False) -> Optional[dict]:
    """The stock's trend from its MuLine, next to a plain 20-day average, using only data up to as_of."""
    dates, closes = daily_closes(symbol)
    i = _index_on_or_before(dates, (as_of or today()).isoformat())
    need = TREND_N + TREND_LOOKBACK
    if i < need:
        return None
    lo_i = max(0, i - need - 20 + 1)
    px = closes[lo_i: i + 1]
    vols = daily_volumes(symbol)
    vv = vols[lo_i: i + 1] if vols else None
    mu = muline_series(px, vv)
    sm = sma_series(px, 20)
    m_tail, s_tail = mu[-(TREND_LOOKBACK + 1):], sm[-(TREND_LOOKBACK + 1):]
    if any(v is None for v in m_tail) or any(v is None for v in s_tail):
        return None
    # the noise band needs a little run-up, so direction is worked out over everything we have, then the last 60 days
    dirs = band_dirs(mu, px)[-TREND_LOOKBACK:]
    if not any(dirs):
        return None
    m_dir, m_age, m_flips = dir_turns(dirs)
    s_dir, s_age, s_flips = _turns(s_tail)
    # as_of: the newest bar's date. Off-session (weekend, holiday, before the open) it is the last session's, not
    # today's, so "turned today" needs it (2026-12-25, polish).
    out = {"dir": m_dir, "age": m_age, "flips": m_flips, "as_of": dates[i], "close": px[-1], "line": m_tail[-1],
           "dist": px[-1] / m_tail[-1] - 1 if m_tail[-1] else 0.0,
           "slope5": m_tail[-1] / m_tail[-6] - 1 if m_tail[-6] else 0.0,
           "clean": round(efficiency(px[-TREND_N:]), 3), "volume_aware": bool(vv),
           "sma_dir": s_dir, "sma_age": s_age, "sma_flips": s_flips,
           "params": {"n": TREND_N, "sma": 20, "days": TREND_LOOKBACK}}
    if chart:
        k = len(px) - TREND_LOOKBACK
        out["chart"] = {"dates": dates[i - TREND_LOOKBACK + 1: i + 1], "close": [round(v, 2) for v in px[k:]],
                        "line": [round(v, 2) for v in mu[k:]], "sma": [round(v, 2) for v in sm[k:]], "dir": dirs}
    return out


TREND_KEYS = ("mu_dist", "mu_slope", "mu_up", "mu_age", "mu_flips")


def trend_features(symbol: str, as_of: Optional[date] = None) -> dict:
    """MuLine features (0 when unknown). mu_up: +1 rising, -1 falling; mu_age: days since it turned (0..1 = 0..60);
    mu_flips: how choppy (turns in the last 60 days / 10); mu_dist: price vs the line; mu_slope: its 5-day change."""
    try:
        t = trend_state(symbol, as_of)
    except Exception:
        t = None
    if not t:
        return {k: 0.0 for k in TREND_KEYS}
    return {"mu_dist": max(-0.5, min(0.5, t["dist"])), "mu_slope": max(-0.3, min(0.3, t["slope5"])),
            "mu_up": float(t["dir"]), "mu_age": min(t["age"], TREND_LOOKBACK) / TREND_LOOKBACK,
            "mu_flips": t["flips"] / 10.0}


# When the trade latest_price last returned for each symbol happened: the trade's own time (ISO, UTC) or, when it fell
# back to the daily history, that close's date. A thin stock's latest trade on our one-exchange feed can be a day or
# more old while SPY's is seconds old (BETZ on Mon Nov 23 2026: Friday's $14.90 beside SPY up 4%), so a call's "vs the
# S&P" grade would mix two moments. last_trade_day lets the engine price SPY at the stock's moment instead.
_trade_at: dict = {}


def latest_price(symbol: str) -> float:
    try:
        r = _session.get(
            f"{_data_base()}/v2/stocks/{symbol.upper()}/trades/latest",
            headers=_headers(),
            params={"feed": os.getenv("ALPACA_DATA_FEED", "iex")},
            timeout=8,
        )
        if r.status_code == 200:
            tr = r.json().get("trade") or {}
            p = tr.get("p")
            if p:
                _trade_at[symbol.upper()] = tr.get("t")
                return float(p)
    except requests.RequestException:
        pass
    dates, closes = daily_closes(symbol)
    if not closes:
        raise MarketDataError(f"no price for {symbol}")
    _trade_at[symbol.upper()] = dates[-1]
    return closes[-1]


def last_trade_day(symbol: str) -> Optional[str]:
    """New York date (YYYY-MM-DD) of the price latest_price last returned for symbol, or None if unknown."""
    t = _trade_at.get(symbol.upper())
    if not t or not isinstance(t, str):
        return None
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", t):
        return t
    try:
        dt = datetime.fromisoformat(t[:19]).replace(tzinfo=timezone.utc)
    except ValueError:
        return None
    return (dt.astimezone(NY) if NY else dt - timedelta(hours=5)).date().isoformat()


_range_cache: dict = {}
RANGE_SYMBOLS = ("SPY", "QQQ", "IWM", "DIA")
RANGE_TTL = 20  # seconds


def day_range(symbol: str = "SPY") -> dict:
    """The latest regular session's open/high/low, the latest price and where that price sits in the day's range
    (0 = at the low, 1 = at the high). Daily bars and trades come from our stock feed (IEX by default: one exchange,
    so the high and low can differ from the official ones by a few cents). Index funds only; cached RANGE_TTL seconds."""
    import time as _t
    symbol = (symbol or "").upper().strip()
    if symbol not in RANGE_SYMBOLS:
        raise MarketDataError("day_range covers " + ", ".join(RANGE_SYMBOLS))
    hit = _range_cache.get(symbol)
    if hit and _t.time() - hit[0] < RANGE_TTL:
        return hit[1]
    feed = os.getenv("ALPACA_DATA_FEED", "iex")
    try:
        r = _session.get(f"{_data_base()}/v2/stocks/{symbol}/snapshot", headers=_headers(), params={"feed": feed}, timeout=8)
    except requests.RequestException as e:
        raise MarketDataError(f"snapshot fetch failed for {symbol}: {e}") from e
    if r.status_code != 200:
        raise MarketDataError(f"snapshot {symbol}: HTTP {r.status_code}")
    d = r.json()
    bar, prev, trade = d.get("dailyBar") or {}, d.get("prevDailyBar") or {}, d.get("latestTrade") or {}
    if not bar.get("h") or not bar.get("l"):
        raise MarketDataError(f"no daily bar for {symbol}")
    day = str(bar.get("t") or "")[:10]
    open_now = is_open()
    live = bool(open_now and day == today().isoformat() and trade.get("p"))
    last = float(trade["p"]) if live else float(bar["c"])  # after hours the session is judged on its own close
    hi, lo = max(float(bar["h"]), last), min(float(bar["l"]), last)
    out = {"symbol": symbol, "session": day, "live": live, "market_open": bool(open_now), "open": float(bar["o"]),
           "high": hi, "low": lo, "last": last, "last_at": trade.get("t") if live else None,
           "prev_close": float(prev["c"]) if prev.get("c") else None,
           "range_pos": round((last - lo) / (hi - lo), 4) if hi > lo else None,
           "feed": feed, "as_of": datetime.now(timezone.utc).isoformat()}
    _range_cache[symbol] = (_t.time(), out)
    return out


def _index_on_or_before(dates: list[str], d: str) -> int:
    return bisect.bisect_right(dates, d) - 1


def price_on(symbol: str, d: Optional[date] = None) -> tuple[str, float]:
    """(date_used, price). d=None or today → latest live price."""
    if d is None or d >= today():
        return today().isoformat(), latest_price(symbol)
    dates, closes = daily_closes(symbol)
    i = _index_on_or_before(dates, d.isoformat())
    if i < 0:
        raise MarketDataError(f"no history for {symbol} on/before {d}")
    return dates[i], closes[i]


def close_on_or_after(symbol: str, d: date) -> Optional[tuple[str, float]]:
    dates, closes = daily_closes(symbol)
    i = bisect.bisect_left(dates, d.isoformat())
    if i >= len(dates):
        return None
    return dates[i], closes[i]


# Daily bars come split-adjusted ("adjustment": "all"), but a real-time pick's entry_price is the raw trade at the
# time. After a split the adjusted history rescales, so raw entry vs adjusted later close read as a fake move (ITA's
# 3-for-1 in Nov 2026 graded 39 real-time calls at -66%, SOXX's at -69%). split_factor says how to put the entry on
# the history's scale: the history's own close on the entry date divided by entry_price, snapped to a split ratio.
SPLIT_RATIOS = sorted({float(n) for n in (2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 25, 30, 40, 50, 100)}
                      | {1.0 / n for n in (2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 25, 30, 40, 50, 100)}
                      | {1.5, 2.0 / 3.0, 2.5, 0.4})
SPLIT_SAME = 1.35   # entry within this of the history's close that day: same scale (an intraday move, not a split)
SPLIT_SNAP = 0.07   # history/entry within 7% of a split ratio: that split happened since entry


def split_factor(dates: list[str], closes: list[float], entry_date: str, entry_price: float) -> Optional[float]:
    """1.0 when entry_price is on the same scale as the (adjusted) history, the split ratio f (history = entry * f)
    when a split happened since, or None when the two disagree with no split ratio to explain it (bad data: don't
    grade it). Uses only the history's close on/before the entry date, never a later price."""
    try:
        e = float(entry_price)
    except (TypeError, ValueError):
        return None
    i = _index_on_or_before(dates, str(entry_date)[:10])
    if i < 0 or not (e > 0) or not (closes[i] > 0):
        return 1.0  # nothing to compare with: leave as before
    r = float(closes[i]) / e
    if abs(math.log(r)) <= math.log(SPLIT_SAME):
        return 1.0
    f = min(SPLIT_RATIOS, key=lambda x: abs(math.log(r / x)))
    return f if abs(math.log(r / f)) <= math.log(1.0 + SPLIT_SNAP) else None


# A company bought out, delisted or gone bust stops trading: its history just ends, so a later checkpoint has no close
# and the pick was never graded (ROKU after the Fox deal closed in Nov 2026: 8 real-time picks). Leaving those out is
# survivorship bias creeping into the real-time record. The usual fix (CRSP's delisting return) is to grade the pick at
# its last price, as if the position turned to cash then, while the S&P runs on to the checkpoint.
STOPPED_DAYS = 21  # history ends 3+ weeks before the S&P's: not a quiet day or a short halt


def stopped_trading(symbol: str, dates: list[str], on: Optional[date] = None) -> Optional[str]:
    """The last trading date if `symbol` has stopped trading, else None. Both must hold: its history ends STOPPED_DAYS+
    calendar days before SPY's latest bar (and before `on`, when given), and Alpaca no longer lists it as an active,
    tradable stock. None when it can't tell (no history, a data error): such a pick simply waits, as before."""
    if not dates:
        return None
    last = str(dates[-1])[:10]
    if on is not None and last >= on.isoformat():
        return None
    try:
        spy_dates, _ = daily_closes("SPY")
    except MarketDataError:
        return None
    if not spy_dates or (date.fromisoformat(spy_dates[-1][:10]) - date.fromisoformat(last)).days < STOPPED_DAYS:
        return None
    try:
        info = asset_info(symbol)
    except MarketDataError:
        return None
    return last if info is None else None


# "Same yardstick" (docs/feature_ideas.md 2026-12-06). daily_closes is split AND dividend adjusted, so a practice call
# (entry = the history's close on its date) is graded on total return: dividends paid during the hold are folded in, for
# the stock and for SPY. A real-time call's entry is a raw live price, so its grade is price change only. To put both on
# one basis the grader also needs, for real-time calls, how much the dividend adjustment has scaled the history on the
# entry date: ratio(d) = dividend-and-split-adjusted close / split-only close (1.0 from the last ex-date on, below 1.0
# before each ex-date, by the dividend's share of the price). Read from two fetches of the same bars; a cheap array.
_ratio_cache: dict = {}  # its own name: sharing _div_cache with cash_dividends mixed up the two
_ratio_at: dict[str, float] = {}
_ratio_bad: dict[str, float] = {}  # symbol -> when its two histories last disagreed (see dividend_ratio)
RATIO_BAD_TTL = 1800.0  # seconds before such a symbol is tried again
DIV_SAME = 1e-3  # both histories must agree on the latest close to within this (else one is stale: refetch once)


def _split_only_closes(symbol: str) -> tuple[list[str], list[float]]:
    start = (today() - timedelta(days=365 * HISTORY_YEARS + 30)).isoformat()
    params = {"timeframe": "1Day", "start": start, "adjustment": "split",
              "feed": os.getenv("ALPACA_DATA_FEED", "iex"), "limit": 10000}
    dates: list[str] = []
    closes: list[float] = []
    page = None
    for _ in range(20):
        if page:
            params["page_token"] = page
        try:
            r = _session.get(f"{_data_base()}/v2/stocks/{symbol}/bars", headers=_headers(), params=params, timeout=15)
        except requests.RequestException as e:
            raise MarketDataError(f"split bars fetch failed for {symbol}: {e}") from e
        if r.status_code != 200:
            raise MarketDataError(f"split bars {symbol}: HTTP {r.status_code} {r.text[:120]}")
        data = r.json()
        for b in data.get("bars") or []:
            dates.append(b["t"][:10])
            closes.append(float(b["c"]))
        page = data.get("next_page_token")
        if not page:
            break
    return dates, closes


def dividend_ratio(symbol: str) -> tuple[list[str], "array"]:
    """(dates ascending, ratio) with ratio = daily_closes' close / the split-only close on that date: the factor by
    which dividends paid after that date have scaled the adjusted history down (1.0 = none since). Cached per process
    like daily_closes. Raises MarketDataError without a data key (tests, local runs) or when the two histories don't
    agree on the latest close (one of them predates an adjustment; refetched once first)."""
    from array import array
    import time as _t
    symbol = symbol.upper()
    with _lock:
        if symbol in _ratio_cache and _t.time() - _ratio_at.get(symbol, 0) < BARS_TTL:
            return _ratio_cache[symbol]
        # On an ex-date morning the adjusted history is already scaled down but has no bar for the day yet, so the two
        # disagree until the open. Without this, every pick graded refetched SPY twice on SPY's ex-date (2026-12-18:
        # HTTP 429 and ten failed learning runs in a row).
        if _t.time() - _ratio_bad.get(symbol, float("-inf")) < RATIO_BAD_TTL:
            raise MarketDataError(f"adjusted histories disagree for {symbol} (checked recently)")
    if not os.getenv("ALPACA_API_KEY"):
        raise MarketDataError("no market data key")
    sd, sc = _split_only_closes(symbol)
    if not sd:
        raise MarketDataError(f"no split-only history for {symbol}")
    for attempt in range(2):
        ad, ac = daily_closes(symbol)
        pos = {d: i for i, d in enumerate(ad)}
        dates: list[str] = []
        ratio = array("d")
        for d, c in zip(sd, sc):
            i = pos.get(d)
            if i is not None and c > 0 and ac[i] > 0:
                dates.append(ad[i])  # the adjusted history's own string (same value): no second copy per cached symbol
                ratio.append(ac[i] / c)
        if dates and abs(ratio[-1] - 1.0) <= DIV_SAME and dates[-1] == ad[-1]:
            break
        if attempt == 0:  # the cached adjusted history is older than the split-only one: fetch it again
            with _lock:
                _bars_cache.pop(symbol, None)
                _bars_at.pop(symbol, None)
    else:
        with _lock:
            _ratio_bad[symbol] = _t.time()
        raise MarketDataError(f"adjusted histories disagree for {symbol}")
    with _lock:
        _ratio_bad.pop(symbol, None)
        _ratio_cache[symbol] = (dates, ratio)
        _ratio_at[symbol] = _t.time()
    return dates, ratio


def total_return(dates: list[str], closes: list[float], entry_date: str, eval_date: str,
                 entry_price: Optional[float] = None, f: float = 1.0, ratio=None) -> Optional[float]:
    """Return with dividends reinvested from the entry to eval_date's close, read within ONE adjusted history (so any
    later re-adjustment scales both ends alike). entry_price None: the entry was the entry date's close (a practice
    call): closes[eval] / closes[entry] - 1. Otherwise a raw price paid on entry_date (a real-time call), put on the
    history's scale with the split factor f and the dividend ratio on the entry date (dividend_ratio's (dates, ratio)).
    None when a needed close or ratio is missing. Never reads a close after eval_date."""
    ic = _index_on_or_before(dates, str(eval_date)[:10])
    if ic < 0 or dates[ic] != str(eval_date)[:10] or not closes[ic] > 0:
        return None
    if entry_price is None:
        ie = _index_on_or_before(dates, str(entry_date)[:10])
        if ie < 0 or ie > ic or not closes[ie] > 0:
            return None
        return closes[ic] / closes[ie] - 1.0
    if ratio is None:
        return None
    rd, rv = ratio
    j = _index_on_or_before(rd, str(entry_date)[:10])
    try:
        e = float(entry_price) * float(f) * (rv[j] if j >= 0 else 0.0)
    except (TypeError, ValueError):
        return None
    return closes[ic] / e - 1.0 if e > 0 else None


def _ret(closes: list[float], i: int, lag: int) -> float:
    if i - lag < 0 or closes[i - lag] <= 0:
        return 0.0
    return closes[i] / closes[i - lag] - 1.0


def mom_12_1(closes: list[float], i: int) -> float:
    """12-1 momentum (Jegadeesh & Titman 1993): return from ~12 months ago to ~1 month ago, skipping the latest
    month (which tends to reverse). Equals (1 + mom250) / (1 + mom20) - 1."""
    if i < 250 or closes[i - 250] <= 0:
        return 0.0
    return closes[i - 20] / closes[i - 250] - 1.0


def fip_id(closes: list[float], i: int) -> float:
    """Information discreteness ("frog in the pan", Da, Gurun & Warachka 2014) over the 12-1 window:
    sign(12-1 return) * (% down days - % up days). Near -1 = the move came as many small steady steps
    (continuous, tends to persist); near +1 = it came from a few big jumps (discrete, tends to fade).
    0.0 when there is not a year of history."""
    if i < 250 or closes[i - 250] <= 0:
        return 0.0
    pret = closes[i - 20] / closes[i - 250] - 1.0
    ups = downs = n = 0
    for k in range(i - 249, i - 19):
        if closes[k - 1] <= 0:
            continue
        n += 1
        if closes[k] > closes[k - 1]:
            ups += 1
        elif closes[k] < closes[k - 1]:
            downs += 1
    if n == 0 or pret == 0:
        return 0.0
    return (1.0 if pret > 0 else -1.0) * (downs - ups) / n


def fip_features(symbol: str, as_of: Optional[date] = None) -> dict:
    """{"fip_id": ...} using closes up to as_of only."""
    dates, closes = daily_closes(symbol)
    i = _index_on_or_before(dates, (as_of or today()).isoformat())
    return {"fip_id": fip_id(closes, i) if i >= 0 else 0.0}


def max5(closes: list[float], i: int, window: int = 21) -> float:
    """Lottery-ness ("MAX", Bali, Cakici & Whitelaw 2011; MAX5 as in Bali, Brown, Murray & Tang 2017): the average
    of the 5 biggest daily returns over the last `window` sessions up to index i only. Stocks with big recent
    up-days attract lottery-seeking buyers, get overpriced and tend to lag afterwards. 0.0 without a month of
    history."""
    if i < window:
        return 0.0
    rets = sorted((closes[k] / closes[k - 1] - 1.0 for k in range(i - window + 1, i + 1) if closes[k - 1] > 0),
                  reverse=True)
    if len(rets) < 10:
        return 0.0
    top = rets[:5]
    return max(-0.5, min(1.0, sum(top) / len(top)))


def max_features(symbol: str, as_of: Optional[date] = None) -> dict:
    """{"max5": ...} using closes up to as_of only."""
    dates, closes = daily_closes(symbol)
    i = _index_on_or_before(dates, (as_of or today()).isoformat())
    return {"max5": max5(closes, i) if i >= 0 else 0.0}


def mom_12_7(closes: list[float], i: int) -> float:
    """Intermediate-horizon momentum ("echo", Novy-Marx 2012): return from ~12 months ago to ~6 months ago
    (months t-12 to t-7), leaving out the most recent six months. Novy-Marx found this older leg, not the recent
    one, drives most of momentum's profits. Uses closes up to index i only; 0.0 without a year of history."""
    if i < 250 or closes[i - 250] <= 0:
        return 0.0
    return closes[i - 125] / closes[i - 250] - 1.0


def echo_features(symbol: str, as_of: Optional[date] = None) -> dict:
    """{"mom_12_7": ...} using closes up to as_of only."""
    dates, closes = daily_closes(symbol)
    i = _index_on_or_before(dates, (as_of or today()).isoformat())
    return {"mom_12_7": mom_12_7(closes, i) if i >= 0 else 0.0}


def mad(closes: list[float], i: int) -> float:
    """Moving average distance (Avramov, Kaplanski & Subrahmanyam 2021): 21-day average close over the 200-day
    average close, minus 1. Stocks whose short average sits far above their long one tend to keep outperforming
    for months (anchoring on the long average). Uses closes up to index i only; 0.0 without 200 days of history."""
    if i < 199:
        return 0.0
    ma200 = sum(closes[i - 199: i + 1]) / 200.0
    if ma200 <= 0:
        return 0.0
    ma21 = sum(closes[i - 20: i + 1]) / 21.0
    return max(-0.9, min(3.0, ma21 / ma200 - 1.0))


def mad_features(symbol: str, as_of: Optional[date] = None) -> dict:
    """{"mad": ...} using closes up to as_of only."""
    dates, closes = daily_closes(symbol)
    i = _index_on_or_before(dates, (as_of or today()).isoformat())
    return {"mad": mad(closes, i) if i >= 0 else 0.0}


def amihud(closes: list[float], vols: list[float], i: int, window: int = 252) -> float:
    """Amihud (2002) illiquidity: the average daily |return| per dollar traded over the last `window` sessions up to
    index i only, i.e. how far the price moves for each dollar of trading. Illiquid stocks have earned a premium
    (higher later returns) to make up for being costly to trade. Stored as log(1 + 1e8 * ILLIQ) so it is
    non-negative and not dominated by a few tiny stocks; uses our feed's volume (IEX by default, a slice of total
    volume), which is fine for ranking stocks against each other. 0.0 without ~6 months of priced volume."""
    if i < 1 or len(vols) != len(closes):
        return 0.0
    vals = []
    for k in range(max(1, i - window + 1), i + 1):
        a, b, v = closes[k - 1], closes[k], vols[k]
        if a <= 0 or b <= 0 or v <= 0:
            continue
        vals.append(abs(b / a - 1.0) / (b * v))
    if len(vals) < 120:
        return 0.0
    return max(0.0, min(15.0, math.log1p(1e8 * sum(vals) / len(vals))))


def amihud_features(symbol: str, as_of: Optional[date] = None) -> dict:
    """{"amihud": ...} using closes and volumes up to as_of only."""
    dates, closes = daily_closes(symbol)
    vols = daily_volumes(symbol)
    i = _index_on_or_before(dates, (as_of or today()).isoformat())
    return {"amihud": amihud(closes, vols, i) if i >= 0 else 0.0}


def co(closes: list[float], vols: list[float], i: int, months: int = 12, block: int = 21) -> float:
    """Continuing overreaction (Byun, Lim & Yun 2016): a weighted average of signed trading volume over the past
    year. Split the last `months` * 21 sessions (up to index i only) into ~monthly blocks; each block contributes
    sign(block return) * block volume, with linearly declining weights (12 for the latest month down to 1), scaled
    by the average block volume and the weight sum, so the value runs from -1 (heavy volume on down months) to +1
    (heavy volume on up months). Volume confirms the move: the paper buys high CO and sells low CO, and finds CO
    predicts returns better than past returns alone. 0.0 without a year of priced volume."""
    n = months * block
    if i < n or len(vols) != len(closes):
        return 0.0
    sv, vs, ws = 0.0, [], 0.0
    for j in range(months):  # j = 0 is the latest month
        hi, lo = i - j * block, i - (j + 1) * block  # block covers closes lo+1..hi, return from close[lo] to close[hi]
        a, b = closes[lo], closes[hi]
        v = sum(vols[lo + 1: hi + 1])
        if a <= 0 or b <= 0 or v <= 0:
            return 0.0
        w = float(months - j)
        sv += w * (1.0 if b > a else -1.0 if b < a else 0.0) * v
        vs.append(v)
        ws += w
    mv = sum(vs) / len(vs)
    return max(-1.0, min(1.0, sv / (mv * ws))) if mv > 0 else 0.0


def co_features(symbol: str, as_of: Optional[date] = None) -> dict:
    """{"co": ...} using closes and volumes up to as_of only."""
    dates, closes = daily_closes(symbol)
    vols = daily_volumes(symbol)
    i = _index_on_or_before(dates, (as_of or today()).isoformat())
    return {"co": co(closes, vols, i) if i >= 0 else 0.0}


def seas(dates: list[str], closes: list[float], i: int, years: int = 4, window: int = 63) -> float:
    """Return seasonality (Heston & Sadka 2008; Keloharju, Linnainmaa & Nyberg 2016): stocks that did well in the
    same season of past years tend to do well in that season again. For each of the last `years` years with data,
    the stock's return over the ~3 months (`window` sessions, about our 90-day hold) that started one, two, ...
    years before the pick's date; the average of those. Every window ends at least ~9 months before index i, so
    only data up to i is used. 0.0 without at least one past-year window."""
    if i < window or i >= len(dates) or len(dates) != len(closes):
        return 0.0
    d = date.fromisoformat(dates[i])
    rets = []
    for y in range(1, years + 1):
        start = (d - timedelta(days=365 * y)).isoformat()
        a = _index_on_or_before(dates, start)
        b = a + window
        if a < 0 or b > i or closes[a] <= 0:
            continue
        if (date.fromisoformat(start) - date.fromisoformat(dates[a])).days > 7:  # a gap in the data: skip that year
            continue
        rets.append(closes[b] / closes[a] - 1.0)
    if not rets:
        return 0.0
    return max(-0.9, min(3.0, sum(rets) / len(rets)))


def seas_features(symbol: str, as_of: Optional[date] = None) -> dict:
    """{"seas": ...} using closes up to as_of only."""
    dates, closes = daily_closes(symbol)
    i = _index_on_or_before(dates, (as_of or today()).isoformat())
    return {"seas": seas(dates, closes, i) if i >= 0 else 0.0}


def dbeta(dates: list[str], closes: list[float], sdates: list[str], scloses: list[float], i: int,
          window: int = 252) -> float:
    """Relative downside beta (Ang, Chen & Xing 2006, "Downside Risk"): the stock's beta to SPY measured only on
    days the market return was below its own average over the window, minus its ordinary beta. Investors dislike
    stocks that fall hardest when the market falls and demand a premium to hold them, so high downside beta (beyond
    plain beta) has earned more. Daily returns over the last `window` sessions up to index i only; clipped to
    [-3, 3]; 0.0 without ~6 months of matched history including 50 below-average market days."""
    if i < 2 or not sdates:
        return 0.0
    spx = {d: c for d, c in zip(sdates, scloses)}
    rs: list[float] = []
    ms: list[float] = []
    for k in range(max(1, i - window + 1), i + 1):
        a, b = closes[k - 1], closes[k]
        sa, sb = spx.get(dates[k - 1]), spx.get(dates[k])
        if a <= 0 or not sa or not sb or sa <= 0:
            continue
        rs.append(b / a - 1.0)
        ms.append(sb / sa - 1.0)
    if len(rs) < 120:
        return 0.0

    def _b(xs, ys):
        n = len(xs)
        mx, my = sum(xs) / n, sum(ys) / n
        vy = sum((y - my) ** 2 for y in ys) / n
        return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / n / vy if vy > 1e-12 else None

    mm = sum(ms) / len(ms)
    down = [(x, y) for x, y in zip(rs, ms) if y < mm]
    if len(down) < 50:
        return 0.0
    b_all = _b(rs, ms)
    b_dn = _b([x for x, _ in down], [y for _, y in down])
    if b_all is None or b_dn is None:
        return 0.0
    return max(-3.0, min(3.0, b_dn - b_all))


def dbeta_features(symbol: str, as_of: Optional[date] = None) -> dict:
    """{"dbeta": ...} using closes (stock and SPY) up to as_of only."""
    dates, closes = daily_closes(symbol)
    sdates, scloses = daily_closes("SPY")
    i = _index_on_or_before(dates, (as_of or today()).isoformat())
    return {"dbeta": dbeta(dates, closes, sdates, scloses, i) if i >= 0 else 0.0}


IVOL_NEUTRAL = 0.30  # typical annualized idiosyncratic volatility, used when there isn't enough history


def ivol(dates: list[str], closes: list[float], sdates: list[str], scloses: list[float], i: int,
         window: int = 21) -> float:
    """Idiosyncratic volatility (Ang, Hodrick, Xing & Zhang 2006, "The Cross-Section of Volatility and Expected
    Returns"): the annualized standard deviation of the stock's daily returns left over after removing what SPY
    explains (market model fitted on the same window), over the last `window` sessions (~1 month, as in the paper)
    up to index i only. Stocks with high idiosyncratic volatility have earned strikingly low returns ("the IVOL
    puzzle"). Clipped to [0, 3]; IVOL_NEUTRAL without 15 matched days."""
    if i < 2 or not sdates:
        return IVOL_NEUTRAL
    spx = {d: c for d, c in zip(sdates, scloses)}
    rs: list[float] = []
    ms: list[float] = []
    for k in range(max(1, i - window + 1), i + 1):
        a, b = closes[k - 1], closes[k]
        sa, sb = spx.get(dates[k - 1]), spx.get(dates[k])
        if a <= 0 or not sa or not sb or sa <= 0:
            continue
        rs.append(b / a - 1.0)
        ms.append(sb / sa - 1.0)
    n = len(rs)
    if n < 15:
        return IVOL_NEUTRAL
    mr, mm = sum(rs) / n, sum(ms) / n
    var_m = sum((y - mm) ** 2 for y in ms) / n
    beta = sum((x - mr) * (y - mm) for x, y in zip(rs, ms)) / n / var_m if var_m > 1e-12 else 0.0
    e = [(x - mr) - beta * (y - mm) for x, y in zip(rs, ms)]
    sd = math.sqrt(sum(v * v for v in e) / (n - 2))
    return max(0.0, min(3.0, sd * math.sqrt(252)))


def ivol_features(symbol: str, as_of: Optional[date] = None) -> dict:
    """{"ivol": ...} using closes (stock and SPY) up to as_of only."""
    dates, closes = daily_closes(symbol)
    sdates, scloses = daily_closes("SPY")
    i = _index_on_or_before(dates, (as_of or today()).isoformat())
    return {"ivol": ivol(dates, closes, sdates, scloses, i) if i >= 0 else IVOL_NEUTRAL}


def ltr(closes: list[float], i: int, skip: int = 252, window: int = 756, min_len: int = 252) -> float:
    """Long-term reversal (De Bondt & Thaler 1985, "Does the Stock Market Overreact?"): stocks that were the biggest
    losers over the past three to five years went on to beat the biggest winners, as investors overreact to a long
    run of bad (or good) news. The stock's return from up to ~3 years (`window` sessions) ago to ~1 year (`skip`
    sessions) ago, skipping the latest year so 12-month momentum is not mixed in. With less than three years of
    data the formation period starts at the first close, so long as it covers at least `min_len` sessions (one year).
    Uses only closes up to index i. Clipped to [-0.95, 10]; 0.0 without enough history."""
    if i >= len(closes):
        return 0.0
    b = i - skip
    a = max(0, i - window)
    if b - a < min_len or closes[a] <= 0 or closes[b] <= 0:
        return 0.0
    return max(-0.95, min(10.0, closes[b] / closes[a] - 1.0))


def ltr_features(symbol: str, as_of: Optional[date] = None) -> dict:
    """{"ltr": ...} using closes up to as_of only."""
    dates, closes = daily_closes(symbol)
    i = _index_on_or_before(dates, (as_of or today()).isoformat())
    return {"ltr": ltr(closes, i) if i >= 0 else 0.0}


DELAY_NEUTRAL = 0.20  # typical price delay for a liquid stock over a year of weekly returns, used without enough history


def _r2(y: list[float], xs: list[list[float]]) -> Optional[float]:
    """R-squared of an OLS fit of y on the columns xs plus a constant (normal equations, Gaussian elimination)."""
    n, p = len(y), len(xs) + 1
    cols = [[1.0] * n] + xs
    a = [[sum(cols[r][t] * cols[c][t] for t in range(n)) for c in range(p)] + [sum(cols[r][t] * y[t] for t in range(n))]
         for r in range(p)]
    for c in range(p):
        piv = max(range(c, p), key=lambda r: abs(a[r][c]))
        if abs(a[piv][c]) < 1e-14:
            return None
        a[c], a[piv] = a[piv], a[c]
        for r in range(p):
            if r != c:
                f = a[r][c] / a[c][c]
                for k in range(c, p + 1):
                    a[r][k] -= f * a[c][k]
    coef = [a[r][p] / a[r][r] for r in range(p)]
    my = sum(y) / n
    sst = sum((v - my) ** 2 for v in y)
    if sst <= 1e-14:
        return None
    sse = sum((y[t] - sum(coef[c] * cols[c][t] for c in range(p))) ** 2 for t in range(n))
    return max(0.0, 1.0 - sse / sst)


def delay(dates: list[str], closes: list[float], sdates: list[str], scloses: list[float], i: int,
          weeks: int = 52, step: int = 5, lags: int = 4, min_weeks: int = 40) -> float:
    """Price delay (Hou & Moskowitz 2005, "Market Frictions, Price Delay, and the Cross-Section of Expected
    Returns"): how slowly a stock's price takes in market-wide news. Weekly (5-session) returns of the stock over the
    last `weeks` weeks up to index i are regressed on SPY's same-week return, then again adding SPY's returns from
    the previous `lags` weeks; D1 = 1 - R2(same week only) / R2(with lags). Near 0: the stock reacts to the market
    at once; near 1: much of its market response comes weeks late. The paper finds the most delayed stocks earned a
    large premium (a friction / neglect premium). Uses only closes up to index i. Clipped to [0, 1]; DELAY_NEUTRAL
    without `min_weeks` usable weeks or when the fit is degenerate."""
    if i < step * (lags + min_weeks) or i >= len(closes) or not sdates:
        return DELAY_NEUTRAL
    spx = {d: c for d, c in zip(sdates, scloses)}
    pts = list(range(i, max(-1, i - step * (weeks + lags) - 1), -step))[::-1]  # session indices, oldest first
    rs: list[Optional[float]] = []
    ms: list[Optional[float]] = []
    for a, b in zip(pts, pts[1:]):
        ca, cb, sa, sb = closes[a], closes[b], spx.get(dates[a]), spx.get(dates[b])
        ok = ca > 0 and sa and sb and sa > 0
        rs.append(cb / ca - 1.0 if ok else None)
        ms.append(sb / sa - 1.0 if ok else None)
    y: list[float] = []
    x: list[list[float]] = [[] for _ in range(lags + 1)]
    for t in range(lags, len(rs)):
        win = [ms[t - l] for l in range(lags + 1)]
        if rs[t] is None or any(v is None for v in win):
            continue
        y.append(rs[t])
        for l in range(lags + 1):
            x[l].append(win[l])
    if len(y) < min_weeks:
        return DELAY_NEUTRAL
    r_full = _r2(y, x)
    r_same = _r2(y, x[:1])
    if r_full is None or r_same is None or r_full <= 1e-9:
        return DELAY_NEUTRAL
    return max(0.0, min(1.0, 1.0 - r_same / r_full))


def delay_features(symbol: str, as_of: Optional[date] = None) -> dict:
    """{"delay": ...} using closes (stock and SPY) up to as_of only."""
    dates, closes = daily_closes(symbol)
    sdates, scloses = daily_closes("SPY")
    i = _index_on_or_before(dates, (as_of or today()).isoformat())
    return {"delay": delay(dates, closes, sdates, scloses, i) if i >= 0 else DELAY_NEUTRAL}


def rskew(closes: list[float], i: int, window: int = 63, min_n: int = 40) -> float:
    """Realized skewness (Amaya, Christoffersen, Jacobs & Vasquez 2015, "Does realized skewness predict the
    cross-section of equity returns?"): the asymmetry of a stock's recent returns. Stocks whose returns have been
    strongly right-skewed (rare big up days, lottery-like) went on to earn less than left-skewed ones, read as
    investors overpaying for a small chance of a big win. The paper uses intraday returns; we only have daily closes,
    so this is the sample skewness of daily log returns over the last `window` sessions (~3 months) up to index i.
    Uses only closes up to index i. Clipped to [-5, 5]; 0.0 without `min_n` returns or with no variation."""
    if i >= len(closes) or i < 1:
        return 0.0
    rets = [math.log(closes[k] / closes[k - 1]) for k in range(max(1, i - window + 1), i + 1)
            if closes[k - 1] > 0 and closes[k] > 0]
    n = len(rets)
    if n < min_n:
        return 0.0
    m = sum(rets) / n
    m2 = sum((r - m) ** 2 for r in rets) / n
    if m2 <= 1e-14:
        return 0.0
    m3 = sum((r - m) ** 3 for r in rets) / n
    return max(-5.0, min(5.0, m3 / m2 ** 1.5))


def rskew_features(symbol: str, as_of: Optional[date] = None) -> dict:
    """{"rskew": ...} using closes up to as_of only."""
    dates, closes = daily_closes(symbol)
    i = _index_on_or_before(dates, (as_of or today()).isoformat())
    return {"rskew": rskew(closes, i) if i >= 0 else 0.0}


def coskew(dates: list[str], closes: list[float], sdates: list[str], scloses: list[float], i: int,
           window: int = 252, min_n: int = 150) -> float:
    """Coskewness (Harvey & Siddique 2000, "Conditional Skewness in Asset Pricing Tests"): how a stock moves when the
    market makes big moves either way. Standardized coskewness E[e * m^2] / (sqrt(E[e^2]) * E[m^2]), where e is the
    stock's residual from a market-model fit on SPY and m is SPY's demeaned return. Negative: the stock does worst
    exactly when the market swings hardest (it adds left tail to a portfolio), so investors demand a premium for it;
    the paper finds negatively coskewed stocks earned about 3.6% a year more. The paper uses 60 monthly returns; we use
    daily returns over the last `window` sessions (~1 year) up to index i. Uses only closes up to index i.
    Clipped to [-3, 3]; 0.0 without `min_n` matched days or with no variation."""
    if i < 1 or i >= len(closes) or not sdates:
        return 0.0
    spx = {d: c for d, c in zip(sdates, scloses)}
    rs: list[float] = []
    ms: list[float] = []
    for k in range(max(1, i - window + 1), i + 1):
        a, b = closes[k - 1], closes[k]
        sa, sb = spx.get(dates[k - 1]), spx.get(dates[k])
        if a <= 0 or b <= 0 or not sa or not sb or sa <= 0:
            continue
        rs.append(b / a - 1.0)
        ms.append(sb / sa - 1.0)
    n = len(rs)
    if n < min_n:
        return 0.0
    mr, mm = sum(rs) / n, sum(ms) / n
    dm = [m - mm for m in ms]
    vm = sum(d * d for d in dm) / n
    if vm <= 1e-14:
        return 0.0
    b = sum((r - mr) * d for r, d in zip(rs, dm)) / n / vm
    e = [(r - mr) - b * d for r, d in zip(rs, dm)]
    ve = sum(x * x for x in e) / n
    if ve <= 1e-14:
        return 0.0
    c = sum(x * d * d for x, d in zip(e, dm)) / n / (math.sqrt(ve) * vm)
    return max(-3.0, min(3.0, c))


def coskew_features(symbol: str, as_of: Optional[date] = None) -> dict:
    """{"coskew": ...} using closes (stock and SPY) up to as_of only."""
    dates, closes = daily_closes(symbol)
    sdates, scloses = daily_closes("SPY")
    i = _index_on_or_before(dates, (as_of or today()).isoformat())
    return {"coskew": coskew(dates, closes, sdates, scloses, i) if i >= 0 else 0.0}


def cvvol(closes: list[float], vols: list[float], i: int, window: int = 252, min_n: int = 120) -> float:
    """Variability of trading activity (Chordia, Subrahmanyam & Anshuman 2001, "Trading activity and expected stock
    returns"): the coefficient of variation (std / mean) of daily dollar volume over the last `window` sessions up to
    index i only. The paper finds a strong *negative* link: stocks whose trading activity swings the most earned
    less, even after controlling for its level. The paper uses monthly dollar volume and turnover over 36 months; we
    use a year of daily dollar volume from our feed (IEX by default, a slice of total volume, fine for ranking stocks
    against each other). Clipped to [0, 5]; 0.0 without `min_n` priced sessions or with no volume."""
    if i < 0 or i >= len(closes) or len(vols) != len(closes):
        return 0.0
    dv = [closes[k] * vols[k] for k in range(max(0, i - window + 1), i + 1) if closes[k] > 0 and vols[k] > 0]
    n = len(dv)
    if n < min_n:
        return 0.0
    m = sum(dv) / n
    if m <= 0:
        return 0.0
    sd = math.sqrt(sum((x - m) ** 2 for x in dv) / (n - 1))
    return max(0.0, min(5.0, sd / m))


def cvvol_features(symbol: str, as_of: Optional[date] = None) -> dict:
    """{"cvvol": ...} using closes and volumes up to as_of only."""
    dates, closes = daily_closes(symbol)
    vols = daily_volumes(symbol)
    i = _index_on_or_before(dates, (as_of or today()).isoformat())
    return {"cvvol": cvvol(closes, vols, i) if i >= 0 else 0.0}


def hi_age(closes: list[float], i: int, window: int = 252, min_n: int = 200) -> float:
    """Timing of the 52-week high (Bhootra & Hur 2013, "The timing of 52-week high price and momentum"): how long ago
    the stock set its highest close of the last `window` sessions (~1 year) up to index i only, as a share of the
    window: 0 = the high is today, 1 = it was a year ago. The paper finds stocks whose 52-week high is recent beat those
    whose high is distant by about 0.70% a month (read as recency bias: investors anchor less on an old high).
    Not the same as distance from the high (dist_high): two stocks 10% off their highs can have set them last week or
    last year. Ties take the latest day. 0.5 (neutral, also research.NEUTRAL) without `min_n` priced sessions."""
    if i < 0 or i >= len(closes):
        return 0.5
    lo = max(0, i - window + 1)
    win = [(k, closes[k]) for k in range(lo, i + 1) if closes[k] > 0]
    if len(win) < min_n:
        return 0.5
    best_k, best = win[0]
    for k, c in win:
        if c >= best:
            best_k, best = k, c
    return max(0.0, min(1.0, (i - best_k) / float(window - 1)))


def hi_age_features(symbol: str, as_of: Optional[date] = None) -> dict:
    """{"hi_age": ...} using closes up to as_of only."""
    dates, closes = daily_closes(symbol)
    i = _index_on_or_before(dates, (as_of or today()).isoformat())
    return {"hi_age": hi_age(closes, i) if i >= 0 else 0.5}


def ldvol(closes: list[float], vols: list[float], i: int, window: int = 252, min_n: int = 120) -> float:
    """Level of trading activity (Brennan, Chordia & Subrahmanyam 1998, "Alternative factor specifications, security
    characteristics, and the cross-section of expected stock returns"): log of the mean daily dollar volume
    (close x volume) over the last `window` sessions (~1 year) up to index i only. The paper finds a strong *negative*
    link between dollar trading volume and later returns (after risk factors, size and book-to-market), read as a
    liquidity premium. Our feed is IEX by default, a slice of total volume, fine for ranking stocks against each other
    but not an absolute size. 15.0 (neutral, also research.NEUTRAL) without `min_n` priced sessions with volume."""
    if i < 0 or i >= len(closes) or len(vols) != len(closes):
        return 15.0
    dv = [closes[k] * vols[k] for k in range(max(0, i - window + 1), i + 1) if closes[k] > 0 and vols[k] > 0]
    if len(dv) < min_n:
        return 15.0
    return math.log(max(1.0, sum(dv) / len(dv)))


def ldvol_features(symbol: str, as_of: Optional[date] = None) -> dict:
    """{"ldvol": ...} using closes and volumes up to as_of only."""
    dates, closes = daily_closes(symbol)
    vols = daily_volumes(symbol)
    i = _index_on_or_before(dates, (as_of or today()).isoformat())
    return {"ldvol": ldvol(closes, vols, i) if i >= 0 else 15.0}


def vov(closes: list[float], i: int, months: int = 12, block: int = 21, min_blocks: int = 9) -> float:
    """Volatility of volatility (Baltussen, van Bekkum & van der Grient 2018, "Unknown unknowns: uncertainty about risk
    and stock returns", JFQA): how unsteady a stock's own risk has been. The paper measures the standard deviation of
    daily at-the-money implied volatility over a month, scaled by its mean, and finds stocks with high vol-of-vol
    earn *less* (about 10% a year top vs bottom quintile), beyond volatility itself. We have no implied-vol history,
    so this is a realized proxy: the coefficient of variation (sample std / mean) of the annualized realized vol of
    `months` consecutive non-overlapping blocks of `block` sessions ending at index i (closes up to i only). Clipped
    to [0, 3]; 0.35 (neutral, also research.NEUTRAL) without `min_blocks` full blocks of priced sessions."""
    if i < 0 or i >= len(closes):
        return 0.35
    vs = []
    for m in range(months):
        hi = i - m * block
        lo = hi - block
        if lo < 0:
            break
        seg = closes[lo: hi + 1]
        if any(c <= 0 for c in seg):
            continue
        rets = [math.log(seg[k] / seg[k - 1]) for k in range(1, len(seg))]
        mu = sum(rets) / len(rets)
        vs.append(math.sqrt(sum((r - mu) ** 2 for r in rets) / (len(rets) - 1)) * math.sqrt(252))
    if len(vs) < min_blocks:
        return 0.35
    mv = sum(vs) / len(vs)
    if mv <= 0:
        return 0.35
    sd = math.sqrt(sum((v - mv) ** 2 for v in vs) / (len(vs) - 1))
    return max(0.0, min(3.0, sd / mv))


def vov_features(symbol: str, as_of: Optional[date] = None) -> dict:
    """{"vov": ...} using closes up to as_of only."""
    dates, closes = daily_closes(symbol)
    i = _index_on_or_before(dates, (as_of or today()).isoformat())
    return {"vov": vov(closes, i) if i >= 0 else 0.35}


def rmom(closes: list[float], i: int, skip: int = 21, years: int = 3, min_weeks: int = 50) -> float:
    """Risk-adjusted momentum, the MSCI Momentum Indexes score (MSCI Momentum Indexes Methodology, Sect. 2.2): price
    momentum over 6 and 12 months that skips the latest month (closes at i-skip vs i-skip-126 and i-skip-252), each
    divided by the annualized standard deviation of weekly (5-session) log returns over the past `years` years, then
    averaged 50/50. MSCI z-scores each horizon across its universe before averaging and subtracts the risk-free rate;
    within one belief the rate is the same for every candidate and research z-scores the blend, so this keeps the
    raw ratios (a simplification, noted in docs/research_ideas.md). Only the 6-month part without 12+1 months of
    history (as MSCI does when 12M is missing). Closes up to i only. Clipped to [-10, 10]; 0.0 (neutral) without
    6+1 months of history or `min_weeks` weekly returns."""
    if i < 0 or i >= len(closes) or i - skip - 126 < 0:
        return 0.0
    lo = max(0, i - 252 * years)
    wk = []
    k = i
    while k - 5 >= lo:
        a, b = closes[k - 5], closes[k]
        if a > 0 and b > 0:
            wk.append(math.log(b / a))
        k -= 5
    if len(wk) < min_weeks:
        return 0.0
    mu = sum(wk) / len(wk)
    sd = math.sqrt(sum((r - mu) ** 2 for r in wk) / (len(wk) - 1)) * math.sqrt(52)
    if sd <= 1e-9:
        return 0.0
    p1 = closes[i - skip]
    parts = []
    for look in (126, 252):
        j = i - skip - look
        if j >= 0 and closes[j] > 0 and p1 > 0:
            parts.append((p1 / closes[j] - 1.0) / sd)
    if not parts:
        return 0.0
    return max(-10.0, min(10.0, sum(parts) / len(parts)))


def rmom_features(symbol: str, as_of: Optional[date] = None) -> dict:
    """{"rmom": ...} using closes up to as_of only."""
    dates, closes = daily_closes(symbol)
    i = _index_on_or_before(dates, (as_of or today()).isoformat())
    return {"rmom": rmom(closes, i) if i >= 0 else 0.0}


def eslope(closes: list[float], i: int, n: int = 90) -> float:
    """Exponential-regression momentum (Clenow, "Stocks on the Move", 2015): fit ln(close) on time over the last `n`
    sessions ending at i (closes up to i only), annualize the slope as exp(252 * b) - 1 and multiply it by the fit's
    R^2, so a steady climb outranks a jumpy one with the same gain. Clipped to [-1, 5]; 0.0 (neutral) without `n`
    positive closes or a flat series."""
    if i < 0 or i >= len(closes) or i - n + 1 < 0:
        return 0.0
    ys = closes[i - n + 1:i + 1]
    if any(c is None or c <= 0 for c in ys):
        return 0.0
    ys = [math.log(c) for c in ys]
    mx = (n - 1) / 2.0
    my = sum(ys) / n
    sxx = sum((k - mx) ** 2 for k in range(n))
    sxy = sum((k - mx) * (y - my) for k, y in enumerate(ys))
    syy = sum((y - my) ** 2 for y in ys)
    if syy <= 1e-12:
        return 0.0
    b = sxy / sxx
    r2 = (sxy * sxy) / (sxx * syy)
    ann = math.exp(min(5.0, max(-5.0, 252.0 * b))) - 1.0
    return max(-1.0, min(5.0, ann * r2))


def eslope_features(symbol: str, as_of: Optional[date] = None) -> dict:
    """{"eslope": ...} using closes up to as_of only."""
    dates, closes = daily_closes(symbol)
    i = _index_on_or_before(dates, (as_of or today()).isoformat())
    return {"eslope": eslope(closes, i) if i >= 0 else 0.0}


def ear(dates: list[str], closes: list[float], vols: list[float], sdates: list[str], scloses: list[float], i: int,
        window: int = 63, min_ratio: float = 2.0) -> float:
    """Earnings announcement return (Chan, Jegadeesh & Lakonishok 1996; Brandt, Kishore, Santa-Clara & Venkatachalam
    2008; Lerman, Livnat & Mendenhall 2008): prices keep drifting for weeks in the direction of the market's 3-day
    reaction to a company's latest earnings report. We have no earnings calendar, so the report day is proxied by the
    session d in the last `window` sessions (~one quarter) with the highest abnormal volume, defined as in Lerman et
    al.: mean volume over d-1..d+1 over mean volume over d-63..d-8. The score is the stock's buy-and-hold return over
    d-1..d+1 (close of d-2 to close of d+1) minus SPY's over the same dates. d+1 must be on or before index i, so only
    closes and volumes up to i are read. 0.0 (neutral) when the biggest spike is under `min_ratio` x normal volume (no
    clear event, typical of ETFs), without ~6 months of history, or without SPY on those dates. Clipped to [-0.5, 0.5]."""
    if i < 2 or i >= len(closes) or len(vols) != len(closes) or not sdates:
        return 0.0
    best, best_d = 0.0, -1
    for d in range(max(65, i - window + 1), i):  # d + 1 <= i
        base = [v for v in vols[d - 63:d - 7] if v and v > 0]
        if len(base) < 30:
            continue
        ev = [v if v and v > 0 else 0.0 for v in vols[d - 1:d + 2]]
        r = (sum(ev) / 3.0) / (sum(base) / len(base))
        if r > best:
            best, best_d = r, d
    if best_d < 0 or best < min_ratio:
        return 0.0
    a, b = closes[best_d - 2], closes[best_d + 1]
    spx = {dd: c for dd, c in zip(sdates, scloses)}
    sa, sb = spx.get(dates[best_d - 2]), spx.get(dates[best_d + 1])
    if not a or a <= 0 or not b or b <= 0 or not sa or sa <= 0 or not sb:
        return 0.0
    return max(-0.5, min(0.5, (b / a - 1.0) - (sb / sa - 1.0)))


def ear_features(symbol: str, as_of: Optional[date] = None) -> dict:
    """{"ear": ...} using closes and volumes (stock and SPY) up to as_of only."""
    dates, closes = daily_closes(symbol)
    vols = daily_volumes(symbol)
    sdates, scloses = daily_closes("SPY")
    i = _index_on_or_before(dates, (as_of or today()).isoformat())
    return {"ear": ear(dates, closes, vols, sdates, scloses, i) if i >= 0 else 0.0}


def acc(closes: list[float], i: int, half: int = 126) -> float:
    """Return acceleration (Ardila-Alvarez, Forro & Sornette 2015/2021, "The acceleration effect and Gamma factor in
    asset pricing"): the change in momentum, i.e. the return over the last `half` sessions (~6 months) minus the return
    over the `half` sessions before that. Positive = the trend is speeding up (or a fall is easing), negative = it is
    slowing (or a fall is deepening). Simple returns, closes up to index i only. Clipped to [-2, 2]; 0.0 (neutral)
    without 2 * `half` sessions of positive closes."""
    if i < 0 or i >= len(closes) or i - 2 * half < 0:
        return 0.0
    a, b, c = closes[i - 2 * half], closes[i - half], closes[i]
    if not a or a <= 0 or not b or b <= 0 or not c or c <= 0:
        return 0.0
    return max(-2.0, min(2.0, (c / b - 1.0) - (b / a - 1.0)))


def acc_features(symbol: str, as_of: Optional[date] = None) -> dict:
    """{"acc": ...} using closes up to as_of only."""
    dates, closes = daily_closes(symbol)
    i = _index_on_or_before(dates, (as_of or today()).isoformat())
    return {"acc": acc(closes, i) if i >= 0 else 0.0}


def corr(dates: list[str], closes: list[float], sdates: list[str], scloses: list[float], i: int,
         window: int = 1260, lag: int = 3, min_n: int = 250) -> float:
    """Correlation with the market, the input of "betting against correlation" (Asness, Frazzini, Gormsen & Pedersen
    2020, "Betting against correlation: Testing theories of the low-risk effect", JFE 135(3)): the Pearson correlation
    of the stock's overlapping `lag`-day log returns with SPY's over the same dates, from the last `window` sessions
    (~5 years) up to index i only, as in Frazzini & Pedersen's (2014) beta construction (3-day returns soften
    asynchronous trading; correlation moves slowly, so a long window). Beta = correlation x (stock vol / market vol), so
    this is the part of beta that is not volatility. 0.5 (neutral, a typical stock) with fewer than `min_n` matched
    returns (~1 year). Clipped to [-1, 1]."""
    if i < lag or i >= len(closes) or not sdates:
        return 0.5
    spx = {d: c for d, c in zip(sdates, scloses)}
    xs: list[float] = []
    ys: list[float] = []
    for k in range(max(lag, i - window + 1), i + 1):
        a, b = closes[k - lag], closes[k]
        sa, sb = spx.get(dates[k - lag]), spx.get(dates[k])
        if not a or a <= 0 or not b or b <= 0 or not sa or sa <= 0 or not sb or sb <= 0:
            continue
        xs.append(math.log(b / a))
        ys.append(math.log(sb / sa))
    n = len(xs)
    if n < min_n:
        return 0.5
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    if sxx <= 1e-12 or syy <= 1e-12:
        return 0.5
    c = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / math.sqrt(sxx * syy)
    return max(-1.0, min(1.0, c))


def corr_features(symbol: str, as_of: Optional[date] = None) -> dict:
    """{"corr": ...} using closes (stock and SPY) up to as_of only."""
    dates, closes = daily_closes(symbol)
    sdates, scloses = daily_closes("SPY")
    i = _index_on_or_before(dates, (as_of or today()).isoformat())
    return {"corr": corr(dates, closes, sdates, scloses, i) if i >= 0 else 0.5}


def st(dates: list[str], closes: list[float], sdates: list[str], scloses: list[float], i: int,
       window: int = 21, delta: float = 0.7, theta: float = 0.1, min_n: int = 15) -> float:
    """Salience theory value (Cosemans & Frehen 2021, "Salience theory and stock prices: Empirical evidence", JFE
    140(2), 460-483; Bordalo, Gennaioli & Shleifer's salience theory of choice): investors overweight a stock's most
    eye-catching days, i.e. the days its return differed most from the market's. Over the last `window` daily simple
    returns up to index i only: salience of day s = |r_s - m_s| / (|r_s| + |m_s| + theta) with m_s = SPY's return that
    day (the paper uses the equal-weighted market; it reports value-weighted gives the same picture); days ranked by
    salience (1 = most salient, ties in date order) get weight delta**rank, rescaled to average 1; ST = the
    salience-weighted mean return minus the plain mean (= cov(weight, return)). High ST = the stock's standout days were
    up days (salient upside, which the paper finds is overbought and lags next month); low = salient downside. 0.0
    (neutral) with fewer than `min_n` matched returns. Clipped to [-0.5, 0.5]."""
    if i < 1 or i >= len(closes) or not sdates:
        return 0.0
    spx = {d: c for d, c in zip(sdates, scloses)}
    rs: list[float] = []
    ms: list[float] = []
    for k in range(max(1, i - window + 1), i + 1):
        a, b = closes[k - 1], closes[k]
        sa, sb = spx.get(dates[k - 1]), spx.get(dates[k])
        if not a or a <= 0 or not b or b <= 0 or not sa or sa <= 0 or not sb or sb <= 0:
            continue
        rs.append(b / a - 1.0)
        ms.append(sb / sa - 1.0)
    n = len(rs)
    if n < min_n:
        return 0.0
    sal = [abs(r - m) / (abs(r) + abs(m) + theta) for r, m in zip(rs, ms)]
    order = sorted(range(n), key=lambda s: -sal[s])  # stable: ties keep date order
    w = [0.0] * n
    for rank, s in enumerate(order, start=1):
        w[s] = delta ** rank
    mw = sum(w) / n
    mean_r = sum(rs) / n
    val = sum((w[s] / mw) * rs[s] for s in range(n)) / n - mean_r
    return max(-0.5, min(0.5, val))


def st_features(symbol: str, as_of: Optional[date] = None) -> dict:
    """{"st": ...} using closes (stock and SPY) up to as_of only."""
    dates, closes = daily_closes(symbol)
    sdates, scloses = daily_closes("SPY")
    i = _index_on_or_before(dates, (as_of or today()).isoformat())
    return {"st": st(dates, closes, sdates, scloses, i) if i >= 0 else 0.0}


def atv(vols: list[float], i: int, recent: int = 21, base: int = 231, min_base: int = 120, min_recent: int = 15) -> float:
    """Abnormal turnover, the conditioning input of "short-term momentum" (Medhat & Schmeling 2022, "Short-term
    Momentum", RFS 35(3), 1480-1526): last month's return continues for stocks that traded heavily last month and
    reverses for those that traded lightly. The paper sorts on share turnover (volume / shares outstanding); we have no
    share counts, so this is the stock's own turnover against its normal: log(mean daily volume over the last `recent`
    sessions up to index i / mean daily volume over the `base` sessions before them, ~11 months). Shares outstanding
    barely move within a year, so the ratio of volumes is the ratio of turnovers. Only volumes up to index i. Zero-volume
    days (missing feed data) are skipped. 0.0 (neutral: trading as usual) with fewer than `min_base` / `min_recent`
    usable days. Clipped to [-3, 3]."""
    if i < 0 or i >= len(vols):
        return 0.0
    r = [v for v in vols[max(0, i - recent + 1): i + 1] if v and v > 0]
    b = [v for v in vols[max(0, i - recent - base + 1): max(0, i - recent + 1)] if v and v > 0]
    if len(r) < min_recent or len(b) < min_base:
        return 0.0
    val = math.log((sum(r) / len(r)) / (sum(b) / len(b)))
    return max(-3.0, min(3.0, val))


def atv_features(symbol: str, as_of: Optional[date] = None) -> dict:
    """{"atv": ...} using volumes up to as_of only."""
    dates, _ = daily_closes(symbol)
    vols = daily_volumes(symbol)
    i = _index_on_or_before(dates, (as_of or today()).isoformat())
    return {"atv": atv(vols, i) if i >= 0 and vols else 0.0}


def ltail(closes: list[float], i: int, window: int = 250, q: float = 0.05, min_n: int = 200) -> float:
    """Left-tail risk (Atilgan, Bali, Demirtas & Gunaydin 2020, "Left-tail momentum: Underreaction to bad news, costly
    arbitrage and equity returns", JFE 135(3), 725-753): the 5% expected shortfall of the stock's daily simple returns
    over the last `window` sessions up to index i only, as a positive loss (the mean of the worst q share of days, sign
    flipped). The paper finds stocks with big recent left-tail losses keep underperforming for up to ~6 months: investors
    underestimate how persistent left-tail risk is. Days with a missing or non-positive close are skipped. 0.045 (neutral,
    a typical stock; also research.NEUTRAL) with fewer than `min_n` usable returns. Clipped to [0, 0.5]."""
    if i < 1 or i >= len(closes):
        return 0.045
    rs: list[float] = []
    for k in range(max(1, i - window + 1), i + 1):
        a, b = closes[k - 1], closes[k]
        if not a or a <= 0 or not b or b <= 0:
            continue
        rs.append(b / a - 1.0)
    if len(rs) < min_n:
        return 0.045
    rs.sort()
    m = max(1, int(round(q * len(rs))))
    val = -sum(rs[:m]) / m
    return max(0.0, min(0.5, val))


def ltail_features(symbol: str, as_of: Optional[date] = None) -> dict:
    """{"ltail": ...} using closes up to as_of only."""
    dates, closes = daily_closes(symbol)
    i = _index_on_or_before(dates, (as_of or today()).isoformat())
    return {"ltail": ltail(closes, i) if i >= 0 else 0.045}


def cgo(closes: list[float], vols: list[float], i: int, window: int = 750, lag: int = 5, turn: float = 0.008,
        min_n: int = 250) -> float:
    """Capital gains overhang (Grinblatt & Han 2005, "Prospect theory, mental accounting, and momentum", JFE 78(2),
    311-339): how far the price sits above the average price current holders paid, as a share of the price. The
    reference price is a turnover-weighted average of past prices: the weight of day k is the share that turned over
    that day times the share that has not turned over since, V_k * prod_{j>k}(1 - V_j), normalised to sum to one.
    Investors who sit on losses are slow to sell (the disposition effect), so stocks with a big unrealised gain are held
    back below value and drift up later; stocks under water drift down. The paper finds the overhang drives momentum
    profits (past returns lose their predictive power once it is controlled for). Like the paper, everything is lagged
    `lag` sessions (a week) to keep the latest bid-ask bounce out: CGO = 1 - RP / P, both as of index i - lag.
    We have no share counts, so daily turnover is a typical `turn` (0.8% a day) scaled by the day's volume over the
    stock's mean volume in the window (capped at 0.5): the shape of the weights follows the stock's own trading, the
    overall speed is a typical US stock's. Uses closes and volumes up to index i only; days with a missing close or
    zero volume are skipped. 0.0 (neutral) with fewer than `min_n` usable days. Clipped to [-1, 1]."""
    e = i - lag
    if e < 0 or i >= len(closes) or len(vols) != len(closes):
        return 0.0
    days = [(closes[k], vols[k]) for k in range(max(0, e - window + 1), e + 1)
            if closes[k] and closes[k] > 0 and vols[k] and vols[k] > 0]
    if len(days) < min_n:
        return 0.0
    mv = sum(v for _, v in days) / len(days)
    survive, wsum, psum = 1.0, 0.0, 0.0
    for px, v in reversed(days):
        t = min(0.5, turn * v / mv)
        w = t * survive
        wsum += w
        psum += w * px
        survive *= 1.0 - t
    if wsum <= 0 or closes[e] <= 0:
        return 0.0
    val = 1.0 - (psum / wsum) / closes[e]
    return max(-1.0, min(1.0, val))


def cgo_features(symbol: str, as_of: Optional[date] = None) -> dict:
    """{"cgo": ...} using closes and volumes up to as_of only."""
    dates, closes = daily_closes(symbol)
    vols = daily_volumes(symbol)
    i = _index_on_or_before(dates, (as_of or today()).isoformat())
    return {"cgo": cgo(closes, vols, i) if i >= 0 and vols else 0.0}


LIST_AGE_CAP = 2.5  # years; Ritter (1991) measures IPO underperformance over 3 years (see list_age on 2.5)


def list_age(dates: list[str], i: int, cap: float = LIST_AGE_CAP) -> float:
    """Years the stock has traded (new issues puzzle: Ritter 1991, "The Long-Run Performance of Initial Public
    Offerings", JF 46(1); Loughran & Ritter 1995, "The New Issues Puzzle", JF 50(1), 23-51): calendar years from the
    first daily bar we have to the bar at index i (the pick's own date), capped at `cap`. Recent listings (IPOs, SPACs,
    direct listings) have lagged similar-size stocks for 3-5 years after listing. Our history starts HISTORY_YEARS
    (5) before today, so a long-listed stock reads `cap` for any pick made 3+ years into the window; only listings
    newer than that read less. Uses dates up to index i only. `cap` (neutral; also research.NEUTRAL) when i is out of
    range. Why 2.5, not 3: our history starts ~5 years and a month before the day features are computed, so for the
    earliest test-period picks (Dec 2024, backfilled in Dec 2026) a long-listed stock has only ~3.07 years behind it,
    and a thin stock's first bar can come a few weeks after the window opens; at 3 those would read as slightly
    "younger" than their peers, and the within-belief z-score would blow that up. 2.5 leaves a margin.
    Caveat: a ticker change can restart a stock's history under its new symbol, so it reads as young."""
    if i < 0 or i >= len(dates):
        return cap
    try:
        d0, d1 = date.fromisoformat(dates[0][:10]), date.fromisoformat(dates[i][:10])
    except ValueError:
        return cap
    return max(0.0, min(cap, (d1 - d0).days / 365.25))


def list_age_features(symbol: str, as_of: Optional[date] = None) -> dict:
    """{"list_age": ...} using dates up to as_of only."""
    dates, _ = daily_closes(symbol)
    i = _index_on_or_before(dates, (as_of or today()).isoformat())
    return {"list_age": list_age(dates, i)}


def dvol(vols: list[float], i: int, recent: int = 126, gap: int = 504, base: int = 252, min_recent: int = 90,
         min_base: int = 120) -> float:
    """Change in trading activity, the conditioning input of "early-stage momentum" (Lee & Swaminathan 2000, "Price
    Momentum and Trading Volume", JF 55(5), 2017-2069, section D and Table XII): log(mean daily volume over the last
    `recent` sessions, ~6 months, up to index i / mean daily volume over the `base` sessions, ~1 year, that ended `gap`
    sessions, ~2 years, earlier). High = trading has picked up a lot (the stock has come into favour), which the paper
    finds lowers later returns among winners and losers alike. The paper takes turnover now minus turnover four years
    earlier (three gives similar results, and so does the percentage change); our price history is ~5 years, so the
    earliest test-period picks have only ~3 years behind them and the base is the third year back. No share counts, so
    volume stands in for turnover: big share issues or buybacks over the gap blur it. The feed's volume is a slice of the
    total (IEX); a drift in that slice common to all stocks cancels when a belief's ideas are compared. Only volumes up to
    index i; zero-volume days are skipped. 0.0 (neutral: no change) with fewer than `min_recent` / `min_base` usable days
    (e.g. listed under ~2.5 years). Clipped to [-3, 3]."""
    if i < 0 or i >= len(vols):
        return 0.0
    end = i - gap + 1  # the base window stops here (exclusive)
    if end <= 0:
        return 0.0
    r = [v for v in vols[max(0, i - recent + 1): i + 1] if v and v > 0]
    b = [v for v in vols[max(0, end - base): end] if v and v > 0]
    if len(r) < min_recent or len(b) < min_base:
        return 0.0
    val = math.log((sum(r) / len(r)) / (sum(b) / len(b)))
    return max(-3.0, min(3.0, val))


def dvol_features(symbol: str, as_of: Optional[date] = None) -> dict:
    """{"dvol": ...} using volumes up to as_of only."""
    dates, _ = daily_closes(symbol)
    vols = daily_volumes(symbol)
    i = _index_on_or_before(dates, (as_of or today()).isoformat())
    return {"dvol": dvol(vols, i) if i >= 0 and vols else 0.0}


VXB_PROXY = "VIXY"  # VIX short-term futures ETF: a traded stand-in for daily VIX changes (Alpaca has no index data)


def vxb(dates: list[str], closes: list[float], sdates: list[str], scloses: list[float], vdates: list[str],
        vcloses: list[float], i: int, window: int = 21, min_n: int = 17) -> float:
    """Aggregate volatility risk (Ang, Hodrick, Xing & Zhang 2006, "The Cross-Section of Volatility and Expected
    Returns", JF 61(1), 259-299): the stock's beta to innovations in market volatility, from a daily regression over the
    last month r = b0 + b_mkt * SPY + b_vix * dVIX. Stocks that rise when market volatility jumps are a hedge, and
    investors accept less for them: the paper's top fifth by b_vix earned 1.04% a month less than the bottom fifth
    (0.83% FF-3 alpha), weaker with a 3- or 12-month formation window. No VIX index in our feed, so the daily return of
    VIXY (short-term VIX futures) stands in for dVIX: same sign, different scale, which the within-belief z-score removes.
    The paper's 1-month window: `window` sessions up to index i, at least `min_n` days matched across all three series
    (the paper needs 17). Uses only closes up to index i. Returns b_vix clipped to [-3, 3]; 0.0 (neutral) without enough
    days or with no variation."""
    if i < 1 or i >= len(closes) or not sdates or not vdates:
        return 0.0
    spx = {d: c for d, c in zip(sdates, scloses)}
    vix = {d: c for d, c in zip(vdates, vcloses)}
    ys: list[float] = []
    ms: list[float] = []
    vs: list[float] = []
    for k in range(max(1, i - window + 1), i + 1):
        a, b = closes[k - 1], closes[k]
        sa, sb = spx.get(dates[k - 1]), spx.get(dates[k])
        va, vb = vix.get(dates[k - 1]), vix.get(dates[k])
        if a <= 0 or b <= 0 or not sa or not sb or sa <= 0 or not va or not vb or va <= 0:
            continue
        ys.append(b / a - 1.0)
        ms.append(sb / sa - 1.0)
        vs.append(vb / va - 1.0)
    n = len(ys)
    if n < min_n:
        return 0.0
    my, mm, mv = sum(ys) / n, sum(ms) / n, sum(vs) / n
    smm = sum((m - mm) ** 2 for m in ms)
    svv = sum((v - mv) ** 2 for v in vs)
    smv = sum((m - mm) * (v - mv) for m, v in zip(ms, vs))
    sym = sum((y - my) * (m - mm) for y, m in zip(ys, ms))
    syv = sum((y - my) * (v - mv) for y, v in zip(ys, vs))
    det = smm * svv - smv * smv
    if smm <= 1e-14 or svv <= 1e-14 or det <= 1e-12 * smm * svv:
        return 0.0
    b_vix = (smm * syv - smv * sym) / det
    return max(-3.0, min(3.0, b_vix))


def vxb_features(symbol: str, as_of: Optional[date] = None) -> dict:
    """{"vxb": ...} using closes (stock, SPY and VIXY) up to as_of only. A VIXY or SPY outage raises (enrich then
    retries the pick later instead of storing a placeholder)."""
    dates, closes = daily_closes(symbol)
    sdates, scloses = daily_closes("SPY")
    vdates, vcloses = daily_closes(VXB_PROXY)
    i = _index_on_or_before(dates, (as_of or today()).isoformat())
    return {"vxb": vxb(dates, closes, sdates, scloses, vdates, vcloses, i) if i >= 0 else 0.0}


def srev(dates: list[str], closes: list[float], sdates: list[str], scloses: list[float], i: int,
         window: int = 21, est: int = 252, min_est: int = 120, min_n: int = 15) -> float:
    """Short-term residual reversal (Blitz, Huij, Lansdorp & Verbeek 2013, "Short-term residual reversal", Journal of
    Financial Markets 16(3), 477-504): last month's return shock beyond what the market explains, scaled by the stock's
    usual residual noise. The paper fits a 36-month Fama-French regression, takes the formation month's residual over the
    residual's std, buys the losers and shorts the winners: 1.34% a month (t 11.2) vs 0.97% for plain reversal, about
    twice the risk-adjusted return, and still ~1.00% (t 3.55) after 1990 among large caps, where plain reversal was gone.
    Our version, daily and market model only (no size/value factors in our data): alpha, beta and residual std from the
    `est` sessions that END before the formation month (at least `min_est` matched days), then the summed residual
    r - alpha - beta * SPY over the last `window` sessions up to index i (at least `min_n` matched days), divided by
    std * sqrt(days). High = last month beat what its market exposure explains, by more than its usual noise.
    Uses only closes up to index i. Clipped to [-10, 10]; 0.0 (neutral) without enough history."""
    if i < 2 or i >= len(closes) or not sdates:
        return 0.0
    spx = {d: c for d, c in zip(sdates, scloses)}

    def _pairs(lo: int, hi: int) -> tuple[list[float], list[float]]:
        rs: list[float] = []
        ms: list[float] = []
        for k in range(max(1, lo), hi + 1):
            a, b = closes[k - 1], closes[k]
            sa, sb = spx.get(dates[k - 1]), spx.get(dates[k])
            if a <= 0 or b <= 0 or not sa or not sb or sa <= 0:
                continue
            rs.append(b / a - 1.0)
            ms.append(sb / sa - 1.0)
        return rs, ms

    f0 = i - window + 1                       # first day of the formation month
    ers, ems = _pairs(f0 - est, f0 - 1)       # estimation: strictly before the formation month
    n = len(ers)
    if n < min_est:
        return 0.0
    mr, mm = sum(ers) / n, sum(ems) / n
    var_m = sum((y - mm) ** 2 for y in ems) / n
    if var_m <= 1e-12:
        return 0.0
    beta = sum((x - mr) * (y - mm) for x, y in zip(ers, ems)) / n / var_m
    alpha = mr - beta * mm
    resid = [x - alpha - beta * y for x, y in zip(ers, ems)]
    sd = math.sqrt(sum(e * e for e in resid) / max(1, n - 2))
    if sd <= 1e-12:
        return 0.0
    frs, fms = _pairs(f0, i)
    m = len(frs)
    if m < min_n:
        return 0.0
    shock = sum(x - alpha - beta * y for x, y in zip(frs, fms))
    return max(-10.0, min(10.0, shock / (sd * math.sqrt(m))))


def srev_features(symbol: str, as_of: Optional[date] = None) -> dict:
    """{"srev": ...} using closes (stock and SPY) up to as_of only."""
    dates, closes = daily_closes(symbol)
    sdates, scloses = daily_closes("SPY")
    i = _index_on_or_before(dates, (as_of or today()).isoformat())
    return {"srev": srev(dates, closes, sdates, scloses, i) if i >= 0 else 0.0}


def dyld(rdates: list[str], ratio, as_of: str, days: int = 365, cap: float = 0.20) -> float:
    """Trailing 12-month dividend yield (Litzenberger & Ramaswamy 1979; dividend payers vs non-payers: Conover, Jensen &
    Simpson 2016; Boudoukh, Michaely, Richardson & Roberts 2007 find dividend yield alone a weak cross-sectional
    predictor), read from dividend_ratio's (dates, ratio) with ratio = dividend-adjusted / split-only close.
    ratio(d) is the product of (1 - dividend / prior close) over every ex-date AFTER d, so
    ratio(a year ago) / ratio(as_of) is that product over the ex-dates in the past year alone: dividends after as_of
    scale both ends alike and cancel (no look-ahead). Yield = 1 - that quotient, clipped to [0, cap]. 0.0 for a
    non-payer and (neutral) without a year of history before as_of."""
    if not rdates:
        return 0.0
    j = _index_on_or_before(rdates, str(as_of)[:10])
    try:
        start = (date.fromisoformat(str(as_of)[:10]) - timedelta(days=days)).isoformat()
    except ValueError:
        return 0.0
    j0 = _index_on_or_before(rdates, start)
    if j < 0 or j0 < 0 or j0 >= j:
        return 0.0
    a, b = float(ratio[j0]), float(ratio[j])
    if not (a > 0 and b > 0):
        return 0.0
    return max(0.0, min(cap, 1.0 - a / b))


def dyld_features(symbol: str, as_of: Optional[date] = None) -> dict:
    """{"dyld": ...} as of as_of only. Raises MarketDataError when the dividend ratio can't be read (no key, an outage,
    histories that disagree this morning): research.enrich then skips the pick for the hour, never stores a 0."""
    rd, rv = dividend_ratio(symbol)
    return {"dyld": dyld(rd, rv, (as_of or today()).isoformat())}


def resid_mom(dates: list[str], closes: list[float], sdates: list[str], scloses: list[float], i: int) -> float:
    """Residual momentum (Blitz, Huij & Martens 2011), market-model version over the 12-1 window: take the stock's
    daily returns from ~12 months ago to ~1 month ago, remove the part explained by SPY (beta fitted on that same
    window, alpha kept), and score the summed residual return per unit of residual risk:
    sum(e) / (std(e) * sqrt(n)). High = the stock outran what its market exposure explains, steadily.
    Uses only closes up to index i (as of the pick's date). 0.0 without ~a year of matched history."""
    if i < 250 or not sdates:
        return 0.0
    spx = {d: c for d, c in zip(sdates, scloses)}
    rs: list[float] = []
    ms: list[float] = []
    for k in range(i - 249, i - 19):
        a, b = closes[k - 1], closes[k]
        sa, sb = spx.get(dates[k - 1]), spx.get(dates[k])
        if a <= 0 or not sa or not sb or sa <= 0:
            continue
        rs.append(b / a - 1.0)
        ms.append(sb / sa - 1.0)
    n = len(rs)
    if n < 150:
        return 0.0
    mr, mm = sum(rs) / n, sum(ms) / n
    var_m = sum((x - mm) ** 2 for x in ms) / n
    beta = sum((x - mr) * (y - mm) for x, y in zip(rs, ms)) / n / var_m if var_m > 1e-12 else 0.0
    e = [x - beta * y for x, y in zip(rs, ms)]
    me = sum(e) / n
    sd = math.sqrt(sum((x - me) ** 2 for x in e) / (n - 1))
    if sd <= 1e-12:
        return 0.0
    return max(-10.0, min(10.0, sum(e) / (sd * math.sqrt(n))))


def beta_value(dates: list[str], closes: list[float], sdates: list[str], scloses: list[float], i: int,
               window: int = 252) -> float:
    """The stock's market beta: how much it typically moves when the S&P 500 (SPY) moves 1%, from daily returns
    over the last `window` sessions up to index i only. 1.0 when there isn't ~6 months of matched history.
    Used to score picks against a risk-matched benchmark, so taking more risk in a rising market isn't mistaken
    for skill."""
    if i < 2 or not sdates:
        return 1.0
    spx = {d: c for d, c in zip(sdates, scloses)}
    rs: list[float] = []
    ms: list[float] = []
    for k in range(max(1, i - window + 1), i + 1):
        a, b = closes[k - 1], closes[k]
        sa, sb = spx.get(dates[k - 1]), spx.get(dates[k])
        if a <= 0 or not sa or not sb or sa <= 0:
            continue
        rs.append(b / a - 1.0)
        ms.append(sb / sa - 1.0)
    n = len(rs)
    if n < 120:
        return 1.0
    mr, mm = sum(rs) / n, sum(ms) / n
    var_m = sum((y - mm) ** 2 for y in ms) / n
    if var_m <= 1e-12:
        return 1.0
    b = sum((x - mr) * (y - mm) for x, y in zip(rs, ms)) / n / var_m
    return max(-1.0, min(4.0, b))


def resid_features(symbol: str, as_of: Optional[date] = None) -> dict:
    """{"resid_mom": ...} using closes (stock and SPY) up to as_of only."""
    dates, closes = daily_closes(symbol)
    sdates, scloses = daily_closes("SPY")
    i = _index_on_or_before(dates, (as_of or today()).isoformat())
    return {"resid_mom": resid_mom(dates, closes, sdates, scloses, i) if i >= 0 else 0.0,
            "beta": beta_value(dates, closes, sdates, scloses, i) if i >= 0 else 1.0}


def realized_vol(closes: list[float], i: int, window: int = 20) -> float:
    lo = max(1, i - window + 1)
    rets = [math.log(closes[k] / closes[k - 1]) for k in range(lo, i + 1) if closes[k - 1] > 0]
    if len(rets) < 5:
        return 0.35
    m = sum(rets) / len(rets)
    var = sum((r - m) ** 2 for r in rets) / (len(rets) - 1)
    return max(0.05, min(2.5, math.sqrt(var) * math.sqrt(252)))


def features(symbol: str, as_of: Optional[date] = None) -> dict:
    """Market features using only data up to as_of."""
    d = (as_of or today()).isoformat()
    dates, closes = daily_closes(symbol)
    i = _index_on_or_before(dates, d)
    if i < 20:
        raise MarketDataError(f"not enough history for {symbol} as of {d}")
    sdates, scloses = daily_closes("SPY")
    j = _index_on_or_before(sdates, d)
    hi252 = max(closes[max(0, i - 251): i + 1])
    vol60 = realized_vol(closes, i, 60)
    try:  # aggregate volatility risk needs VIXY; on an outage leave it out (research.enrich fills it in later)
        vdates, vcloses = daily_closes(VXB_PROXY)
        extra = {"vxb": vxb(dates, closes, sdates, scloses, vdates, vcloses, i)}
    except Exception:
        extra = {}
    try:  # dividend yield needs the split-only history too; on an outage leave it out (research.enrich fills it later)
        extra.update(dyld_features(symbol, as_of))
    except Exception:
        pass
    return {
        "mom20": _ret(closes, i, 20),
        "mom60": _ret(closes, i, 60),
        "mom250": _ret(closes, i, 250),
        "mom_12_1": mom_12_1(closes, i),
        "fip_id": fip_id(closes, i),
        "resid_mom": resid_mom(dates, closes, sdates, scloses, i),
        "beta": beta_value(dates, closes, sdates, scloses, i),
        "max5": max5(closes, i),
        "mom_12_7": mom_12_7(closes, i),
        "mad": mad(closes, i),
        "amihud": amihud(closes, daily_volumes(symbol), i),
        "co": co(closes, daily_volumes(symbol), i),
        "seas": seas(dates, closes, i),
        "dbeta": dbeta(dates, closes, sdates, scloses, i),
        "ivol": ivol(dates, closes, sdates, scloses, i),
        "ltr": ltr(closes, i),
        "delay": delay(dates, closes, sdates, scloses, i),
        "rskew": rskew(closes, i),
        "coskew": coskew(dates, closes, sdates, scloses, i),
        "cvvol": cvvol(closes, daily_volumes(symbol), i),
        "hi_age": hi_age(closes, i),
        "ldvol": ldvol(closes, daily_volumes(symbol), i),
        "vov": vov(closes, i),
        "rmom": rmom(closes, i),
        "eslope": eslope(closes, i),
        "ear": ear(dates, closes, daily_volumes(symbol), sdates, scloses, i),
        "acc": acc(closes, i),
        "corr": corr(dates, closes, sdates, scloses, i),
        "st": st(dates, closes, sdates, scloses, i),
        "atv": atv(daily_volumes(symbol), i),
        "ltail": ltail(closes, i),
        "cgo": cgo(closes, daily_volumes(symbol), i),
        "list_age": list_age(dates, i),
        "dvol": dvol(daily_volumes(symbol), i),
        "srev": srev(dates, closes, sdates, scloses, i),
        **extra,
        "vol20": realized_vol(closes, i, 20),
        "vol60": vol60,
        "rs60": _ret(closes, i, 60) - (_ret(scloses, j, 60) if j >= 60 else 0.0),
        "dist_high": closes[i] / hi252 - 1.0 if hi252 > 0 else 0.0,
        "log_price": math.log(max(closes[i], 0.01)),
        "history_days": min(i, 1000),
        **vp_features(symbol, as_of),
        **regime_features(as_of),
        **trend_features(symbol, as_of),
    }


def clear_cache() -> None:
    with _lock:
        _bars_cache.clear()
        _ratio_cache.clear()
        _ratio_bad.clear()
        _asset_cache.clear()
        _clock_cache.update(at=0.0, v=None)


_news_cache: dict = {"at": 0.0, "items": []}


news_error = {"v": ""}


def headlines(limit: int = 6) -> list[dict]:
    """Latest market headlines from Alpaca's news feed, cached 20 minutes. [] when unavailable."""
    import time
    with _lock:
        if time.time() - _news_cache["at"] < 1200 and _news_cache["items"]:
            return _news_cache["items"][:limit]
    try:
        r = _session.get(f"{_data_base()}/v1beta1/news", headers=_headers(),
                         params={"limit": 50, "sort": "desc", "include_content": "false"}, timeout=8)
        if r.status_code != 200:
            news_error["v"] = f"news HTTP {r.status_code}: {r.text[:120]}"
            return []
        raw = r.json().get("news", [])
        news_error["v"] = "" if raw else "news source returned 0 articles"
    except Exception as e:
        news_error["v"] = f"news: {type(e).__name__}: {str(e)[:120]}"
        return []
    items, seen = [], set()
    for n in raw:
        h = (n.get("headline") or "").strip()
        key = h.lower()[:60]
        if not h or key in seen or len(h) > 160:
            continue
        seen.add(key)
        items.append({"headline": h, "source": n.get("source") or "", "url": n.get("url") or "",
                      "symbols": (n.get("symbols") or [])[:4], "created_at": n.get("created_at") or "",
                      "summary": re.sub(r"<[^>]+>", "", n.get("summary") or "").strip()[:500]})
    with _lock:
        _news_cache.update(at=time.time(), items=items)
    return items[:limit]


_REGIME = (("SPY", "US stocks"), ("TLT", "long-term Treasury bonds (falling means rising rates)"),
           ("UUP", "the US dollar"), ("USO", "oil"), ("GLD", "gold"), ("XLE", "energy stocks"), ("XLK", "tech stocks"))
_regime_cache: dict = {}


_iv_cache: dict = {}
_OCC = re.compile(r"^([A-Z.]+)(\d{6})([CP])(\d{8})$")


OPTION_SNAPSHOT_PAGES = 8


OPTION_RETRY_WAIT = 0.5      # seconds before the one retry of a busy page (429 / 5xx / timeout); Retry-After up to 2s
_option_feed = threading.local()


def option_feed_failed() -> bool:
    """True when this thread's last options-snapshot fetch got nothing back at all (the feed was busy or down even after
    one retry), so a caller can say "didn't load" instead of "nothing is listed" (2026-12-02: live Close Call answered
    "No listed BA options expire on that date" for BA Dec 4 lines it had just priced, when a few quotes came at once)."""
    return bool(getattr(_option_feed, "failed", False))


def clear_option_feed_failed() -> None:
    _option_feed.failed = False


def _snapshot_page(underlying: str, params: dict):
    """One snapshots page as JSON, or None. A busy answer (429 / 5xx / timeout) is retried once after a short wait;
    a refusal (4xx) isn't."""
    import time as _t
    for attempt in (0, 1):
        wait = OPTION_RETRY_WAIT
        try:
            r = _session.get(f"{_data_base()}/v1beta1/options/snapshots/{underlying}", headers=_headers(), params=params, timeout=10)
            if r.status_code == 200:
                return r.json() or {}
            if r.status_code != 429 and r.status_code < 500:
                return None
            try:
                wait = min(2.0, max(wait, float((getattr(r, "headers", None) or {}).get("Retry-After") or 0)))
            except (TypeError, ValueError):
                pass
        except Exception:
            pass
        if attempt == 0 and wait > 0:
            _t.sleep(wait)
    return None


def _option_snapshots(underlying: str, params: dict, max_pages: int = OPTION_SNAPSHOT_PAGES) -> Optional[dict]:
    """Alpaca options snapshots for one underlying, following next_page_token (2026-11-18). One page holds 1,000
    contracts, listed by symbol (earliest expiration first), so a busy chain like SPY's (daily expirations, $1 strikes)
    used to stop a few expirations short: a Price check for SPY Dec 18 showed a Dec 4 contract. {} on a later page's
    failure keeps the pages already read; None when the first page fails (option_feed_failed() then says so)."""
    out: dict = {}
    params = dict(params)
    _option_feed.failed = False
    for i in range(max_pages):
        data = _snapshot_page(underlying, params)
        if data is None:
            if not i:
                _option_feed.failed = True
                return None
            return out
        out.update(data.get("snapshots") or {})
        page = data.get("next_page_token")
        if not page:
            break
        params["page_token"] = page
    return out


def option_iv(underlying: str, kind: str, strike: float, expiration: date) -> Optional[float]:
    """The market's implied volatility for the listed contract closest to (kind, strike, expiration); see
    option_iv_row. None when unavailable (callers fall back to historical volatility)."""
    row = option_iv_row(underlying, kind, strike, expiration)
    return row[2] if row else None


def option_iv_row(underlying: str, kind: str, strike: float, expiration: date) -> Optional[tuple]:
    """(expiration, strike, iv) of the listed contract closest to the one asked for. The market's implied volatility for the listed contract closest to (kind, strike, expiration), from Alpaca's
    options snapshots (indicative feed). Real option prices bake in the volatility smile and skew that a single flat
    volatility misses. None when unavailable (callers fall back to historical volatility)."""
    import time as _t
    underlying = underlying.upper(); kind = kind.lower()
    # strikes within 30% of the one asked for: a busy chain's every strike over six weeks runs to many pages. The
    # cache keeps the band it fetched and is reused for any strike well inside it.
    key = (underlying, kind, expiration.isoformat())
    hit = _iv_cache.get(key)
    inside = hit and len(hit) > 2 and hit[2] * 1.1 <= strike <= hit[3] / 1.1
    if not hit or not inside or _t.time() - hit[0] > 1800:
        lo, hi = strike * 0.7, strike * 1.3
        params = {"feed": os.getenv("ALPACA_OPTIONS_FEED", "indicative"), "type": kind, "limit": 1000,
                  "expiration_date_gte": (expiration - timedelta(days=21)).isoformat(),
                  "expiration_date_lte": (expiration + timedelta(days=21)).isoformat(),
                  "strike_price_gte": f"{lo:.2f}", "strike_price_lte": f"{hi:.2f}"}
        rows = []
        try:
            for sym, snap in (_option_snapshots(underlying, params) or {}).items():
                m = _OCC.match(sym)
                iv = (snap or {}).get("impliedVolatility")
                if not m or not iv or not (0.03 < float(iv) < 4.0):
                    continue
                exp = date(2000 + int(m.group(2)[:2]), int(m.group(2)[2:4]), int(m.group(2)[4:6]))
                rows.append((exp, int(m.group(4)) / 1000.0, float(iv)))
        except Exception:
            rows = []
        hit = (_t.time(), rows, lo, hi)
        _iv_cache[key] = hit
    rows = hit[1]
    if not rows:
        return None
    return min(rows, key=lambda x: (abs((x[0] - expiration).days) / 30.0) + abs(x[1] - strike) / max(strike, 1.0) * 10)


_div_cache: dict[str, tuple[float, Optional[list]]] = {}
DIV_TTL = 12 * 3600


def cash_dividends(symbol: str) -> Optional[list[dict]]:
    """Regular cash dividends with an ex-date from ~13 months ago up to 6 months ahead (declared ones), oldest first:
    [{"ex_date": date, "rate": $ per share, "special": bool, "pay_date": date | None}], from Alpaca's corporate-actions
    data. [] = none paid; None = couldn't tell (no data, an error): callers then say nothing specific. Cached 12 hours
    per symbol. Read by the idea cards' notes and by the practice account (paper_trading credits dividends on shares
    held into the ex-date); no price, grade or rank reads it."""
    import time as _t
    symbol = symbol.upper()
    hit = _div_cache.get(symbol)
    if hit and _t.time() - hit[0] < DIV_TTL:
        return hit[1]
    t0 = today()
    out: Optional[list] = []
    try:
        params = {"symbols": symbol, "types": "cash_dividend", "start": (t0 - timedelta(days=400)).isoformat(),
                  "end": (t0 + timedelta(days=183)).isoformat(), "limit": 1000}
        for _ in range(5):
            r = _session.get(f"{_data_base()}/v1/corporate-actions", headers=_headers(), params=params, timeout=8)
            if r.status_code != 200:
                raise MarketDataError(f"corporate actions {symbol}: HTTP {r.status_code}")
            body = r.json() or {}
            for d in ((body.get("corporate_actions") or {}).get("cash_dividends") or []):
                if str(d.get("symbol", symbol)).upper() != symbol or not d.get("ex_date") or not d.get("rate"):
                    continue
                pay = str(d.get("payable_date") or "")[:10]
                out.append({"ex_date": date.fromisoformat(str(d["ex_date"])[:10]), "rate": float(d["rate"]),
                            "special": bool(d.get("special")),
                            "pay_date": date.fromisoformat(pay) if len(pay) == 10 else None})
            if not body.get("next_page_token"):
                break
            params["page_token"] = body["next_page_token"]
        uniq: dict = {}
        for x in out:  # the same dividend can come twice (pages overlap); keep the copy that has a pay date
            k = (x["ex_date"], x["rate"], x["special"])
            if k not in uniq or (x["pay_date"] and not uniq[k]["pay_date"]):
                uniq[k] = x
        out = sorted(uniq.values(), key=lambda x: x["ex_date"])
    except Exception as e:
        print(f"[market] dividends {symbol}: {e}")
        out = None
    with _lock:
        if len(_div_cache) > 500:
            _div_cache.clear()
        # an error is retried after 10 minutes, not 12 hours
        _div_cache[symbol] = (_t.time() if out is not None else _t.time() - DIV_TTL + 600, out)
    return out


_split_cache: dict[str, tuple[float, Optional[list]]] = {}


def stock_splits(symbol: str) -> Optional[list[dict]]:
    """Forward and reverse stock splits with an ex-date from ~13 months ago up to 6 months ahead, oldest first:
    [{"ex_date": date, "ratio": new shares per old share (2.0 = 2-for-1, 0.1 = 1-for-10)}], from Alpaca's
    corporate-actions data. [] = none; None = couldn't tell. Cached 12 hours per symbol (an error: 10 minutes). Read by
    the practice account only (paper_trading applies a split to shares held into its ex-date); no price, grade or rank
    reads it."""
    import time as _t
    symbol = symbol.upper()
    hit = _split_cache.get(symbol)
    if hit and _t.time() - hit[0] < DIV_TTL:
        return hit[1]
    t0 = today()
    out: Optional[list] = []
    try:
        params = {"symbols": symbol, "types": "forward_split,reverse_split",
                  "start": (t0 - timedelta(days=400)).isoformat(), "end": (t0 + timedelta(days=183)).isoformat(),
                  "limit": 1000}
        seen = set()
        for _ in range(5):
            r = _session.get(f"{_data_base()}/v1/corporate-actions", headers=_headers(), params=params, timeout=8)
            if r.status_code != 200:
                raise MarketDataError(f"corporate actions {symbol}: HTTP {r.status_code}")
            body = r.json() or {}
            ca = body.get("corporate_actions") or {}
            for d in (ca.get("forward_splits") or []) + (ca.get("reverse_splits") or []):
                if str(d.get("symbol", symbol)).upper() != symbol or not d.get("ex_date"):
                    continue
                new, old = float(d.get("new_rate") or 0), float(d.get("old_rate") or 0)
                if new <= 0 or old <= 0 or new == old:
                    continue
                ex = date.fromisoformat(str(d["ex_date"])[:10])
                if ex in seen:  # the same split can come twice (pages overlap)
                    continue
                seen.add(ex)
                out.append({"ex_date": ex, "ratio": new / old})
            if not body.get("next_page_token"):
                break
            params["page_token"] = body["next_page_token"]
        out.sort(key=lambda x: x["ex_date"])
    except Exception as e:
        print(f"[market] splits {symbol}: {e}")
        out = None
    with _lock:
        if len(_split_cache) > 500:
            _split_cache.clear()
        _split_cache[symbol] = (_t.time() if out is not None else _t.time() - DIV_TTL + 600, out)
    return out


def option_quote(symbol: str) -> Optional[dict]:
    """Latest bid/ask for one listed option contract (OCC symbol), from Alpaca's options data. None when unavailable.
    The free 'indicative' feed can lag the real market a little; real orders are LIMIT orders for that reason."""
    try:
        r = _session.get(f"{_data_base()}/v1beta1/options/quotes/latest", headers=_headers(), timeout=10,
                         params={"symbols": symbol.upper(), "feed": os.getenv("ALPACA_OPTIONS_FEED", "indicative")})
        if r.status_code != 200:
            return None
        q = ((r.json() or {}).get("quotes") or {}).get(symbol.upper()) or {}
        bid, ask = float(q.get("bp") or 0), float(q.get("ap") or 0)
        if bid <= 0 and ask <= 0:
            return None
        return {"bid": bid, "ask": ask, "mid": round((bid + ask) / 2, 4) if bid > 0 and ask > 0 else (ask or bid), "t": q.get("t")}
    except Exception:
        return None


def option_chain_near(underlying: str, strike: float, expiration: date, days: int = 21, band: float = 0.15) -> list[dict]:
    """Listed calls AND puts near (strike, expiration), with live quotes and implied volatility, from Alpaca's options
    snapshots. [] when unavailable. Each row: symbol, type, strike, expiration, bid, ask, iv."""
    params = {"feed": os.getenv("ALPACA_OPTIONS_FEED", "indicative"), "limit": 1000,
              "expiration_date_gte": max(date.today(), expiration - timedelta(days=days)).isoformat(),
              "expiration_date_lte": (expiration + timedelta(days=days)).isoformat(),
              "strike_price_gte": f"{strike * (1 - band):.2f}", "strike_price_lte": f"{strike * (1 + band):.2f}"}
    snaps = _option_snapshots(underlying.upper(), params)
    if not snaps:
        return []
    out = []
    for sym, snap in snaps.items():
        o = parse_occ(sym)
        if not o:
            continue
        q = (snap or {}).get("latestQuote") or {}
        iv = (snap or {}).get("impliedVolatility")
        out.append({"symbol": sym, "type": o["type"], "strike": o["strike"], "expiration": o["expiration"],
                    "bid": float(q.get("bp") or 0), "ask": float(q.get("ap") or 0),
                    "iv": float(iv) if iv and 0.01 < float(iv) < 5 else None})
    return out


def parse_occ(symbol: str) -> Optional[dict]:
    """'NVDA261219C00150000' -> {'underlying': 'NVDA', 'expiration': date(2026,12,19), 'type': 'call', 'strike': 150.0}"""
    m = _OCC.match((symbol or "").upper())
    if not m:
        return None
    y = m.group(2)
    return {"underlying": m.group(1), "expiration": date(2000 + int(y[:2]), int(y[2:4]), int(y[4:6])),
            "type": "call" if m.group(3) == "C" else "put", "strike": int(m.group(4)) / 1000.0}


_state_cache: dict[str, dict] = {}
# A failed S&P 500 fetch used to be cached for the whole day, so one network blip hid the Brain page's market mood
# until midnight (and enrich could store all-zero regime features). Failures are now never cached per day; instead
# we wait FAIL_RETRY_S seconds before trying again, so a loop over thousands of picks doesn't refetch on every call.
FAIL_RETRY_S = 300.0
_regime_fail_at: dict[str, float] = {}


def _recently_failed(key: str) -> bool:
    import time as _t
    t = _regime_fail_at.get(key)
    return t is not None and _t.monotonic() - t < FAIL_RETRY_S


def _mark_failed(key: str) -> None:
    import time as _t
    _regime_fail_at[key] = _t.monotonic()


# Regime rules (S&P 500 only). Shown on the Brain page with the live numbers, so the label always says why.
REG_CRISIS_VOL, REG_CRISIS_DD = 0.28, -0.12   # turbulent: 20-day swings above 28% a year, or 12%+ below the 1-year high
REG_TREND_R60, REG_TREND_VOL = 0.04, 0.22     # steady climb: up more than 4% over 3 months with swings under 22% a year


REGIME_RULE = (f"Steady climb: the S&P 500 up more than {REG_TREND_R60:.0%} over 3 months with 20-day volatility under "
               f"{REG_TREND_VOL:.0%} a year. Turbulent: volatility above {REG_CRISIS_VOL:.0%} or more than "
               f"{-REG_CRISIS_DD:.0%} below its 1-year high. Anything else is in between, which can still be choppy.")


def regime_state(as_of: Optional[date] = None) -> dict:
    """Which of three market regimes we're in, from the S&P 500 only (prices up to as_of):
    crisis   - turbulent: 20-day volatility above 28% a year, or more than 12% below the 1-year high
    trending - steady climb: up more than 4% over 3 months with volatility under 22%
    calm     - everything else: in between (not a steady climb, not turbulent; NOT necessarily quiet)
    Different stock-picking styles tend to work in different regimes; the brain tests that."""
    d = (as_of or today()).isoformat()
    if d in _state_cache:
        return _state_cache[d]
    unknown = {"regime": "unknown", "spy_vol20": 0.0, "spy_dd": 0.0, "spy_r60": 0.0}
    if _recently_failed("SPY"):
        return {**unknown, "error": "fetch"}
    try:
        dates, closes = daily_closes("SPY")
    except Exception:
        _mark_failed("SPY")
        return {**unknown, "error": "fetch"}          # not cached: tried again after FAIL_RETRY_S
    try:
        i = _index_on_or_before(dates, d)
        if i < 63:
            raise MarketDataError("short history")
        vol = realized_vol(closes, i, 20)
        hi = max(closes[max(0, i - 251): i + 1])
        dd = closes[i] / hi - 1 if hi > 0 else 0.0
        r60 = _ret(closes, i, 60)
        name = ("crisis" if (vol > REG_CRISIS_VOL or dd < REG_CRISIS_DD)
                else "trending" if (r60 > REG_TREND_R60 and vol < REG_TREND_VOL) else "calm")
        out = {"regime": name, "spy_vol20": round(vol, 4), "spy_dd": round(dd, 4), "spy_r60": round(r60, 4),
               "date": dates[i], "rule": REGIME_RULE}
    except Exception:
        out = unknown                                  # too little S&P history before that date: same answer every time
    if len(_state_cache) > 2000:
        _state_cache.clear()
    _state_cache[d] = out
    return out


def regime_features(as_of: Optional[date] = None, strict: bool = False) -> dict:
    """strict=True (research.enrich backfill) raises MarketDataError when the S&P 500 couldn't be fetched, so the pick is
    skipped and retried later instead of storing all-zero regime features for good."""
    st = regime_state(as_of)
    if strict and st.get("error") == "fetch":
        raise MarketDataError("S&P 500 history unavailable for the regime features")
    r = st["regime"]
    return {"reg_trend": 1.0 if r == "trending" else 0.0, "reg_crisis": 1.0 if r == "crisis" else 0.0,
            "reg_calm": 1.0 if r == "calm" else 0.0}


def regime(as_of: Optional[date] = None) -> str:
    """One line on what the market is signalling: 1- and 3-month moves of stocks, bonds, the dollar, oil, gold,
    using only prices up to as_of. Cached per day; "" if the data isn't available."""
    d = (as_of or today()).isoformat()
    if d in _regime_cache:
        return _regime_cache[d]
    bits = []
    failed = False
    for sym, label in _REGIME:
        if _recently_failed(sym):
            failed = True
            continue
        try:
            dates, closes = daily_closes(sym)
        except Exception:
            _mark_failed(sym)
            failed = True
            continue
        try:
            i = _index_on_or_before(dates, d)
            if i < 63:
                continue
            bits.append(f"{label} {_ret(closes, i, 21):+.1%} over 1 month, {_ret(closes, i, 63):+.1%} over 3 months")
        except Exception:
            continue
    line = "; ".join(bits)
    if failed:
        return line            # a fetch failed: don't keep the partial line for the day; retried after FAIL_RETRY_S
    if len(_regime_cache) > 400:
        _regime_cache.clear()
    _regime_cache[d] = line
    return line
