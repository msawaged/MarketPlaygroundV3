"""Option prices allow for the stock's cash dividends (2026-12-11): escrowed-dividend Black-Scholes on idea cards and
new practice trades; older practice trades, research grading and Close Call keep no dividends."""
import math
from datetime import date

import pytest

from backend.v4 import practice_options as po
from backend.v4 import strategy

AS_OF = date(2026, 12, 4)
# AAPL-like: $0.27 every ~91 days, last ex-date Nov 10 -> next projected about Feb 9
DIVS = [{"ex_date": date(2025, 11, 10), "rate": 0.26, "special": False},
        {"ex_date": date(2026, 2, 9), "rate": 0.26, "special": False},
        {"ex_date": date(2026, 5, 11), "rate": 0.26, "special": False},
        {"ex_date": date(2026, 8, 11), "rate": 0.26, "special": False},
        {"ex_date": date(2026, 11, 10), "rate": 0.27, "special": False}]
BIG = [{"ex_date": date(2026, m, 3), "rate": 2.0, "special": False} for m in (3, 6, 9, 12)]  # $8/yr on a $100 stock


def test_escrowed_dividend_prices_and_parity():
    s, k, t, v = 100.0, 100.0, 0.5, 0.3
    d = strategy.div_pv([{"ex_date": "2027-02-01", "rate": 1.5}], AS_OF, date(2027, 6, 4))
    assert abs(d - 1.5 * math.exp(-strategy.RISK_FREE * 59 / 365)) < 1e-12
    assert strategy.div_pv([{"ex_date": "2027-02-01", "rate": 1.5}], AS_OF, date(2027, 1, 15)) == 0.0  # after expiry
    assert strategy.div_pv([{"ex_date": "2026-12-04", "rate": 1.5}], AS_OF, date(2027, 6, 4)) == 0.0  # already ex
    c0, p0 = strategy.bs_price(s, k, t, v, "call"), strategy.bs_price(s, k, t, v, "put")
    c1, p1 = strategy.bs_price(s, k, t, v, "call", d), strategy.bs_price(s, k, t, v, "put", d)
    assert c1 < c0 and p1 > p0
    assert strategy.bs_price(s, k, t, v, "call", 0.0) == c0  # no dividends: exactly as before
    # put-call parity with dividends: C - P = S - PV(div) - K e^(-rT)
    assert abs((c1 - p1) - (s - d - k * math.exp(-strategy.RISK_FREE * t))) < 1e-9


def test_american_call_never_below_exercising_before_a_big_dividend():
    # deep in the money, $20 dividend next week: the European value is below S - K, the American one isn't
    s, k, t, v, d = 150.0, 80.0, 0.25, 0.2, 20.0
    assert strategy.bs_price(s, k, t, v, "call", d) < s - k
    assert strategy.option_value(s, k, t, v, "call", d) == s - k
    assert strategy.call_floored(s, k, t, v, d) and not strategy.call_floored(s, k, t, v, 0.0)
    g = strategy.position_greeks([{"instrument": "option", "action": "Buy", "option_type": "Call", "strike_price": k,
                                   "expiration": "2027-03-05", "quantity": 1,
                                   "divs": [{"ex_date": "2026-12-11", "rate": d}]}], s, v, AS_OF)
    assert g["delta"] == 100.0 and g["gamma"] == 0 and g["vega"] == 0


def test_card_is_priced_with_its_dividends_and_says_what_leaving_them_out_changes():
    call = strategy.build_trade("Long Call", "AAPL", 280.0, 0.28, AS_OF, 90)
    put = strategy.build_trade("Long Put", "AAPL", 280.0, 0.28, AS_OF, 90)
    c = strategy.price_with_dividends(call, "AAPL", 280.0, AS_OF, DIVS)
    p = strategy.price_with_dividends(put, "AAPL", 280.0, AS_OF, DIVS)
    leg = c["trade_legs"][0]
    assert leg["divs"] == [{"ex_date": "2027-02-09", "rate": 0.27}]  # projected one gap after Nov 10
    assert c["net_cost"] < call["net_cost"] and p["net_cost"] > put["net_cost"]
    exp = date.fromisoformat(leg["expiration"])
    want = strategy.option_value(280.0, leg["strike_price"], (exp - AS_OF).days / 365, 0.28, "call",
                                 0.27 * math.exp(-strategy.RISK_FREE * (date(2027, 2, 9) - AS_OF).days / 365))
    assert leg["est_premium"] == round(want, 2)
    assert c["max_loss"] == round(c["net_cost"] * 100, 2) and c["no_div"]["net_cost"] == call["net_cost"]
    note = c["exercise"][1]
    diff = round((call["net_cost"] - c["net_cost"]) * 100)
    assert "allow for it" in note and f"would cost about ${diff:,} more a contract" in note and "about Feb 9" in note
    assert "would cost about $" in p["exercise"][1] and "less a contract." in p["exercise"][1]
    assert strategy.GENERIC_DIVIDEND not in c["exercise"][0] and "shares are paid" not in note
    cc = strategy.price_with_dividends(strategy.build_trade("Covered Call", "XYZ", 100.0, 0.3, AS_OF, 120),
                                       "XYZ", 100.0, AS_OF, BIG)
    assert "The trade's shares are paid the dividend on top." in cc["exercise"][1] and "bring in about $" in cc["exercise"][1] and "more a contract." in cc["exercise"][1]
    # Greeks and odds read the same dividends
    assert c["greeks"]["delta"] < call["greeks"]["delta"]
    sp = strategy.build_trade("Bull Call Spread", "XYZ", 100.0, 0.3, AS_OF, 180)
    spd = strategy.price_with_dividends(sp, "XYZ", 100.0, AS_OF, BIG)
    # the chance of ending above the top strike: lower when $6 of dividends come out of the price first
    assert strategy.expiry_odds(spd, 100.0, AS_OF)["full_gain"] < strategy.expiry_odds(sp, 100.0, AS_OF)["full_gain"] - 3


