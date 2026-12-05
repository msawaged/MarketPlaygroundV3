"""Monthly expirations move to Thursday when US exchanges are closed on the third Friday."""
from datetime import date

from backend.v4 import strategy


def test_easter_dates():
    assert strategy._easter(2025) == date(2025, 4, 20)
    assert strategy._easter(2027) == date(2027, 3, 28)
    assert strategy._easter(2028) == date(2028, 4, 16)


def test_juneteenth_observed_friday_2027():
    # NYSE 2027 calendar: Juneteenth observed Fri Jun 18, which is June's third Friday.
    assert strategy.third_friday(2027, 6) == date(2027, 6, 17)


def test_good_friday_on_third_friday_2025():
    # Good Friday Apr 18, 2025 was April's third Friday; April 2025 options expired Thu Apr 17.
    assert strategy.third_friday(2025, 4) == date(2025, 4, 17)


def test_juneteenth_2026_on_third_friday():
    assert strategy.third_friday(2026, 6) == date(2026, 6, 18)


def test_ordinary_months_unchanged():
    for (y, m), d in {(2026, 12): 18, (2027, 1): 15, (2027, 3): 19, (2027, 4): 16, (2028, 6): 16,
                      (2028, 4): 21, (2027, 11): 19}.items():
        assert strategy.third_friday(y, m) == date(y, m, d)


def test_pick_expiry_lands_on_the_real_june_2027_expiry():
    exp = strategy.pick_expiry(date(2026, 12, 18), 180)  # target Jun 16, 2027
    assert exp == date(2027, 6, 17)
    t = strategy.build_trade("Bull Call Spread", "NVDA", 185.0, 0.3, date(2026, 12, 18), 180)
    assert {l["expiration"] for l in t["trade_legs"]} == {"2027-06-17"}
