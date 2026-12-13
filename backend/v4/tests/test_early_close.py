"""1 pm early-close days (Dec 24): every sentence that states the hours says 1 pm that day, not 4 pm (2026-12-13)."""
import re
from datetime import date, datetime
from pathlib import Path

from backend.v4 import market, yesno

NY = market.NY


def test_regular_hours_text():
    assert market.regular_hours_text(date(2026, 12, 24)) == "9:30 am–1 pm ET today, an early close"
    assert market.regular_hours_text(date(2026, 11, 27)).startswith("9:30 am–1 pm ET")
    assert market.regular_hours_text(date(2026, 12, 18)) == "9:30 am–4 pm ET"


def test_session_labels_on_an_early_close_day():
    reg = market.session_at(datetime(2026, 12, 24, 11, 0, tzinfo=NY))
    assert reg["session"] == "regular" and "1 pm" in reg["label"] and "4 pm" not in reg["label"]
    aft = market.session_at(datetime(2026, 12, 24, 14, 0, tzinfo=NY))
    assert aft["session"] == "after" and "1–5 pm" in aft["label"]
    assert "1–5 pm" in market.wait_reason("after", date(2026, 12, 24))
    # an ordinary day keeps the usual labels
    assert market.session_at(datetime(2026, 12, 18, 11, 0, tzinfo=NY))["label"] == "Regular hours (9:30 am–4 pm ET)"
    assert "4–8 pm" in market.wait_reason("after", date(2026, 12, 18))


def test_close_call_real_notes_on_an_early_close_expiry():
    notes = yesno.real_trade_notes("SPY", 675, 680, date(2026, 12, 24))
    pin = notes[4]
    assert "4 pm" not in pin and "1 pm early close on Thu Dec 24" in pin
    assert "before the close on Thu Dec 24 (1 pm ET)" in pin
    # an ordinary Friday is unchanged
    assert "after the 4 pm close" in yesno.real_trade_notes("SPY", 675, 680, date(2026, 12, 18))[4]


def test_frontend_keeps_the_same_early_closes():
    js = (Path(__file__).resolve().parents[3] / "frontend" / "src" / "lib" / "marketHours.js").read_text("utf-8")
    m = re.search(r"EARLY_CLOSE\s*=\s*\[([^\]]*)\]", js)
    assert m, "EARLY_CLOSE list not found in marketHours.js"
    assert set(re.findall(r"'(\d{4}-\d{2}-\d{2})'", m.group(1))) == market.NYSE_EARLY_CLOSE
