"""Risk-neutral chances on option cards (strategy.expiry_odds): a gain at expiry, the full max gain, the full max loss."""
import math
from datetime import date

from backend.v4 import strategy
from backend.v4.strategy import RISK_FREE, _ncdf, bs_price, chance_above, expiry_odds, _smile

AS_OF = date(2026, 12, 4)


def _d2(spot, k, t, vol):
    sq = vol * math.sqrt(t)
    return (math.log(spot / k) + (RISK_FREE + 0.5 * vol * vol) * t) / sq - sq


def test_long_call_gain_is_chance_above_breakeven():
    tr = strategy.build_trade("Long Call", "XYZ", 100.0, 0.3, AS_OF, 60)
    o = expiry_odds(tr, 100.0, AS_OF)
    leg = tr["trade_legs"][0]
    t = o["days"] / 365.0
    be = leg["strike_price"] + leg["est_premium"]
    assert abs(o["gain"] - round(100 * _ncdf(_d2(100.0, be, t, 0.3)), 1)) <= 0.1
    # loses the whole premium whenever it ends at or below the strike
    assert abs(o["full_loss"] - round(100 * (1 - _ncdf(_d2(100.0, leg["strike_price"], t, 0.3))), 1)) <= 0.1
    assert o["full_gain"] is None  # unlimited
    assert o["skew"] is False


def test_bull_call_spread_regions_add_up():
    tr = strategy.build_trade("Bull Call Spread", "XYZ", 100.0, 0.35, AS_OF, 60)
    o = expiry_odds(tr, 100.0, AS_OF)
    assert 0 < o["full_gain"] < o["gain"] < 100
    assert 0 < o["full_loss"] < 100
    assert o["gain"] + o["full_loss"] <= 100.0 + 1e-9  # the in-between stretch below breakeven is a partial loss
    lo, hi = sorted(l["strike_price"] for l in tr["trade_legs"])
    t = o["days"] / 365.0
    assert abs(o["full_gain"] - round(100 * _ncdf(_d2(100.0, hi, t, 0.35)), 1)) <= 0.1


def test_iron_condor_gain_is_between_breakevens():
    tr = strategy.build_trade("Iron Condor", "XYZ", 100.0, 0.3, AS_OF, 45)
    o = expiry_odds(tr, 100.0, AS_OF)
    b1, b2 = (float(x) for x in tr["break_even"].split(" / "))
    t = o["days"] / 365.0
    want = _ncdf(_d2(100.0, b1, t, 0.3)) - _ncdf(_d2(100.0, b2, t, 0.3))
    assert abs(o["gain"] - round(100 * want, 1)) <= 0.1
    assert o["full_gain"] < o["gain"]


def test_skewed_chances_reproduce_the_spread_price():
    """With each strike at its own vol, e^(-rT) x the chance of ending above x, summed from K1 to K2, is the call
    spread's price at those vols: the chances are the ones the card's own prices imply."""
    k1, k2, v1, v2, spot, t = 95.0, 110.0, 0.34, 0.28, 100.0, 0.25
    at = _smile([(k1, v1), (k2, v2)])
    n = 3000
    h = (k2 - k1) / n
    integral = sum(chance_above(spot, k1 + (i + 0.5) * h, t, at) for i in range(n)) * h
    price = bs_price(spot, k1, t, v1, "call") - bs_price(spot, k2, t, v2, "call")
    assert abs(math.exp(-RISK_FREE * t) * integral - price) < 1e-3
    # skew (vol falling with strike) lifts the chance above a strike over one vol's N(d2)
    assert chance_above(spot, 100.0, t, at) > _ncdf(_d2(spot, 100.0, t, at(100.0)[0]))


def test_implied_strike_card_uses_leg_vols():
    tr = strategy.build_trade("Bear Put Spread", "XYZ", 100.0, 0.3, AS_OF, 60)
    tr = strategy.price_at_strike_vols(tr, 100.0, AS_OF, lambda kind, k, exp: (exp, k, 0.30 + (100.0 - k) * 0.004))
    assert tr["vol_source"] == "implied_strike"
    o = expiry_odds(tr, 100.0, AS_OF)
    assert o["skew"] is True and len(o["vols"]) == 2
    assert 0 < o["full_gain"] <= o["gain"] < 100 and 0 < o["full_loss"] < 100


def test_shares_and_mixed_expiries_have_none():
    assert expiry_odds(strategy.build_trade("Buy Stock", "XYZ", 100.0, 0.3, AS_OF, 60), 100.0, AS_OF) is None
    tr = strategy.build_trade("Bull Call Spread", "XYZ", 100.0, 0.3, AS_OF, 60)
    legs = [dict(l) for l in tr["trade_legs"]]
    legs[1]["expiration"] = "2027-06-18"
    assert expiry_odds(dict(tr, trade_legs=legs), 100.0, AS_OF) is None


def test_protective_put_full_loss_below_strike():
    tr = strategy.build_trade("Protective Put", "XYZ", 100.0, 0.3, AS_OF, 60)
    o = expiry_odds(tr, 100.0, AS_OF)
    put = next(l for l in tr["trade_legs"] if l.get("instrument") == "option")
    t = o["days"] / 365.0
    assert abs(o["full_loss"] - round(100 * (1 - _ncdf(_d2(100.0, put["strike_price"], t, 0.3))), 1)) <= 0.1
    assert o["full_gain"] is None
