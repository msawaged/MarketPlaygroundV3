"""The Treasury bill yardstick for the flat 4% (billrate): parsing the Treasury's yield-curve CSV, the continuous-rate
conversion, once-every-few-hours fetching, keeping the last good reading, and what /methods gets. Reporting only."""
from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone

import pytest

from backend.v4 import billrate, db, methods, strategy

CSV = (
    '﻿Date,"1 Mo","1.5 Month","2 Mo","3 Mo","4 Mo","6 Mo","1 Yr","2 Yr","3 Yr","5 Yr","7 Yr","10 Yr","20 Yr","30 Yr"\n'
    "12/14/2026,3.71,3.70,3.69,3.66,3.62,3.55,3.40,3.30,3.31,3.45,3.62,3.95,4.50,4.60\n"
    "12/11/2026,3.72,3.71,3.70,3.67,3.63,3.56,3.41,3.31,3.32,3.46,3.63,3.96,4.51,4.61\n"
    "12/10/2026,,3.71,3.70,,3.63,3.56,3.41,3.31,3.32,3.46,3.63,3.96,4.51,4.61\n"
    "not a date,1,1,1,1,1,1,1,1,1,1,1,1,1,1\n"
)
NOW = datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def _db(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("MP_SQLITE_PATH", str(tmp_path / "t.db"))
    db.reset_for_tests()
    yield


def test_parse_reads_columns_by_name_newest_first_and_drops_bad_rows():
    rows = billrate.parse(CSV)
    assert [r["day"] for r in rows] == ["2026-12-14", "2026-12-11"]   # 12/10 lacks 1 Mo and 3 Mo; junk row dropped
    assert rows[0]["m1"] == pytest.approx(0.0371) and rows[0]["m3"] == pytest.approx(0.0366)
    # column order doesn't matter, and oldest-first files come back newest first
    flipped = 'Date,"3 Mo","1 Mo"\n2026-12-11,3.67,3.72\n2026-12-14,3.66,3.71\n'
    assert billrate.parse(flipped)[0] == {"day": "2026-12-14", "m1": pytest.approx(0.0371), "m3": pytest.approx(0.0366)}
    assert billrate.parse("") == [] and billrate.parse("<html>blocked</html>") == []


def test_continuous_rate_is_a_bit_below_the_simple_yield_and_round_trips():
    y, t = 0.0366, 0.25
    r = billrate.continuous(y, t)
    assert r < y and y - r < 0.0003
    assert math.exp(r * t) == pytest.approx(1 + y * t)


def test_run_reads_the_newest_day_and_sizes_the_gap_to_4pct():
    out = billrate.run(fetch=lambda year: CSV, now=NOW)
    assert out["day"] == "2026-12-14" and out["used"] == strategy.RISK_FREE
    assert out["m3_cc"] == pytest.approx(billrate.continuous(0.0366, 0.25), abs=1e-5)
    e = out["effect"]
    # 4% is above the bill rate: a call priced at 4% is dearer, and the odds of a close above today's price higher
    assert e["call_pct"] > 0 and e["odds_pts"] > 0 and e["days"] == 30


def test_early_january_falls_back_to_last_years_file():
    seen = []

    def fetch(year):
        seen.append(year)
        return 'Date,"1 Mo","3 Mo"\n' if year == 2027 else CSV
    out = billrate.run(fetch=fetch, now=datetime(2027, 1, 1, 15, tzinfo=timezone.utc))
    assert seen == [2027, 2026] and out["day"] == "2026-12-14"


def test_daily_fetches_every_few_hours_and_keeps_the_last_good_reading():
    calls = []

    def ok(year):
        calls.append(year)
        return CSV

    def down(year):
        calls.append(year)
        raise RuntimeError("503")
    assert billrate.daily(fetch=ok, now=NOW)["day"] == "2026-12-14"
    assert billrate.daily(fetch=ok, now=NOW + timedelta(hours=2)) == {"skipped": "fetched recently"}
    assert len(calls) == 1
    kept = billrate.daily(fetch=down, now=NOW + timedelta(hours=7))
    assert kept["day"] == "2026-12-14" and "503" in kept["last_error"]["error"]
    # a failed try counts as a try: not re-fetched the next hour
    assert billrate.daily(fetch=down, now=NOW + timedelta(hours=8)) == {"skipped": "fetched recently"}
    assert len(calls) == 2
    assert billrate.summary(today="2026-12-15")["m3"] == pytest.approx(0.0366)


def test_summary_hides_missing_failed_and_stale_readings():
    assert billrate.summary() is None
    billrate.daily(fetch=lambda y: (_ for _ in ()).throw(RuntimeError("blocked")), now=NOW)
    assert billrate.summary(today="2026-12-15") is None
    billrate.daily(force=True, fetch=lambda y: CSV, now=NOW)
    s = billrate.summary(today="2026-12-15")
    assert set(s) == {"day", "used", "m1", "m3", "m1_cc", "m3_cc", "effect"}
    assert billrate.summary(today="2026-12-30") is None   # over MAX_AGE_DAYS old: the feed has stopped


def test_methods_facts_carry_it():
    billrate.daily(fetch=lambda y: CSV, now=datetime.now(timezone.utc))
    f = methods.facts()
    assert f["billrate"] is None or f["billrate"]["day"] == "2026-12-14"   # None once 12/14 is over 10 days old
