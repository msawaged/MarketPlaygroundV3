"""'Where the gain came from' on an open practice options trade (practice_options.pnl_explain): the gain since the
open split into time, the stock's move, volatility and dividends must add up to the gain the Portfolio shows, and
each step must move the way the trade's Greeks say."""
from datetime import date, timedelta

from backend.v4 import strategy
from backend.v4.practice_options import pnl_explain, unit_value

OPEN = date(2026, 11, 16)
ON = date(2026, 12, 14)


def _legs(name, spot=100.0, vol=0.30, per_strike=False):
    legs = strategy.build_trade(name, "XYZ", spot, vol, OPEN, 90)["trade_legs"]
    if per_strike:  # each strike at its own vol, as a trade opened from a per-strike card
        legs = [dict(l, vol=vol + (0.02 if i % 2 else -0.01)) if l["instrument"] == "option" else l
                for i, l in enumerate(legs)]
    return legs


def _gain(legs, marked, entry, spot, vol, n, sdiv=0.0):
    """The Portfolio's gain: (unit_value at the marks + dividends on shares - entry) x contracts, rounded as shown."""
    return round((unit_value(marked, spot, vol, on=ON) + sdiv - entry) * n, 2)


def test_parts_add_up_to_the_shown_gain():
    for name in ("Bull Call Spread", "Bear Put Spread", "Iron Condor", "Long Call", "Long Put", "Covered Call"):
        for per_strike in (False, True):
            legs = _legs(name, per_strike=per_strike)
            entry = unit_value(legs, 100.0, 0.30, on=OPEN)
            marked = [dict(l, vol=(l.get("vol") or 0.30) + 0.03) if l["instrument"] == "option" else l for l in legs] \
                if per_strike else legs
            for spot in (88.0, 100.0, 107.5):
                n = 3
                sdiv = 0.82 if name == "Covered Call" else 0.0
                e = pnl_explain(legs, marked, entry, 100.0, spot, 0.30, OPEN, ON, n, sdiv)
                assert e is not None
                parts = e["time"] + e["stock"] + e["vol"] + e["dividends"] + e["rest"]
                assert abs(parts - e["total"]) < 0.005, (name, spot, e)
                assert e["total"] == _gain(legs, marked, entry, spot, 0.30, n, sdiv), (name, spot, e)
                # entry is the model at the open, so nothing is left over beyond cents
                assert abs(e["rest"]) < 0.01, (name, spot, e)
                assert e["days"] == (ON - OPEN).days
                if not per_strike:
                    assert e["vol"] == 0.0  # marked at the opening vols: no volatility part
                assert e["dividends"] == round(sdiv * n, 2)


def test_steps_move_the_way_the_greeks_say():
    legs = _legs("Long Call")
    entry = unit_value(legs, 100.0, 0.30, on=OPEN)
    e = pnl_explain(legs, legs, entry, 100.0, 110.0, 0.30, OPEN, ON, 1)
    assert e["time"] < 0 < e["stock"]  # a long call loses to time, gains when the stock rises
    up = [dict(l, vol=0.35) for l in legs]
    assert pnl_explain(legs, up, entry, 100.0, 110.0, 0.30, OPEN, ON, 1)["vol"] > 0  # long vega
    # one day, small move: the stock step ~ delta x move, the time step ~ theta (Greeks of the trade at the open)
    g = strategy.position_greeks(legs, 100.0, 0.30, OPEN)
    e1 = pnl_explain(legs, legs, entry, 100.0, 100.5, 0.30, OPEN, OPEN + timedelta(days=1), 1)
    assert abs(e1["stock"] - g["delta"] * 0.5) <= 0.5 + 0.05 * abs(g["delta"] * 0.5), (e1, g)
    assert abs(e1["time"] - g["theta"]) <= 1.0 + 0.1 * abs(g["theta"]), (e1, g)
    # a short spread earns time
    cs = _legs("Iron Condor")
    ce = unit_value(cs, 100.0, 0.30, on=OPEN)
    assert pnl_explain(cs, cs, ce, 100.0, 100.0, 0.30, OPEN, ON, 1)["time"] > 0


def test_none_without_an_opening_price_or_day():
    legs = _legs("Long Call")
    entry = unit_value(legs, 100.0, 0.30, on=OPEN)
    assert pnl_explain(legs, legs, entry, None, 105.0, 0.30, OPEN, ON, 1) is None
    assert pnl_explain(legs, legs, entry, 100.0, 105.0, 0.30, None, ON, 1) is None
    assert pnl_explain(legs, legs, entry, 100.0, 105.0, 0.30, ON + timedelta(days=1), ON, 1) is None


def test_opened_today_has_no_time_part():
    legs = _legs("Bull Call Spread")
    entry = unit_value(legs, 100.0, 0.30, on=ON)
    e = pnl_explain(legs, legs, entry, 100.0, 102.0, 0.30, ON, ON, 2)
    assert e["time"] == 0.0 and e["days"] == 0 and e["stock"] > 0