def test_card_without_dividends_due_keeps_its_prices():
    short = strategy.build_trade("Long Call", "AAPL", 280.0, 0.28, AS_OF, 30)  # expires before the Feb ex-date
    out = strategy.price_with_dividends(short, "AAPL", 280.0, AS_OF, DIVS)
    assert out["net_cost"] == short["net_cost"] and "doesn't change them" in out["exercise"][1]
    assert not out.get("div_priced") and "divs" not in out["trade_legs"][0]
    assert strategy.price_with_dividends(short, "AAPL", 280.0, AS_OF, None) == short  # no data: as before
    assert "hasn't paid" in strategy.price_with_dividends(short, "TSLA", 280.0, AS_OF, [])["exercise"][1]


def test_practice_legs_price_like_the_card_and_old_trades_dont_move():
    card = strategy.price_with_dividends(strategy.build_trade("Bull Call Spread", "XYZ", 100.0, 0.3, AS_OF, 180),
                                         "XYZ", 100.0, AS_OF, BIG)
    raw = [{k: v for k, v in l.items() if k not in ("divs", "est_premium")} for l in card["trade_legs"]]
    legs = po.with_divs(raw, BIG, AS_OF)
    assert [l["divs"] for l in legs] == [l["divs"] for l in card["trade_legs"]]
    unit = po.unit_value(legs, 100.0, 0.3, on=AS_OF)
    assert abs(unit - card["net_cost"] * 100) < 0.011  # opens at the card's debit
    old = po.unit_value(raw, 100.0, 0.3, on=AS_OF)  # a trade opened before this change: no dividends, as before
    assert abs(old - strategy.build_trade("Bull Call Spread", "XYZ", 100.0, 0.3, AS_OF, 180)["net_cost"] * 100) < 0.011
    # after an ex-date the paid dividend no longer counts; the stock's drop is what the price expected
    first = date.fromisoformat(legs[0]["divs"][0]["ex_date"])
    before = po.unit_value(legs, 100.0, 0.3, on=first.replace(day=first.day - 1))
    after = po.unit_value(legs, 98.0, 0.3, on=first)  # the stock drops by the $2 dividend: little changes
    assert abs(after - before) < 15
    assert po.with_divs(raw, None, AS_OF) == raw
    # deltas agree with the prices
    h = 0.5
    num = (po.unit_value(legs, 100.0 + h, 0.3, on=AS_OF) - po.unit_value(legs, 100.0 - h, 0.3, on=AS_OF)) / (2 * h)
    assert abs(num - po.unit_delta(legs, 100.0, 0.3, on=AS_OF)) < 1  # shares it acts like


def test_shares_inside_an_options_trade_are_paid_their_dividends():
    legs = po.with_divs([{"action": "Buy", "instrument": "stock", "quantity": 100},
                         {"action": "Sell", "instrument": "option", "option_type": "Call", "strike_price": 105,
                          "expiration": "2027-06-18", "quantity": 1}], BIG, date(2026, 12, 1))
    assert legs[0]["div_from"] == "2026-12-01"
    paid = [{"ex_date": date(2026, 12, 3), "rate": 2.0}, {"ex_date": date(2026, 11, 3), "rate": 2.0}]
    assert po.stock_dividends(legs, paid, date(2026, 12, 10)) == 200.0  # only the one after it opened
    assert po.stock_dividends(legs, paid, date(2026, 12, 2)) == 0.0
    short = [dict(legs[0], action="Sell")]
    assert po.stock_dividends(short, paid, date(2026, 12, 10)) == -200.0
    assert po.stock_dividends([{"action": "Buy", "instrument": "stock", "quantity": 100}], paid, date(2026, 12, 10)) == 0.0


def test_split_scales_the_dividends_a_leg_expects():
    legs = [{"action": "Buy", "instrument": "option", "option_type": "Call", "strike_price": 100, "quantity": 1,
             "expiration": "2027-06-18", "divs": [{"ex_date": "2027-02-01", "rate": 1.0}]}]
    out = po.apply_split(legs, 1, 500.0, 500.0, 2.0)
    assert out["legs"][0]["divs"][0]["rate"] == 0.5 and out["legs"][0]["strike_price"] == 50.0


def test_credit_trade_note_says_what_they_collect_not_worth_more():
    # Polish 2026-12-11: a sold put said "Leaving it out would make each contract worth about $37 more" right after
    # "puts cost more" (without the dividend the put is worth less, so they'd collect less).
    csp = strategy.build_trade("Cash-Secured Put", "XYZ", 100.0, 0.3, AS_OF, 120)
    t = strategy.price_with_dividends(csp, "XYZ", 100.0, AS_OF, BIG)
    assert t["net_cost"] < 0 and t["no_div"]["net_cost"] > t["net_cost"]  # a credit, smaller without the dividend
    diff = round((t["no_div"]["net_cost"] - t["net_cost"]) * 100)
    note = next(e for e in t["exercise"] if "allow for" in e)
    assert f"this trade would bring in about ${diff:,} less a contract." in note and "worth about" not in note
