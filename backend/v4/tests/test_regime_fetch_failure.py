"""A failed S&P 500 fetch must not stick for the day (live 2026-12-12: the Brain page lost its market-mood card
because one failed SPY fetch was cached as "unknown" until midnight), and research.enrich must not store all-zero
regime features when the fetch fails."""
from __future__ import annotations

from datetime import date, timedelta

import pytest

from backend.v4 import market

D0 = date(2025, 6, 1)
DATES = [(D0 + timedelta(days=i)).isoformat() for i in range(300)]
STEADY = [100 * (1.0008 ** i) for i in range(300)]
AS_OF = D0 + timedelta(days=299)


@pytest.fixture(autouse=True)
def clean():
    market._state_cache.clear()
    market._regime_cache.clear()
    market._regime_fail_at.clear()
    yield
    market._state_cache.clear()
    market._regime_cache.clear()
    market._regime_fail_at.clear()


def _flaky(monkeypatch, state):
    def closes(sym):
        state["calls"] += 1
        if state["down"]:
            raise market.MarketDataError("bars fetch failed")
        return DATES, STEADY
    monkeypatch.setattr(market, "daily_closes", closes)


def test_failed_fetch_is_retried_not_cached_for_the_day(monkeypatch):
    state = {"down": True, "calls": 0}
    _flaky(monkeypatch, state)
    clock = {"t": 1000.0}
    import time
    monkeypatch.setattr(time, "monotonic", lambda: clock["t"])

    st = market.regime_state(AS_OF)
    assert st["regime"] == "unknown" and st["error"] == "fetch"
    # within the retry pause: no refetch (a loop over thousands of picks doesn't hammer the data feed)
    assert market.regime_state(AS_OF)["regime"] == "unknown" and state["calls"] == 1
    # data back, pause over: the real answer, not the stale "unknown"
    state["down"] = False
    clock["t"] += market.FAIL_RETRY_S + 1
    st = market.regime_state(AS_OF)
    assert st["regime"] == "trending" and "error" not in st and state["calls"] == 2
    # a good answer is cached for the day as before
    assert market.regime_state(AS_OF) is st and state["calls"] == 2


def test_short_history_is_still_cached_and_not_an_error(monkeypatch):
    state = {"down": False, "calls": 0}
    _flaky(monkeypatch, state)
    early = D0 + timedelta(days=10)                     # fewer than 63 S&P closes before it
    st = market.regime_state(early)
    assert st["regime"] == "unknown" and "error" not in st
    market.regime_state(early)
    assert state["calls"] == 1
    assert market.regime_features(early, strict=True) == {"reg_trend": 0.0, "reg_crisis": 0.0, "reg_calm": 0.0}


def test_strict_regime_features_raise_on_fetch_failure(monkeypatch):
    state = {"down": True, "calls": 0}
    _flaky(monkeypatch, state)
    # the live call path keeps going with zeros, as before
    assert market.regime_features(AS_OF) == {"reg_trend": 0.0, "reg_crisis": 0.0, "reg_calm": 0.0}
    # the enrich backfill skips the pick instead of storing zeros for good
    with pytest.raises(market.MarketDataError):
        market.regime_features(AS_OF, strict=True)


def test_regime_line_not_cached_when_a_fetch_failed(monkeypatch):
    state = {"down": True, "calls": 0}
    _flaky(monkeypatch, state)
    clock = {"t": 5000.0}
    import time
    monkeypatch.setattr(time, "monotonic", lambda: clock["t"])
    assert market.regime(AS_OF) == ""
    state["down"] = False
    clock["t"] += market.FAIL_RETRY_S + 1
    line = market.regime(AS_OF)
    assert "US stocks" in line and "over 3 months" in line
    assert market.regime(AS_OF) == line
