"""A web restart redoes the heavy research run only when the stored one is out of date (research.startup_plan)."""
from datetime import datetime, timedelta, timezone

from backend.v4 import research


def _at(hours_ago: float) -> str:
    return (datetime.now(timezone.utc) - timedelta(hours=hours_ago)).isoformat()


def test_code_sig_is_stable_and_short():
    a, b = research.code_sig(), research.code_sig()
    assert a == b and len(a) == 12


def test_current_run_by_same_code_is_not_redone():
    sig = "abc123def456"
    stored = {"at": _at(3), "code": sig, "results": {}}
    rt = {"at": _at(2.9)}
    assert research.startup_plan(stored, rt, sig) == {"research": False, "realtime": False}


def test_redone_when_missing_failed_old_or_other_code():
    sig = "abc123def456"
    rt = {"at": _at(1)}
    assert research.startup_plan(None, rt, sig)["research"]
    assert research.startup_plan({"error": "boom", "at": _at(1), "code": sig}, rt, sig)["research"]
    assert research.startup_plan({"at": _at(21), "code": sig}, rt, sig)["research"]
    assert research.startup_plan({"at": _at(1), "code": "otherversion"}, rt, sig)["research"]
    assert research.startup_plan({"at": _at(1)}, rt, sig)["research"]  # stored before runs carried a code signature
    assert research.startup_plan({"at": "not a date", "code": sig}, rt, sig)["research"]
    # whenever research is redone, the real-time scores follow it
    assert research.startup_plan(None, rt, sig)["realtime"]


def test_realtime_redone_when_missing_old_or_older_than_research():
    sig = "abc123def456"
    stored = {"at": _at(3), "code": sig}
    assert research.startup_plan(stored, None, sig) == {"research": False, "realtime": True}
    assert research.startup_plan(stored, {"at": _at(4)}, sig)["realtime"]  # made before the stored research run
    assert research.startup_plan(stored, {"at": _at(1)}, sig)["realtime"] is False

