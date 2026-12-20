"""The live forward test's lead against the S&P at each stock's own beta (betamatch.py), on planted betas."""
from __future__ import annotations

import pytest

from backend.v4 import betamatch, brain, db
from backend.v4.tests.test_record import _add, _db, _read  # noqa: F401  (_db: the throwaway database fixture)


def _beta(pid, b, extra=""):
    db.execute("UPDATE picks SET features = ? WHERE id = ?", ('{"num": {"dbeta": 9.5, "beta": %s%s}}' % (b, extra), pid))


def test_a_cut_off_or_missing_number_is_unknown():
    assert betamatch.parse(" 1.25, \"max5\": 0.1") == 1.25
    assert betamatch.parse(" -6.763385957270072e-05}") == pytest.approx(-6.76e-05, abs=1e-7)
    for bad in (" 1.25", " -6.763e", " null,", "", None):
        assert betamatch.parse(bad) is None


def test_hourly_copies_each_graded_real_time_beta_once_and_resumes():
    _add("a", "seed_news", [("bullish", 0.05, 0.01), ("bearish", 0.02, 0.01), ("volatile", 0.1, 0.01)])
    _add("old", "seed_backfill", [("bullish", 0.05, 0.01)] * 2)
    _add("new", "seed_news", [("bullish", 0.05, 0.01)] * 2, days=())  # not graded yet
    for p in ("a-0", "old-0", "new-0"):
        _beta(p, 1.5, ', "max5": 0.1')
    assert betamatch.hourly() == {"stored": 1, "left": 1}  # a-1 has no beta yet (research.enrich adds it later)
    _beta("a-1", 0.5)
    assert betamatch.hourly() == {"stored": 1, "left": 0}
    assert betamatch.hourly() == {"stored": 0, "left": 0}
    assert {r["pick_id"]: r["beta"] for r in db.query("SELECT * FROM pick_betas")} == {"a-0": 1.5, "a-1": 0.5}


def test_a_lead_that_is_only_beta_disappears():
    # the market rose 4%; every stock moved exactly its beta times that, so there is no skill in the #1's lead
    _add("a", "seed_news", [("bullish", 0.08, 0.04), ("bullish", 0.04, 0.04)])
    _add("b", "seed_news", [("bearish", 0.02, 0.04), ("bearish", 0.06, 0.04)], day="2026-11-04")
    before = brain._forward()["by_days"]["7"]
    assert "risk" not in before and before["lift"] == 0.02
    for p, b in (("a-0", 2.0), ("a-1", 1.0), ("b-0", 0.5), ("b-1", 1.5)):
        _beta(p, b)
    betamatch.hourly()
    f = brain._forward()["by_days"]["7"]
    r = f.pop("risk")
    assert f == before  # the shown record doesn't move
    assert r["lift"] == 0 and r["gross_lift"] == 0.02 and r["top_avg"] == 0
    assert (r["calls"], r["cover"], r["beta"], r["beta_avg"], r["spy"]) == (2, 1, 1.25, 1.25, 0.04)
    rows = _read()[1]
    assert [x["pick1_beta"] for x in rows] == ["2.0000", "0.5000"]
    assert [float(x["lead_beta_matched_pct"]) for x in rows] == [0, 0]


def test_a_beta_of_one_is_the_plain_grade_and_a_missing_one_lowers_the_cover():
    _add("a", "seed_news", [("bullish", 0.05, 0.01), ("bearish", 0.02, 0.01)])
    _add("b", "seed_news", [("bullish", 0.05, 0.01)] * 2)
    for p in ("a-0", "a-1"):
        _beta(p, 1.0)
    betamatch.hourly()
    assert brain._forward()["by_days"]["7"]["risk"] == {"calls": 1, "cover": 0.5}
    assert [x["lead_beta_matched_pct"] for x in _read()[1]].count("") == 1
    _beta("b-0", 1.0), _beta("b-1", 1.0)
    betamatch.hourly()
    r = brain._forward()["by_days"]["7"]["risk"]
    assert r["lift"] == r["gross_lift"]
