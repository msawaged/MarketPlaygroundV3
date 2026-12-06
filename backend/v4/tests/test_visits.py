"""Visits by link tag (visits.py): counts only, once per device per tag and kind a day, tags cleaned and capped."""
from datetime import datetime, timedelta, timezone

import pytest

from backend.v4 import db, visits


@pytest.fixture(autouse=True)
def _db(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("MP_SQLITE_PATH", str(tmp_path / "t.db"))
    db.reset_for_tests()
    visits._seen.clear()
    yield


D0 = datetime(2026, 12, 6, 15, tzinfo=timezone.utc)


def test_tags_are_cleaned_and_bad_ones_refused():
    assert visits.clean_tag(" TT ") == "tt"
    assert visits.clean_tag("qr-library_2") == "qr-library_2"
    for bad in ("", "-x", "a b", "<script>", "x" * 25, "ig?x=1"):
        assert visits.clean_tag(bad) is None
    with pytest.raises(ValueError):
        visits.record("tt", "hacked", "dev-a", now=D0)
    with pytest.raises(ValueError):
        visits.record("not a tag", "visit", "dev-a", now=D0)


def test_each_device_counts_once_per_tag_and_kind_a_day_and_summary_adds_up():
    assert visits.record("tt", "visit", "dev-a", now=D0)["counted"] is True
    assert visits.record("TT", "visit", "dev-a", now=D0)["counted"] is False      # same device, same tag, same day
    assert visits.record("tt", "visit", "dev-b", now=D0)["counted"] is True
    assert visits.record("tt", "close_call", "dev-a", now=D0)["counted"] is True  # another kind counts on its own
    assert visits.record("ig", "visit", "dev-a", now=D0)["counted"] is True       # another tag too
    assert visits.record("tt", "visit", "dev-a", now=D0 + timedelta(days=1))["counted"] is True
    visits.record("fb", "visit", "dev-c", now=D0 - timedelta(days=40))           # outside the 30 days
    s = visits.summary(now=D0 + timedelta(days=1))
    assert s["days"] == 30
    assert [t["ref"] for t in s["tags"]] == ["tt", "ig"]                           # most visits first
    assert s["tags"][0] == {"ref": "tt", "visit": 3, "account": 0, "close_call": 1, "idea": 0}
    assert s["total"] == {"visit": 4, "account": 0, "close_call": 1, "idea": 0}


def test_a_day_takes_a_limited_number_of_new_tags(monkeypatch):
    monkeypatch.setattr(visits, "MAX_TAGS", 3)
    for i, t in enumerate(("a1", "a2", "a3", "a4", "a5")):
        r = visits.record(t, "visit", f"dev-{i}", now=D0)
        assert r["counted"] is True
    tags = {t["ref"]: t["visit"] for t in visits.summary(now=D0)["tags"]}
    assert tags == {"a1": 1, "a2": 1, "a3": 1, "other": 2}
    visits.record("a2", "idea", "dev-9", now=D0)                                   # a known tag still counts as itself
    assert {t["ref"]: t["idea"] for t in visits.summary(now=D0)["tags"]}["a2"] == 1


def test_endpoint_counts_and_refuses_junk():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from backend.v4.router import router
    app = FastAPI(); app.include_router(router, prefix="/v4")
    c = TestClient(app)
    assert c.post("/v4/visit/event", json={"ref": "tt", "kind": "visit", "device_id": "d1"}).json()["counted"] is True
    assert c.post("/v4/visit/event", json={"ref": "tt", "kind": "bogus"}).status_code == 400
    assert c.post("/v4/visit/event", json={"ref": "", "kind": "visit"}).status_code == 400
    assert visits.summary()["total"]["visit"] == 1
