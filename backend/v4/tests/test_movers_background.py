"""GET /v4/movers serves a stale stored feed at once and rebuilds it on a side thread (live 2026-12-12: a rebuild
took over 60 s and the visitor who triggered it sat on "Reading today's news...")."""
from __future__ import annotations

import json
import threading
from datetime import datetime, timedelta, timezone

import pytest

from backend.v4 import db, market, movers


@pytest.fixture(autouse=True)
def env(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("MP_SQLITE_PATH", str(tmp_path / "t.db"))
    db.reset_for_tests()
    market.clear_cache()
    yield


def _store(age):
    built = (datetime.now(timezone.utc) - age).isoformat()
    cur = {"items": [{"headline": "Airlines add flights", "hunch": "People will fly more", "why": "", "summary": "",
                      "source": "x", "url": "", "created_at": "", "companies": [{"ticker": "DAL", "direction": "up", "why": "fares"}]}],
           "built_at": built, "ai": True}
    db.execute("DELETE FROM kv_cache WHERE k = ?", (movers.KEY,))
    db.execute("INSERT INTO kv_cache (k, v, created_at) VALUES (?,?,?)", (movers.KEY, json.dumps(cur), built))
    return built


def test_stale_feed_is_served_at_once_and_rebuilt_in_the_background(monkeypatch):
    monkeypatch.setattr(market, "clock", lambda: {"is_open": False})
    monkeypatch.setattr(movers, "_snapshots", lambda syms: {})
    built = _store(timedelta(hours=1))
    gate, started = threading.Event(), threading.Event()

    def slow_feed():
        started.set()
        gate.wait(5)
    monkeypatch.setattr(movers, "_refresh_in_background", slow_feed)
    monkeypatch.setattr(movers, "build", lambda client=None: pytest.fail("built while serving"))
    out = movers.feed(background=True)
    assert out["items"][0]["hunch"] == "People will fly more" and out["built_at"] == built
    assert started.wait(2)
    gate.set()


def test_fresh_or_missing_feed_keeps_the_old_behaviour(monkeypatch):
    monkeypatch.setattr(market, "clock", lambda: {"is_open": False})
    monkeypatch.setattr(movers, "_snapshots", lambda syms: {})
    monkeypatch.setattr(movers, "_refresh_in_background", lambda: pytest.fail("no background refresh when fresh"))
    _store(timedelta(minutes=1))
    assert movers.feed(background=True)["items"][0]["hunch"] == "People will fly more"
    # nothing stored: the first visitor still waits for a build (there is nothing to show instead)
    db.execute("DELETE FROM kv_cache WHERE k = ?", (movers.KEY,))
    calls = []
    monkeypatch.setattr(movers, "build", lambda client=None: calls.append(1) or {"items": [], "built_at": datetime.now(timezone.utc).isoformat(), "ai": False})
    movers.feed(background=True)
    assert calls == [1]


def test_empty_rebuild_keeps_stories_and_records_the_check(monkeypatch):
    """Claude answered but every company failed the fit checks (ai=True, no items): the stored stories stay and
    checked_at moves, so the next visit inside TTL doesn't pay for another rebuild and Claude call."""
    monkeypatch.setattr(market, "clock", lambda: {"is_open": False})
    monkeypatch.setattr(movers, "_snapshots", lambda syms: {})
    monkeypatch.setattr(movers, "_warm", lambda items: None)
    built = _store(timedelta(hours=1))
    calls = []

    def empty_build(client=None):
        calls.append(1)
        return {"items": [], "built_at": datetime.now(timezone.utc).isoformat(), "ai": True}
    monkeypatch.setattr(movers, "build", empty_build)
    out = movers.feed()
    assert out["items"][0]["hunch"] == "People will fly more" and out["built_at"] == built
    stored = movers._stored()
    assert stored["built_at"] == built and stored["checked_at"] > built
    movers.feed()
    assert calls == [1]  # the second visit is inside TTL of the recorded check: no second rebuild
