"""The Brain page says where the real-time proof's call count comes from: research.live_check reports every real-time
call graded at its horizon, how many the ranker itself ordered (left out) and how many lacked the rule's inputs (left
out), and brain._live_summary carries those through. Reporting only: which calls count and `ok` are unchanged."""
from __future__ import annotations

from backend.v4 import brain, research


def _b(miss=0, rv2=False):
    return {"date": "2026-11-01", **({"rv2": True} if rv2 else {}), "cands": [
        {"f": research.FeatRow({"z_mom60": 1.0}), "ex": 0.05, "exa": 0.05, "top": False, "app": 0.0, "miss": miss},
        {"f": research.FeatRow({"z_mom60": -1.0}), "ex": -0.05, "exa": -0.05, "top": True, "app": 1.0, "miss": 0}]}


def test_live_check_reports_where_its_count_comes_from(monkeypatch):
    research._set_keys()
    calls = [_b(), _b(), _b(research.COV_BIT["mom60"]), _b(rv2=True)]
    monkeypatch.setattr(research, "load", lambda **kw: list(calls))
    lc = research.live_check(None, [0.0], [1.0], [1.0], keys=["z_mom60"], alone=True, need=["mom60"], min_calls=1)
    assert lc["graded"] == 4 and lc["ranker_ordered"] == 1 and lc["missing_inputs"] == 1 and lc["n"] == 2
    assert lc["graded"] == lc["n"] + lc["ranker_ordered"] + lc["missing_inputs"]
    assert lc["ok"] and lc["checked_at"]
    # without `need` nothing is cut for missing inputs
    lc2 = research.live_check(None, [0.0], [1.0], [1.0], keys=["z_mom60"], alone=True, min_calls=1)
    assert lc2["missing_inputs"] == 0 and lc2["n"] == 3 and lc2["graded"] == 4

    s = brain._live_summary({**lc, "candidate": "rule:x"})
    assert (s["graded"], s["ranker_ordered"], s["missing_inputs"], s["n"]) == (4, 1, 1, 2)
    assert s["checked_at"] == lc["checked_at"]
