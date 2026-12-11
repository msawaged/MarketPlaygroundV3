"""Close Call odds allow for dividends due before the question settles (2026-12-11, Builder).

The share price drops by a dividend on its ex-date, and listed option prices know it. Close Call read every put and
call at the full share price with no dividends, so on a payer the puts' implied vols came out above the calls' at the
same strike and the smile (puts below the price, calls above) got a false downward step at the money that it read as
skew: odds too high. The one-vol fallback missed the drop outright. Now the quotes are read at the price less the
dividends (escrowed-dividend model, as idea cards price), and YES / NO are priced and marked the same way."""
import math
from datetime import date

import pytest

from backend.v4 import practice_options as po
from backend.v4 import yesno
from backend.v4.strategy import RISK_FREE, bs_price


def _chain(spot, pv, years, vol, strikes, w=0.02):
    """Listed quotes as a market that knows the dividend sets them: escrowed-dividend Black-Scholes mids."""
    out = []
    for k in strikes:
        for kind in ("call", "put"):
            p = bs_price(spot, k, years, vol(k), kind, pv)
            out.append({"type": kind, "strike": float(k), "bid": round(max(0.0, p - w), 2), "ask": round(p + w, 2),
                        "iv": None})
    return out


def _truth(spot, pv, level, years, vol, h=0.01):
    """The quotes' own chance of a close above the line: -dC/dK, undiscounted."""
    c = lambda k: bs_price(spot, k, years, vol(k), "call", pv)
    return -(c(level + h) - c(level - h)) / (2 * h) * math.exp(RISK_FREE * years)


JPM = dict(spot=300.0, pv=1.50, years=30 / 365, vol=lambda k: 0.25 - 0.0007 * (k - 300.0))
STRIKES = [round(240 + 2.5 * i, 2) for i in range(49)]


def test_smile_read_at_the_full_price_overstates_the_odds_on_a_payer():
    ch = _chain(JPM["spot"], JPM["pv"], JPM["years"], JPM["vol"], STRIKES)
    for level in (295.0, 300.0, 305.0):
        truth = _truth(JPM["spot"], JPM["pv"], level, JPM["years"], JPM["vol"])
        old = yesno.skew_odds(ch, JPM["spot"], level, JPM["years"])["p"]
        new = yesno.skew_odds(ch, JPM["spot"] - JPM["pv"], level, JPM["years"])["p"]
        assert old - truth > 0.04                 # the bug: ~6 points too high
        assert abs(new - truth) < 0.01            # read at the price less the dividend: the quotes' own odds
        # the call spread itself never needed it (it's model-free), and agrees
        calls = [r for r in ch if r["type"] == "call"]
        assert abs(yesno.digital_from_spread(calls, level, JPM["years"])[0] - truth) < 0.01


def test_no_dividend_reads_exactly_as_before():
    ch = _chain(120.0, 0.0, 30 / 365, lambda k: 0.25 - 0.002 * (k - 120), [100 + i for i in range(41)])
    assert yesno.skew_odds(ch, 120.0, 121.0, 30 / 365)["p"] == pytest.approx(
        _truth(120.0, 0.0, 121.0, 30 / 365, lambda k: 0.25 - 0.002 * (k - 120)), abs=0.01)
    assert yesno.dividends_before("X", date(2027, 1, 15), divs=[], on=date(2026, 12, 11)) == {"pv": 0.0, "legs": [], "dates": []}


def test_dividends_before_counts_declared_and_projected_ex_dates_in_the_window():
    divs = [{"ex_date": date(2026, 4, 6), "rate": 1.5, "special": False},
            {"ex_date": date(2026, 7, 6), "rate": 1.5, "special": False},
            {"ex_date": date(2026, 10, 6), "rate": 1.5, "special": False}]
    on = date(2026, 12, 11)
    assert yesno.dividends_before("JPM", date(2026, 12, 31), divs=divs, on=on)["pv"] == 0.0   # next ~Jan 6 (92 days on)
    d = yesno.dividends_before("JPM", date(2027, 1, 15), divs=divs, on=on)
    assert d["legs"] == [{"ex_date": "2027-01-06", "rate": 1.5}] and d["dates"][0][2] is False   # projected
    assert d["pv"] == pytest.approx(1.5 * math.exp(-RISK_FREE * 26 / 365), abs=1e-6)
    note = yesno.dividend_note("JPM", d, 300.0)
    assert "on Jan 6 (expected from its usual schedule)" in note and "$1.50 dividend" in note and "$298.50" in note and "less that dividend (in" in note
    assert yesno.dividend_note("JPM", {"pv": 0.0, "legs": [], "dates": []}, 300.0) is None
    assert yesno.dividend_note("JPM", d, 300.0, date(2027, 1, 15)) == note   # ex-date before the settle day: unchanged


