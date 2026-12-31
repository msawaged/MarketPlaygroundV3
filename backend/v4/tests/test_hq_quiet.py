"""Agent HQ: an agent is flagged quiet only when its last report is well past its own schedule."""
from datetime import datetime, timezone

from backend.v4 import hq

NOW = datetime(2026, 12, 31, 21, 0, tzinfo=timezone.utc)          # a Thursday, 2 pm Denver
HOURLY = "CRON_TZ=America/Denver 4 * * * *"
EVERY3 = "CRON_TZ=America/Denver 51 0-23/3 * * *"
WEEKDAYS = "CRON_TZ=America/Denver 47 7 * * 1-5"
WEEKLY = "CRON_TZ=America/Denver 23 18 * * 0"


def test_longest_gap():
    assert hq.longest_gap_h(HOURLY, NOW) == 1.0
    assert hq.longest_gap_h(EVERY3, NOW) == 3.0
    assert hq.longest_gap_h(WEEKDAYS, NOW) == 72.0        # Friday to Monday
    assert hq.longest_gap_h(WEEKLY, NOW) == 168.0
    assert hq.longest_gap_h(None, NOW) is None
    assert hq.longest_gap_h("not a cron", NOW) is None


def test_quiet_only_past_schedule():
    # hourly: fine at 7 h, quiet at 9 h (2 x 1 h + 6 h slack)
    assert hq.quiet_h(HOURLY, "2026-12-31T14:00:00Z", NOW) is None
    assert hq.quiet_h(HOURLY, "2026-12-31T12:00:00Z", NOW) == 9.0
    # every 3 h: quiet after 12 h
    assert hq.quiet_h(EVERY3, "2026-12-31T10:00:00Z", NOW) is None
    assert hq.quiet_h(EVERY3, "2026-12-31T00:05:00Z", NOW) == 20.9
    # weekdays: a Friday report isn't quiet on Monday; 16 days is
    monday = datetime(2027, 1, 4, 16, 0, tzinfo=timezone.utc)
    assert hq.quiet_h(WEEKDAYS, "2027-01-01T15:00:00Z", monday) is None
    assert hq.quiet_h(WEEKDAYS, "2026-12-15T15:00:00Z", NOW) == 390.0
    # weekly: 3 days is normal
    assert hq.quiet_h(WEEKLY, "2026-12-28T01:35:00Z", NOW) is None


def test_quiet_edge_cases():
    assert hq.quiet_h(None, "2026-11-13T23:40:00Z", NOW) is None          # the build chat has no schedule
    assert hq.quiet_h(HOURLY, None, NOW) is None                           # never checked in: page says "not yet"
    assert hq.quiet_h(HOURLY, "garbage", NOW) is None
    assert hq.quiet_h(HOURLY, "2026-12-31T00:00:00", NOW) == 21.0         # no zone: read as UTC
