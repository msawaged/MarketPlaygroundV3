"""A real-time pick's SPY price is taken at the stock's own moment: a thin stock whose latest trade is from an earlier
session than SPY's gets SPY's official close of that session (engine._spy_same_moment, market.last_trade_day)."""
from datetime import date

from backend.v4 import engine, market


def _set(monkeypatch, trades, closes=None, boom=False):
    monkeypatch.setattr(market, "_trade_at", dict(trades))
    calls = []

    def fake_close(sym, d):
        calls.append((sym, d))
        if boom:
            raise market.MarketDataError("down")
        return (closes or {}).get(d.isoformat())
    monkeypatch.setattr(market, "session_close_on", lambda s, d: fake_close(s, d))
    return calls


def test_last_trade_day_reads_new_york_date(monkeypatch):
    monkeypatch.setattr(market, "_trade_at", {
        "SPY": "2026-11-23T17:16:40.123456789Z",   # 12:16 PM New York
        "LATE": "2026-11-21T03:30:00Z",            # 10:30 PM Friday Nov 20 in New York
        "HIST": "2026-11-20",                      # fell back to the daily history
        "BAD": "not a time"})
    assert market.last_trade_day("spy") == "2026-11-23"
    assert market.last_trade_day("LATE") == "2026-11-20"
    assert market.last_trade_day("HIST") == "2026-11-20"
    assert market.last_trade_day("BAD") is None
    assert market.last_trade_day("NONE") is None


def test_stale_stock_gets_spy_close_of_its_own_day(monkeypatch):
    # BETZ, Mon Nov 23 2026 at noon: last traded Friday; SPY live, up ~4% since Friday's 693.89 close
    calls = _set(monkeypatch, {"SPY": "2026-11-23T17:16:40Z", "BETZ": "2026-11-20T20:59:00Z"},
                 {"2026-11-20": ("2026-11-20", 693.89)})
    assert engine._spy_same_moment("BETZ", 723.81, "2026-11-23") == 693.89
    assert calls == [("SPY", date(2026, 11, 20))]


def test_fresh_stock_keeps_live_spy(monkeypatch):
    calls = _set(monkeypatch, {"SPY": "2026-11-23T17:16:40Z", "NVDA": "2026-11-23T17:16:39Z"})
    assert engine._spy_same_moment("NVDA", 723.81, "2026-11-23") == 723.81
    # before the open both last traded Friday: same moment, nothing changes
    _set(monkeypatch, {"SPY": "2026-11-21T00:59:00Z", "BETZ": "2026-11-20T20:59:00Z"})
    assert engine._spy_same_moment("BETZ", 693.89, "2026-11-20") == 693.89
    assert calls == []


def test_unknown_or_failing_data_keeps_spy_entry(monkeypatch):
    _set(monkeypatch, {"SPY": "2026-11-23T17:16:40Z"})
    assert engine._spy_same_moment("XYZ", 723.81, "2026-11-23") == 723.81      # no trade time for the stock
    _set(monkeypatch, {"BETZ": "2026-11-20T20:59:00Z"}, boom=True)
    assert engine._spy_same_moment("BETZ", 723.81, "2026-11-23") == 723.81     # bars fetch fails
    _set(monkeypatch, {"BETZ": "2026-11-21"}, {"2026-11-21": ("2026-11-20", 693.89)})
    assert engine._spy_same_moment("BETZ", 723.81, "2026-11-23") == 723.81     # no session that day
    assert engine._spy_same_moment("BETZ", None, "2026-11-23") is None         # practice call: no SPY entry
    assert engine._spy_same_moment("BETZ", 723.81, None) == 723.81