def test_dividend_note_names_an_ex_date_on_the_settle_day():
    # SPY goes ex on the third Friday, the same day a Friday question settles (live Dec 11: "goes ex-dividend on
    # Dec 18 ..., before this settles" under "on Fri Dec 18?"). The note says it's that day, before the graded close.
    d = {"pv": 1.887, "legs": [{"ex_date": "2026-12-18", "rate": 1.8888}], "dates": [(date(2026, 12, 18), 1.8888, False)]}
    note = yesno.dividend_note("SPY", d, 709.65, date(2026, 12, 18))
    assert "on Dec 18 (expected from its usual schedule), the day this settles" in note
    assert "opens lower by the $1.89 dividend that morning, before the close it's graded on" in note
    assert "before this settles" not in note and "$707.76" in note


def test_close_call_legs_price_and_mark_with_their_dividends():
    exp = date(2027, 1, 15)
    on = date(2026, 12, 11)
    divs = [{"ex_date": "2027-01-05", "rate": 1.5}]
    base = [{"action": "Buy", "instrument": "option", "option_type": "Call", "strike_price": 297.5,
             "expiration": exp.isoformat(), "quantity": 1, "vol": 0.25, "whole_cents": True},
            {"action": "Sell", "instrument": "option", "option_type": "Call", "strike_price": 302.5,
             "expiration": exp.isoformat(), "quantity": 1, "vol": 0.25, "whole_cents": True}]
    old = po.unit_value(base, 300.0, 0.25, on)
    new = po.unit_value([dict(l, divs=divs) for l in base], 300.0, 0.25, on)
    t = (exp - on).days / 365
    from backend.v4.strategy import div_pv
    s = 300.0 - div_pv(divs, on, exp)
    want = (bs_price(s, 297.5, t, 0.25, "call") - bs_price(s, 302.5, t, 0.25, "call")) * 100
    assert new == pytest.approx(round(want, 2), abs=0.01) and new < old
    # YES + NO still add up to the discounted payout with dividends (put-call parity: the dividend cancels)
    no = [dict(l, option_type="Put", action="Buy" if l["action"] == "Sell" else "Sell", divs=divs) for l in base]
    assert new + po.unit_value(no, 300.0, 0.25, on) == pytest.approx(500 * math.exp(-RISK_FREE * t), abs=0.02)
    # delta reads the same price; at expiry the dividend no longer matters (settles on the close)
    assert po.unit_delta([dict(l, divs=divs) for l in base], 300.0, 0.25, on) != po.unit_delta(base, 300.0, 0.25, on)
    assert po.unit_value([dict(l, divs=divs) for l in base], 301.0, 0.25, exp) == po.unit_value(base, 301.0, 0.25, exp)


def test_only_server_code_can_attach_dividends_to_a_close_call_leg(monkeypatch):
    monkeypatch.setattr(po.market, "today", lambda: date(2026, 12, 11))
    raw = [{"action": "Buy", "instrument": "option", "option_type": "call", "strike_price": 297.5,
            "expiration": "2027-01-15", "quantity": 1, "vol": 0.25, "whole_cents": True,
            "divs": [{"ex_date": "2027-01-05", "rate": 1.5}]}]
    assert po._clean_legs(raw, "JPM", keep_leg_vols=True)[0]["divs"] == [{"ex_date": "2027-01-05", "rate": 1.5}]
    assert "divs" not in po._clean_legs(raw, "JPM")[0]            # a request can't price its own trade
