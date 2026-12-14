"""The Brain page's scorecard says when a fixed research rule (not a trained model) orders the live #1, and carries
the real-time check behind it (research.fit_production's `live`)."""
from __future__ import annotations

import pytest

from backend.v4 import brain, db, research


@pytest.fixture(autouse=True)
def _db(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("MP_SQLITE_PATH", str(tmp_path / "t.db"))
    db.reset_for_tests()
    yield


def _rv(**kw):
    return {"active": True, "at": "2026-12-08T07:00:00+00:00", "oos": {"n": 900, "lift": 0.0145}, "risk_check": True,
            "mix": False, **kw}


def test_rule_ranker_is_named_with_its_real_time_proof(monkeypatch):
    live = {"ok": True, "n": 312, "days": 30, "needed": 300, "alone": True, "candidate": "rule:avoid right-skewed stocks (-z_rskew)",
            "mix": {"n": 312, "avg": 0.0061, "beat": 0.55}, "app": {"n": 312, "avg": 0.0032}, "need": ["rskew"],
            "ranker_ordered": 0}
    monkeypatch.setattr(research, "ranker", lambda: _rv(kind="rule", model="rule:avoid right-skewed stocks (-z_rskew)", live=live))
    r = brain._skill()["ranker"]
    assert r["kind"] == "rule"
    assert r["rule"] == "avoid right-skewed stocks (-z_rskew)"
    assert r["live"] == {"candidate": live["candidate"], "ok": True, "n": 312, "needed": 300, "days": 30, "alone": True,
                         "ours": 0.0061, "app": 0.0032, "need": ["rskew"],
                         "graded": None, "ranker_ordered": 0, "missing_inputs": None, "checked_at": None, "gap_cs": None}


def test_learned_model_has_no_rule_and_missing_live_is_none(monkeypatch):
    monkeypatch.setattr(research, "ranker", lambda: _rv(kind="mlp", model="mlp_adj"))
    r = brain._skill()["ranker"]
    assert r["kind"] == "mlp" and r["rule"] is None and r["live"] is None


def test_live_summary_tolerates_a_failed_check():
    s = brain._live_summary({"ok": False, "n": 0, "reason": "OperationalError"})
    assert s["ok"] is False and s["n"] == 0 and s["ours"] is None and s["app"] is None
    assert brain._live_summary(None) is None
