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
    assert research.startup_plan(stored, rt, sig) == {"research": False, "realtime": False, "stale_code": False}


def test_redone_when_missing_failed_or_stale():
    sig = "abc123def456"
    rt = {"at": _at(1)}
    assert research.startup_plan(None, rt, sig)["research"]
    assert research.startup_plan({"error": "boom", "at": _at(1), "code": sig}, rt, sig)["research"]
    assert research.startup_plan({"at": _at(97), "code": sig}, rt, sig)["research"]  # nightly job stopped running
    assert research.startup_plan({"at": "not a date", "code": sig}, rt, sig)["research"]
    # whenever research is redone, the real-time scores follow it
    assert research.startup_plan(None, rt, sig)["realtime"]


def test_not_redone_on_web_for_new_code_or_a_weekend():
    """Dec 14 02:19 UTC: the re-run after a research.py change was killed at the web service's 512Mi limit. Changed
    code waits for the nightly grading job, and a stored run from Friday night is still fine on Monday."""
    sig = "abc123def456"
    rt = {"at": _at(1)}
    p = research.startup_plan({"at": _at(2), "code": "otherversion"}, rt, sig)
    assert p["research"] is False and p["stale_code"] is True
    assert research.startup_plan({"at": _at(2)}, rt, sig)["stale_code"] is True  # stored before runs carried a code
    assert research.startup_plan({"at": _at(70), "code": sig}, None, sig)["research"] is False
    assert research.startup_plan({"at": _at(70), "code": sig}, None, sig)["realtime"] is True


def test_realtime_redone_when_missing_old_or_older_than_research():
    sig = "abc123def456"
    stored = {"at": _at(3), "code": sig}
    assert research.startup_plan(stored, None, sig) == {"research": False, "realtime": True, "stale_code": False}
    assert research.startup_plan(stored, {"at": _at(4)}, sig)["realtime"]  # made before the stored research run
    assert research.startup_plan(stored, {"at": _at(1)}, sig)["realtime"] is False

