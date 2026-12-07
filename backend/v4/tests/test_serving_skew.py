"""Same inputs live as in testing (research.serving_skew): a real-time call's stored inputs are re-computed the way a
practice call gets them, from the last close that was final when the call was made. A call made while the market was
open (which read the unfinished day as a close) is flagged; one made after the close isn't; an input filled in later as
of the day before entry is counted apart; nothing after the call is ever read. Reporting only."""
from __future__ import annotations

from datetime import date

import pytest

from backend.v4 import db, market, research

RULE = {"active": True, "kind": "rule", "model": "rule:avoid right-skewed stocks (-z_rskew)", "mix": False,
        "keys": ["z_rskew"], "mu": [0.0], "sd": [1.0], "w": [-1.0]}
DEC7 = date(2026, 12, 7)  # a Monday
# rskew per ticker: as of Friday's close (what a practice call reads), and as of Monday (part-day or final)
FRI = {"X0": 0.1, "X1": 0.5}
MON = {"X0": 0.6, "X1": 0.2}


@pytest.fixture(autouse=True)
def _db(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("MP_SQLITE_PATH", str(tmp_path / "t.db"))
    db.reset_for_tests()
    yield


def _call(bid, created, source="seed_news", as_of="2026-12-07", picks=()):
    db.execute("INSERT INTO beliefs (id, user_id, text, norm_text, created_at, as_of_date, source, direction) VALUES (?,?,?,?,?,?,?,?)",
               (bid, "seed", "x", "x", created, as_of, source, "bullish"))
    for j, (tk, num) in enumerate(picks):
        db.execute("INSERT INTO picks (id, belief_id, ticker, direction, entry_date, entry_price, features) VALUES (?,?,?,?,?,?,?)",
                   (f"{bid}-{j}", bid, tk, "bullish", as_of, 10.0, db.dumps({"num": num})))


@pytest.fixture
def seen(monkeypatch):
    calls = []

    def feats(ticker, as_of):
        assert ticker != "BAD", "practice or old calls are not sampled"
        calls.append((ticker, as_of))
        mon = as_of >= DEC7
        return {"rskew": (MON if mon else FRI)[ticker], "mom20": 0.05 if mon else 0.02}

    monkeypatch.setattr(market, "features", feats)
    monkeypatch.setattr(research, "ranker", lambda: dict(RULE))
    return calls


def test_in_session_call_is_flagged_and_after_close_call_is_not(seen):
    # 11am New York Monday: the engine read Monday's unfinished bar (MON values); practice would read Friday's close
    _call("b-open", "2026-12-07T16:00:00+00:00", picks=[("X0", {"rskew": 0.6, "mom20": 0.05}), ("X1", {"rskew": 0.2, "mom20": 0.05})])
    # 5pm New York Monday: Monday's close was final, so the stored values are what practice reads too
    _call("b-close", "2026-12-07T22:00:00+00:00", picks=[("X0", {"rskew": 0.6, "mom20": 0.05}), ("X1", {"rskew": 0.2, "mom20": 0.05})])
    # not sampled: practice backfill, and a call older than the window
    _call("b-practice", "2026-12-07T22:00:00+00:00", source="seed_backfill", picks=[("BAD", {"rskew": 0.0})])
    _call("b-old", "2026-11-01T22:00:00+00:00", as_of="2026-11-01", picks=[("BAD", {"rskew": 0.0})])
    out = research.serving_skew(today=date(2026, 12, 8))
    assert out["calls"] == 2 and out["picks"] == 4
    assert out["session"] == {"picks": 2, "differ": 2, "share": 1.0}
    assert out["outside"] == {"picks": 2, "differ": 0, "share": 0.0}
    assert out["session_calls"] == 1
    assert out["features"]["rskew"]["differ"] == 2 and out["features"]["rskew"]["differ_session"] == 2
    assert set(out["worst"]) == {"rskew", "mom20"}
    assert all(e.startswith("b-open") for e in out["examples"])
    # the rule's #1 flips on the in-session call (stored: X1, least skewed on the part day; practice way: X0)
    assert out["top1"] == {"model": RULE["model"], "n": 2, "same": 1, "share": 0.5, "session_n": 1, "session_same": 0}
    # never a close after the call: in session -> Sunday (falls back to Friday), after the close -> Monday
    assert max(a for _, a in seen) <= DEC7
    assert {a for t, a in seen} == {date(2026, 12, 6), DEC7}


def test_input_filled_in_later_as_of_the_day_before_counts_apart(seen):
    # after the close, but mom20 was stored by the later fill (research.enrich: as of the day before entry)
    _call("b-late", "2026-12-07T22:00:00+00:00", picks=[("X0", {"rskew": 0.6, "mom20": 0.02}), ("X1", {"rskew": 0.2, "mom20": 0.02})])
    out = research.serving_skew(today=date(2026, 12, 8))
    assert out["filled_later"] == 2
    assert out["all"]["differ"] == 0
    assert out["top1"]["share"] == 1.0


def test_no_top1_when_ranker_is_off_and_nothing_when_no_calls(seen, monkeypatch):
    assert research.serving_skew(today=date(2026, 12, 8))["picks"] == 0
    _call("b-open", "2026-12-07T16:00:00+00:00", picks=[("X0", {"rskew": 0.6}), ("X1", {"rskew": 0.2})])
    monkeypatch.setattr(research, "ranker", lambda: None)
    out = research.serving_skew(today=date(2026, 12, 8))
    assert out["picks"] == 2 and "top1" not in out


def test_sessions_and_final_close_dates():
    assert research.in_session("2026-12-07T14:30:00+00:00")       # 9:30am New York
    assert not research.in_session("2026-12-07T14:29:00+00:00")
    assert not research.in_session("2026-12-07T21:00:00+00:00")   # 4pm
    assert not research.in_session("2026-12-05T16:00:00+00:00")   # Saturday
    assert research.last_final_close("2026-12-07T21:00:00+00:00") == DEC7
    assert research.last_final_close("2026-12-07T20:59:00+00:00") == date(2026, 12, 6)
    assert research.last_final_close("2026-12-08T03:00:00+00:00") == DEC7  # 10pm Monday New York


def test_store_round_trips_and_brain_only_shows_a_checked_sample(seen):
    assert research.skew_store()["picks"] == 0
    assert research.skew_latest()["picks"] == 0
    from backend.v4 import brain
    assert "skew" not in brain._skill()
