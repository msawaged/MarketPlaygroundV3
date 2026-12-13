"""Which prices are we grading on? (feedcheck): IEX daily bars against the consolidated tape (SIP) on planted bars.
The close gap in bps, IEX's missing sessions and share of volume, beta on both feeds, and how many recent grades change
side read from the other feed. Reporting only: no grade, feature or pick is touched."""
from __future__ import annotations

import random
from datetime import date, datetime, timedelta, timezone

import pytest

from backend.v4 import db, feedcheck, methods

TODAY = date(2026, 12, 11)
NOW = datetime(2026, 12, 11, 22, 0, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def _db(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("MP_SQLITE_PATH", str(tmp_path / "t.db"))
    db.reset_for_tests()
    yield


def _days(n=320):
    d, out = TODAY, []
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d -= timedelta(days=1)
    return out[::-1]


DAYS = _days()


def _planted():
    """SIP: SPY a random walk, LIQ = 1.5 x SPY's moves, THIN = 0.5 x plus noise. IEX: LIQ's close identical (bar
    the volume, 2%); THIN's close 40 bps high every 4th session and missing every 10th, volume 1%."""
    rnd = random.Random(7)
    spy, liq, thin = [100.0], [50.0], [20.0]
    for _ in DAYS[1:]:
        m = rnd.gauss(0, 0.01)
        spy.append(spy[-1] * (1 + m))
        liq.append(liq[-1] * (1 + 1.5 * m))
        thin.append(thin[-1] * (1 + 0.5 * m + rnd.gauss(0, 0.01)))
    sip = {"SPY": [(d, c, 8e7) for d, c in zip(DAYS, spy)],
           "LIQ": [(d, c, 2e7) for d, c in zip(DAYS, liq)],     # ~$1bn a day: liquid
           "THIN": [(d, c, 2e5) for d, c in zip(DAYS, thin)]}   # ~$4M a day: thin
    iex = {"SPY": [(d, c, v * 0.02) for d, c, v in sip["SPY"]],
           "LIQ": [(d, c, v * 0.02) for d, c, v in sip["LIQ"]],
           "THIN": [(d, c * (1.004 if k % 4 == 0 else 1.0), v * 0.01) for k, (d, c, v) in enumerate(sip["THIN"])
                    if k % 10 != 5]}
    return iex, sip


def _pick(pid, tk, direction, entry, ev):
    db.execute("INSERT INTO beliefs (id, user_id, text, norm_text, created_at, as_of_date, source) VALUES (?,?,?,?,?,?,?)",
               (f"b{pid}", "seed", "x", "x", entry, entry, "seed_news"))
    db.execute("INSERT INTO picks (id, belief_id, ticker, direction, entry_date, entry_price) VALUES (?,?,?,?,?,?)",
               (pid, f"b{pid}", tk, direction, entry, 10.0))
    db.execute("INSERT INTO outcomes (pick_id, checkpoint_days, eval_date, price, ret, spy_ret, dir_excess, graded_at) "
               "VALUES (?,?,?,?,?,?,?,?)", (pid, 7, ev, 10.0, 0.0, 0.0, 0.0, NOW.isoformat()))


def test_compare_on_planted_bars():
    iex, sip = _planted()
    r = feedcheck.compare(iex, sip, [], ["LIQ", "THIN"], DAYS[0])
    rows = {x["ticker"]: x for x in r["rows"]}
    assert r["tickers"] == 3 and r["thin"] == 1
    assert rows["LIQ"]["gap_med_bps"] == 0 and rows["LIQ"]["missing_pct"] == 0
    assert rows["THIN"]["gap_p95_bps"] == pytest.approx(40, abs=0.5)    # 40 bps on a quarter of sessions
    assert rows["THIN"]["gap_med_bps"] == 0
    assert rows["THIN"]["missing_pct"] == pytest.approx(10, abs=0.5)
    assert rows["THIN"]["iex_vol_pct"] == 1.0 and rows["LIQ"]["iex_vol_pct"] == 2.0
    assert rows["LIQ"]["beta_iex"] == rows["LIQ"]["beta_sip"] == pytest.approx(1.5, abs=0.01)
    assert rows["THIN"]["beta_sip"] == pytest.approx(0.5, abs=0.2)
    assert r["gap_p95_bps_thin"] == pytest.approx(40, abs=0.5) and r["gap_med_bps_liquid"] == 0
    assert r["worst"][0]["ticker"] == "THIN" or r["worst"][0]["gap_med_bps"] == 0


def test_a_near_tie_grade_changes_side_and_a_clear_one_does_not():
    iex, sip = _planted()
    # THIN entry on a session where IEX reads 40 bps high (k % 4 == 0), check a week later on a normal one
    k = next(k for k in range(200, 300) if k % 4 == 0 and k % 10 != 5 and (k + 5) % 4 and (k + 5) % 10 != 5)
    e, ev = DAYS[k], DAYS[k + 5]
    si = {d: c for d, c, _ in sip["THIN"]}
    sp = {d: c for d, c, _ in sip["SPY"]}
    sip_grade = (si[ev] / si[e] - 1) - (sp[ev] / sp[e] - 1)
    iex_grade = (si[ev] / (si[e] * 1.004) - 1) - (sp[ev] / sp[e] - 1)
    grades = [{"ticker": "THIN", "direction": "bullish", "entry_date": e, "eval_date": ev},
              {"ticker": "LIQ", "direction": "bearish", "entry_date": e, "eval_date": ev}]
    r = feedcheck.compare(iex, sip, grades, ["LIQ", "THIN"], DAYS[0])
    assert r["grades"] == 2
    assert r["grade_flips"] == int((sip_grade > 0) != (iex_grade > 0))
    # two grades: LIQ's reads the same both ways (0), THIN's moves by the 40 bps; the 95th percentile sits near the top
    assert r["grade_diff_p95_pts"] == pytest.approx(0.95 * abs(sip_grade - iex_grade) * 100, abs=0.01)
    # calls before the fetched history are left out, not guessed
    old = [{"ticker": "LIQ", "direction": "bullish", "entry_date": "2020-01-02", "eval_date": DAYS[5]}]
    assert feedcheck.compare(iex, sip, old, ["LIQ"], DAYS[0])["grades"] == 0


def test_run_and_store_with_a_refused_sip_keeps_the_last_good_report(monkeypatch):
    iex, sip = _planted()
    _pick("p1", "LIQ", "bullish", DAYS[-20], DAYS[-15])   # picked within the last PICK_DAYS
    _pick("p2", "THIN", "bearish", DAYS[-20], DAYS[-15])
    seen = []

    def bars(syms, feed, start, end):
        seen.append((feed, tuple(syms), end))
        return {"iex": iex, "sip": sip}[feed]
    monkeypatch.setattr(feedcheck.market, "today", lambda: TODAY)
    out = feedcheck.store(bars)
    assert not out.get("error") and out["tickers"] == 3 and out["grades"] == 2 and out["grades_capped"] is False
    assert {f for f, _, _ in seen} == {"iex", "sip"} and "SPY" in seen[0][1]
    assert all(e <= (datetime.now(timezone.utc) - timedelta(minutes=15)).strftime("%Y-%m-%dT%H:%M:%SZ") for *_, e in seen)
    s = methods.facts()["feedcheck"]
    assert s["gap_p95_bps_thin"] == pytest.approx(40, abs=0.5) and "rows" not in s

    def refused(syms, feed, start, end):
        if feed == "sip":
            raise RuntimeError("HTTP 403 subscription does not permit querying recent SIP data")
        return iex
    kept = feedcheck.store(refused)
    assert kept["tickers"] == 3 and "403" in kept["last_error"]["error"]
    assert methods.facts()["feedcheck"]["tickers"] == 3


def test_no_key_and_no_report_say_nothing(monkeypatch):
    monkeypatch.delenv("ALPACA_API_KEY", raising=False)
    assert feedcheck.run()["error"] == "no market data key"
    assert feedcheck.summary() is None and methods.facts()["feedcheck"] is None
