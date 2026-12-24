"""The live forward test's lead against stocks of the same size and past-year trend (tiltmatch.py)."""
from __future__ import annotations

import pytest

from backend.v4 import brain, db, tiltmatch
from backend.v4.tests.test_record import _add, _db  # noqa: F401  (_db: the throwaway database fixture)


def _feat(pid, ldvol, mom, extra=""):
    db.execute("UPDATE picks SET features = ? WHERE id = ?",
               ('{"num": {"z_ldvol": 1, "ldvol": %s, "mom250": %s%s}}' % (ldvol, mom, extra), pid))


def _summary(tops, leads, days):
    return {"lift_t": 1.0, "lift_t_nw": 1.5, "overlap_floor": False}


def _pool(n, ret=lambda k: 0.0):
    """n stocks on one day, ticker S{k}: size k, past-year return k (so the nine groups follow k)."""
    return {f"S{k:03d}": (float(k), float(k), [ret(k)]) for k in range(n)}


def test_hourly_copies_both_numbers_once_and_marks_placeholders_unknown():
    _add("a", "seed_news", [("bullish", 0.05, 0.01), ("bearish", 0.02, 0.01), ("bullish", 0.01, 0.01)])
    _add("old", "seed_backfill", [("bullish", 0.05, 0.01)] * 2)
    _feat("a-0", 18.5, 0.25, ', "beta": 1.2')
    _feat("a-1", 15.0, 0.0)          # too little history: both placeholders
    _feat("old-0", 18.0, 0.1)
    db.execute("UPDATE picks SET features = ? WHERE id = ?", ('{"num": {"ldvol": 17.0}}', "a-2"))  # no mom250 yet
    assert tiltmatch.hourly() == {"stored": 2, "left": 1}
    assert tiltmatch.hourly() == {"stored": 0, "left": 1}
    got = {r["pick_id"]: (r["ldvol"], r["mom"]) for r in db.query("SELECT * FROM pick_tilts")}
    assert got == {"a-0": (18.5, 0.25), "a-1": (None, None)}


def test_groups_are_thirds_by_size_then_by_trend_inside_each():
    b = tiltmatch.benchmarks(_pool(45, ret=lambda k: k / 100))
    assert len(b) == 45
    # S000-S014 are the small third; inside it S000-S004 the flattest: their average return is 0.02
    assert b["S000"][:3] == (pytest.approx(0.02), 0, 0) and b["S044"][1:3] == (2, 2)
    assert b["S000"][3] == pytest.approx(0.5 / 45) and b["S044"][4] == pytest.approx(44.5 / 45)
    assert tiltmatch.benchmarks(_pool(44)) == {}   # too few stocks that day to form nine groups


def _calls(top_ret, other_ret, n=45, day="2026-11-03"):
    """One call per pair of neighbouring stocks: the #1 bullish on the bigger, past-winning one."""
    calls = []
    for k in range(0, n - 1, 2):
        hi, lo = f"S{k + 1:03d}", f"S{k:03d}"
        ideas = [(True, hi, "bullish", top_ret(k + 1), float(k + 1), float(k + 1)),
                 (False, lo, "bullish", other_ret(k), float(k), float(k))]
        calls.append({"lift": top_ret(k + 1) - (top_ret(k + 1) + other_ret(k)) / 2, "day": day, "ideas": ideas})
    # a filler call so every stock is in the day's pool
    calls.append({"lift": 0.0, "day": day, "ideas": [(True, f"S{n - 1:03d}", "bullish", top_ret(n - 1), float(n - 1), float(n - 1)),
                                                      (False, "S000", "bullish", other_ret(0), 0.0, 0.0)]})
    return calls


def test_a_lead_that_is_only_size_and_trend_disappears():
    # every stock returns its group's level exactly: bigger past winners did better, nothing else
    level = lambda k: 0.01 * (k // 15) + 0.003 * ((k % 15) // 5)  # noqa: E731
    out = tiltmatch.matched(_calls(level, level), _summary)
    assert out["calls"] == 23 and out["cover"] == 1 and out["days"] == 1
    assert out["gross_lift"] > 0 and out["lift"] == pytest.approx(0, abs=1e-9)
    assert out["lean_size"] > out["lean_size_avg"] and out["lean_trend"] > out["lean_trend_avg"]
    assert (out["lift_t"], out["lift_t_nw"], out["overlap_floor"]) == (1.0, 1.5, False)


def test_a_lead_beyond_its_group_stays_and_a_bearish_call_flips_the_lean():
    out = tiltmatch.matched(_calls(lambda k: 0.02, lambda k: 0.0), _summary)
    assert out["lift"] > 0.005
    calls = _calls(lambda k: 0.0, lambda k: 0.0)
    for c in calls:
        c["ideas"] = [(i[0], i[1], "bearish", *i[3:]) for i in c["ideas"]]
    out = tiltmatch.matched(calls, _summary)
    assert out["lean_size"] < 0 and out["lean_trend"] < 0 and out["lift"] == pytest.approx(0, abs=1e-9)


def test_a_call_with_an_unknown_number_or_a_small_day_lowers_the_cover():
    calls = _calls(lambda k: 0.01, lambda k: 0.0)
    calls[0]["ideas"][1] = (*calls[0]["ideas"][1][:4], None, 3.0)
    small = _calls(lambda k: 0.01, lambda k: 0.0, n=11, day="2026-11-04")
    out = tiltmatch.matched(calls + small, _summary)
    assert out == {"calls": 22, "cover": round(22 / 29, 4)}   # under 90%: no figure, only the cover
    assert tiltmatch.matched([], _summary) is None


def test_the_forward_test_carries_it_without_moving_the_record(monkeypatch):
    monkeypatch.setattr(tiltmatch, "MIN_POOL", 2)
    _add("a", "seed_news", [("bullish", 0.08, 0.01), ("bullish", 0.01, 0.01)])
    _add("b", "seed_news", [("bearish", -0.02, 0.01), ("bearish", 0.03, 0.01)])
    before = brain._forward()["by_days"]["7"]
    assert "tilt" not in before
    # the tickers are shared (T0, T1) across both calls: a pool of 2 stocks (minimum patched down), one per group
    for p, (lv, mo) in {"a-0": (19, 0.3), "a-1": (16, -0.1), "b-0": (19, 0.3), "b-1": (16, -0.1)}.items():
        _feat(p, lv, mo)
    tiltmatch.hourly()
    f = brain._forward()["by_days"]["7"]
    t = f.pop("tilt")
    assert f == before   # the shown record doesn't move
    # T0's group average is its own average over both calls (0.08 and -0.02): each #1 is 0.05 ahead of it, T1 0.01 behind
    assert (t["calls"], t["cover"], t["gross_lift"], t["lift"]) == (2, 1, 0.03, 0.03)
    # a's #1 is bullish on the bigger stock (+25), b's bearish on it (-25); each call's two ideas lean opposite ways
    assert (t["lean_size"], t["lean_size_avg"], t["lean_trend"]) == (0.0, 0.0, 0.0)
