"""day_range: SPY's place in today's range, from the snapshot feed."""
import pytest

from backend.v4 import market


class _R:
    def __init__(self, body, code=200):
        self.body, self.status_code = body, code

    def json(self):
        return self.body


def _snap(day, last, h=740.0, l=730.0, c=731.0):
    return {"dailyBar": {"t": f"{day}T05:00:00Z", "o": 738.0, "h": h, "l": l, "c": c},
            "prevDailyBar": {"c": 737.0}, "latestTrade": {"p": last, "t": f"{day}T20:45:00Z"}}


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    market._range_cache.clear()
    monkeypatch.setattr(market, "_headers", lambda: {})
    yield
    market._range_cache.clear()


def _use(monkeypatch, body, open_now, code=200):
    monkeypatch.setattr(market, "is_open", lambda *a, **k: open_now)
    monkeypatch.setattr(market._session, "get", lambda *a, **k: _R(body, code))


def test_live_price_sets_the_position(monkeypatch):
    _use(monkeypatch, _snap(market.today().isoformat(), 731.5), True)
    out = market.day_range("spy")
    assert out["live"] and out["last"] == 731.5 and out["range_pos"] == 0.15


def test_new_low_stretches_the_range(monkeypatch):
    _use(monkeypatch, _snap(market.today().isoformat(), 729.0), True)
    out = market.day_range("SPY")
    assert out["low"] == 729.0 and out["range_pos"] == 0.0


def test_closed_market_uses_the_session_close_not_after_hours(monkeypatch):
    _use(monkeypatch, _snap("2026-12-23", 745.0), False)
    out = market.day_range("SPY")
    assert not out["live"] and out["last"] == 731.0 and out["high"] == 740.0 and out["range_pos"] == 0.1


def test_open_but_no_bar_today_is_not_live(monkeypatch):
    _use(monkeypatch, _snap("2020-01-02", 745.0), True)
    assert not market.day_range("SPY")["live"]


def test_other_symbols_and_bad_answers_are_refused(monkeypatch):
    _use(monkeypatch, {}, True, 500)
    for sym in ("NVDA", "SPY"):
        with pytest.raises(market.MarketDataError):
            market.day_range(sym)
