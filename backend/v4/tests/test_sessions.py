"""23/5 trading day (from Sun Dec 6 2026): which session a New York moment falls in, and what practice orders say."""
from datetime import datetime
from decimal import Decimal

from backend.v4 import market

NY = market.NY


def _at(y, m, d, h, mi=0):
    return datetime(y, m, d, h, mi, tzinfo=NY)


def _s(*a, **k):
    return market.session_at(_at(*a), **k)["session"]


def test_weekday_sessions():
    # Tue Dec 8 2026
    assert _s(2026, 12, 8, 2) == "overnight"
    assert _s(2026, 12, 8, 4) == "pre"
    assert _s(2026, 12, 8, 9, 29) == "pre"
    assert _s(2026, 12, 8, 9, 30) == "regular"
    assert _s(2026, 12, 8, 15, 59) == "regular"
    assert _s(2026, 12, 8, 16) == "after"
    assert _s(2026, 12, 8, 19, 59) == "after"
    assert _s(2026, 12, 8, 20, 30) == "pause"
    assert _s(2026, 12, 8, 21) == "overnight"
    assert _s(2026, 12, 8, 23, 59) == "overnight"


def test_week_runs_sunday_9pm_to_friday_8pm():
    assert _s(2026, 12, 6, 20, 59) == "closed"          # Sunday before the first session
    assert _s(2026, 12, 6, 21) == "overnight"           # Sunday 9 pm: Monday's trading date starts
    assert _s(2026, 12, 11, 19) == "after"              # Friday after-hours
    assert _s(2026, 12, 11, 20, 30) == "closed"         # no pause on Friday: the week is over
    assert _s(2026, 12, 11, 22) == "closed"             # no overnight into Saturday
    assert _s(2026, 12, 12, 2) == "closed"
    s = market.session_at(_at(2026, 12, 12, 12))
    assert s["session"] == "closed" and s["next_start"].startswith("2026-12-13T21:00")


def test_holidays_and_early_close():
    # Thu Dec 24 closes at 1 pm, Fri Dec 25 is a holiday: after-hours to 5 pm, then nothing until Sunday 9 pm
    assert _s(2026, 12, 24, 12, 59) == "regular"
    assert _s(2026, 12, 24, 13) == "after"
    assert _s(2026, 12, 24, 17) == "closed"
    assert _s(2026, 12, 24, 22) == "closed"
    s = market.session_at(_at(2026, 12, 25, 10))
    assert s["session"] == "closed" and s["next_start"].startswith("2026-12-27T21:00")
    # the evening of a holiday opens the next day's overnight session (Thanksgiving 2027 -> Fri Nov 26)
    assert _s(2027, 11, 25, 20) == "closed"
    assert _s(2027, 11, 25, 21) == "overnight"
    # pause: trading resumes at 9 pm the same evening
    assert market.session_at(_at(2026, 12, 8, 20, 15))["next_start"].startswith("2026-12-08T21:00")


def test_alpaca_clock_overrides_regular_hours():
    assert _s(2026, 12, 8, 11, regular_open=False) == "closed"   # an unscheduled closure
    assert _s(2026, 12, 8, 11, regular_open=True) == "regular"
    assert _s(2026, 12, 8, 22, regular_open=False) == "overnight"


def test_queued_order_says_why_it_waits(tmp_path, monkeypatch):
    import pytest
    pytest.importorskip("yfinance")
    monkeypatch.setenv("MP_DATA_DIR", str(tmp_path))
    import backend.paper_trading as pt
    eng = pt.PaperTradingEngine(db_path=str(tmp_path / "s.db"))
    monkeypatch.setattr(eng, "_get_real_market_price", lambda t: Decimal("100"))
    monkeypatch.setattr(pt, "_clock", lambda: {"is_open": False, "next_open": "2026-12-08T09:30:00-05:00"})
    monkeypatch.setattr(pt, "_session", lambda clk: market.session_at(_at(2026, 12, 7, 23), regular_open=False))
    monkeypatch.setattr(pt, "_open_after", lambda t, after: None)
    r = eng.execute_paper_trade("u1", {"ticker": "WSO", "type": "Buy Stock", "asset_class": "equity",
                                       "trade_legs": [{"action": "Buy", "ticker": "WSO"}], "investment_amount": 1000}, "x")
    assert r["status"] == "queued"
    assert r["message"].startswith("It's the overnight session (9 pm–4 am ET)") and "wait for the regular open" in r["message"]
    assert "Tuesday 9:30am ET" in r["message"]
    m = eng.get_portfolio("u1")["market"]
    assert m["session"] == "overnight" and m["session_label"].startswith("Overnight") and m["trades_again_text"] is None
    monkeypatch.setattr(pt, "_session", lambda clk: market.session_at(_at(2026, 12, 12, 12), regular_open=False))
    m = eng.get_portfolio("u1")["market"]
    assert m["session"] == "closed" and m["trades_again_text"] == "Sunday 9:00pm ET"


def test_close_call_date_notes_only_for_holidays_and_early_closes():
    """Close Call used to say 'Thursday: the market is closed that Friday' under every Thursday, but the big stocks list
    Thursday dailies in ordinary weeks. Only a holiday the next weekday, or an early close, earns a note."""
    from datetime import date
    from backend.v4 import yesno
    assert yesno.date_note(date(2026, 12, 10)) is None            # an ordinary Thursday daily
    assert yesno.date_note(date(2026, 12, 11)) is None            # an ordinary Friday
    xmas_eve = yesno.date_note(date(2026, 12, 24))                # Fri Dec 25 closed AND a 1 pm close
    assert "closed Fri Dec 25" in xmas_eve and "1 pm" in xmas_eve
    nye = yesno.date_note(date(2026, 12, 31))                     # Jan 1 closed, normal 4 pm close
    assert "closed Fri Jan 1" in nye and "1 pm" not in nye
    assert "1 pm" in yesno.date_note(date(2026, 11, 27))          # day after Thanksgiving: early close only
    assert "closed" not in yesno.date_note(date(2026, 11, 27))
    assert yesno.date_note(date(2026, 11, 25)) is None            # Wed before Thanksgiving: the weekly stays Friday
