"""The market clock used when Alpaca's can't be reached knows NYSE holidays and 1 pm early closes (2026-12-25)."""
from datetime import datetime
from zoneinfo import ZoneInfo

from backend.v4 import market

NY = ZoneInfo("America/New_York")


def _at(y, m, d, h, mi=0):
    return market._fallback_clock(datetime(y, m, d, h, mi, tzinfo=NY))


def test_christmas_day_is_closed_and_next_open_is_monday():
    c = _at(2026, 12, 25, 12, 30)                       # Fri Dec 25 2026, midday
    assert c["is_open"] is False
    assert c["next_open"].startswith("2026-12-28T09:30")


def test_early_close_ends_at_1pm():
    assert _at(2026, 12, 24, 12, 59)["is_open"] is True
    assert _at(2026, 12, 24, 13, 30)["is_open"] is False
    assert _at(2026, 12, 24, 13, 30)["next_open"].startswith("2026-12-28T09:30")   # skips Christmas and the weekend


def test_ordinary_days_unchanged():
    assert _at(2026, 12, 22, 10, 0)["is_open"] is True
    assert _at(2026, 12, 22, 16, 0)["is_open"] is False
    assert _at(2026, 12, 22, 8, 0)["next_open"].startswith("2026-12-22T09:30")
    assert _at(2026, 12, 31, 17, 0)["next_open"].startswith("2027-01-04T09:30")   # New Year's Day is a holiday
