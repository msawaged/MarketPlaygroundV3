"""Is 4% the market's rate? The plain yardstick: the US Treasury's own bill yields.

ratecheck.py reads the rate from SPY's and QQQ's listed options, which are American, and the early-exercise correction
that needs is too big to trust to within a point (2026-12-14: readings 4.5% to 7.8%). A derivatives desk's first
yardstick is simpler: what short Treasury bills yield. The Treasury publishes its daily par yield curve (CMT) after
each trading day as a CSV, free and without a key; we read the 1-month and 3-month points once a day.

CMT yields on bills are bond-equivalent: simple interest over a 365-day year. Option models (strategy.RISK_FREE)
compound continuously, so each point is also given as r_c = ln(1 + y t) / t, with t = 1/12 or 1/4 of a year (a few
hundredths of a point lower at 4%).

Reporting only: nothing here changes a price, odd, grade, pick or gate. The app prices at strategy.RISK_FREE;
/methods shows the bills beside it. A failed fetch keeps the last good reading."""
from __future__ import annotations

import csv
import io
import json
import math
from datetime import datetime, timedelta, timezone
from typing import Callable, Optional

from . import db

KEY = "billrate:v1"
URL = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{year}/all"
       "?type=daily_treasury_yield_curve&field_tdr_date_value={year}&page&_format=csv")
POINTS = (("m1", ("1 Mo",), 1 / 12), ("m3", ("3 Mo",), 0.25))   # our key, CSV column names, years to maturity
EVERY_HOURS = 6        # re-fetch at most this often (the curve changes once a day, after the close)
MAX_AGE_DAYS = 10      # a reading older than this isn't shown (the feed has stopped or moved)


def continuous(y: float, t: float) -> float:
    """Bond-equivalent (simple, 365-day) yield -> continuously compounded rate over t years."""
    return math.log(1.0 + y * t) / t


def _day(s: str) -> Optional[str]:
    s = (s or "").strip()
    for fmt in ("%m/%d/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            pass
    return None


def _pct(v) -> Optional[float]:
    try:
        x = float(str(v).strip())
    except (TypeError, ValueError):
        return None
    return x / 100.0 if 0.0 <= x < 50.0 else None


def parse(text: str) -> list[dict]:
    """The Treasury's yield-curve CSV -> [{day, m1, m3}] (decimals, bond-equivalent), newest first. Columns are found
    by name; rows without a date or without both points are dropped."""
    rows = []
    reader = csv.DictReader(io.StringIO((text or "").lstrip("﻿")))
    for r in reader:
        r = {(k or "").strip(): v for k, v in r.items()}
        d = _day(r.get("Date", ""))
        if not d:
            continue
        row = {"day": d}
        for key, cols, _t in POINTS:
            row[key] = next((p for p in (_pct(r.get(c)) for c in cols) if p is not None), None)
        if all(row[k] is not None for k, _c, _t in POINTS):
            rows.append(row)
    rows.sort(key=lambda x: x["day"], reverse=True)
    return rows


def _fetch(year: int) -> str:
    import requests
    resp = requests.get(URL.format(year=year), timeout=20,
                        headers={"User-Agent": "MarketPlayground rate check (marketplayground-web.onrender.com)",
                                 "Accept": "text/csv,*/*"})
    resp.raise_for_status()
    return resp.text


def reading(rows: list[dict], used: float) -> Optional[dict]:
    """The newest day's 1- and 3-month yields, continuous equivalents, and what pricing at `used` instead of the
    3-month bill does to a 30-day at-the-money call and Close Call's odds (ratecheck.price_effect)."""
    if not rows:
        return None
    from .ratecheck import price_effect
    r = rows[0]
    out = {"day": r["day"], "used": used}
    for key, _c, t in POINTS:
        out[key] = round(r[key], 5)
        out[key + "_cc"] = round(continuous(r[key], t), 5)
    out["effect"] = price_effect(out["m3_cc"], used)
    return out


def run(fetch: Optional[Callable[[int], str]] = None, now: Optional[datetime] = None) -> dict:
    from .strategy import RISK_FREE
    fetch = fetch or _fetch
    now = now or datetime.now(timezone.utc)
    out = {"at": now.isoformat()}
    rows: list[dict] = []
    try:
        rows = parse(fetch(now.year))
        if not rows:  # early January: this year's file has no trading days yet
            rows = parse(fetch(now.year - 1))
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {str(e)[:160]}"
        return out
    got = reading(rows, RISK_FREE)
    if not got:
        out["error"] = "no rows with both the 1-month and 3-month yields"
        return out
    out.update(got)
    return out


def latest() -> Optional[dict]:
    try:
        row = db.query_one("SELECT v FROM kv_cache WHERE k = ?", (KEY,))
        return json.loads(row["v"]) if row and row.get("v") else None
    except Exception:
        return None


def store(out: dict) -> dict:
    prev = latest()
    if out.get("error") and prev and not prev.get("error"):
        prev["last_error"] = {"at": out["at"], "error": out["error"]}
        prev["tried_at"] = out["at"]
        out = prev
    else:
        out["tried_at"] = out["at"]
    db.execute("DELETE FROM kv_cache WHERE k = ?", (KEY,))
    db.execute("INSERT INTO kv_cache (k, v, created_at) VALUES (?,?,?)", (KEY, json.dumps(out), out["at"]))
    return out


def daily(force: bool = False, fetch: Optional[Callable[[int], str]] = None, now: Optional[datetime] = None) -> dict:
    """The hourly job's hook: fetch at most every EVERY_HOURS hours (a failed try counts, so a down feed isn't hammered)."""
    now = now or datetime.now(timezone.utc)
    if not force:
        prev = latest()
        tried = (prev or {}).get("tried_at")
        try:
            if tried and now - datetime.fromisoformat(tried) < timedelta(hours=EVERY_HOURS):
                return {"skipped": "fetched recently"}
        except ValueError:
            pass
    return store(run(fetch, now))


def summary(today: Optional[str] = None) -> Optional[dict]:
    """For /v4/methods: the newest reading, or None (never read, or older than MAX_AGE_DAYS)."""
    r = latest()
    if not r or r.get("error") or not r.get("day"):
        return None
    today = today or datetime.now(timezone.utc).date().isoformat()
    try:
        age = (datetime.fromisoformat(today) - datetime.fromisoformat(r["day"])).days
    except ValueError:
        return None
    if age > MAX_AGE_DAYS:
        return None
    return {k: r.get(k) for k in ("day", "used", "m1", "m3", "m1_cc", "m3_cc", "effect")}
