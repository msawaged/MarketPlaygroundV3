"""Implied vols from the quote feed leave dividends out (2026-12-11 later): convert them before pricing with dividends.

The feed backs each option's implied vol out of its mid with no-dividend Black-Scholes (live XOM Jun-17-2027 $125 call:
27.04% -> $39.554 vs a $39.555 mid). Pricing at that vol AND on the stock price less the dividends counted the dividend
twice: the card's call sat ~$1.86 under its listed price. strategy.vol_with_dividends finds the vol that, with the
dividends, gives the listed price back; cards and new practice trades use it, and marks read today's vols the same way."""
import math
from datetime import date

import pytest

from backend.v4 import practice_options as po
from backend.v4 import strategy

AS_OF = date(2026, 12, 10)
EXP = date(2027, 6, 17)
T = (EXP - AS_OF).days / 365.0
XOM = [{"ex_date": date(2026, 2, 12), "rate": 1.03, "special": False},
       {"ex_date": date(2026, 5, 14), "rate": 1.03, "special": False},
       {"ex_date": date(2026, 8, 14), "rate": 1.03, "special": False},
       {"ex_date": date(2026, 11, 13), "rate": 1.03, "special": False}]


def _d():
    s = strategy.dividend_schedule(XOM, AS_OF, EXP)
    return strategy.div_pv([{"ex_date": d["ex_date"], "rate": d["rate"]} for d in s["before"]], AS_OF, EXP)


def test_feed_vol_matches_the_listed_mid_without_dividends():
    # live quotes, Thu Dec 10 close: the feed's IV reproduces the mid only with NO dividends at our 4% rate
    assert strategy.bs_price(161.01, 125, (EXP - AS_OF).days / 365, 0.2704, "call") == pytest.approx(39.555, abs=0.01)
    assert strategy.bs_price(161.01, 160, T, 0.2605, "call") == pytest.approx(14.13, abs=0.01)
    assert strategy.bs_price(161.01, 160, T, 0.2979, "put") == pytest.approx(11.52, abs=0.01)


def test_converted_vol_keeps_the_listed_price_and_closes_the_call_put_gap():
    d = _d()
    assert 1.9 < d < 2.1  # two ~$1.03 ex-dates before Jun 17
    vc = strategy.vol_with_dividends(0.2605, "call", 161.01, 160, T, d)
    vp = strategy.vol_with_dividends(0.2979, "put", 161.01, 160, T, d)
    assert strategy.bs_price(161.01, 160, T, vc, "call", d) == pytest.approx(14.13, abs=0.01)
    assert strategy.bs_price(161.01, 160, T, vp, "put", d) == pytest.approx(11.52, abs=0.01)
    assert vc > 0.2605 and vp < 0.2979  # dividends lower calls, so the same call price needs more vol (puts: less)
    assert abs(vc - vp) < 0.3 * (0.2979 - 0.2605)  # one strike, nearly one vol once dividends are counted
    # nothing to convert: unchanged
    assert strategy.vol_with_dividends(0.2605, "call", 161.01, 160, T, 0.0) == 0.2605
    assert strategy.vol_with_dividends(0.0, "call", 161.01, 160, T, d) == 0.0


def test_card_priced_at_listed_strike_vols_stays_at_the_listed_price():
    card = strategy.build_trade("Long Call", "XOM", 161.01, 0.2792, AS_OF, 180)
    leg = card["trade_legs"][0]
    k, exp = float(leg["strike_price"]), date.fromisoformat(leg["expiration"])
    feed = 0.27
    strike_card = strategy.price_at_strike_vols(card, 161.01, AS_OF, lambda kind, kk, e: (e, kk, feed))
    assert strike_card["vol_source"] == "implied_strike"
    t = max((exp - AS_OF).days, 1) / 365.0
    side = "put" if k < 161.01 else "call"  # the out-of-the-money contract the strike's vol is read from
    listed = strategy.bs_price(161.01, k, t, feed, side)  # what the feed's vol says that contract trades at
    out = strategy.price_with_dividends(strike_card, "XOM", 161.01, AS_OF, XOM)
    l = out["trade_legs"][0]
    d = strategy.leg_div(l, AS_OF)
    assert l["divs"] and l["listed_vol"] == feed and (l["vol"] > feed) == (side == "call")
    assert strategy.bs_price(161.01, k, t, l["vol"], side, d) == pytest.approx(listed, abs=0.01)  # not counted twice
    if side == "put":  # the call at the same strike follows by put-call parity with the dividends
        assert l["est_premium"] == pytest.approx(listed + 161.01 - d - k * math.exp(-strategy.RISK_FREE * t), abs=0.02)
    else:
        assert l["est_premium"] == pytest.approx(listed, abs=0.011)
    assert out["vol_for_divs"] is True
    # no_div = the same leg at the same (converted) vol without dividends: dearer for a call
    assert out["no_div"]["net_cost"] > out["net_cost"]
    note = next(e for e in out["exercise"] if "allow for" in e)
    assert "isn't counted twice" in note and "Leaving them out at the same volatility, this" in note and "The volatility is read" in note
    assert "each strike matches the quotes its volatility was read from" in note


def test_one_vol_market_card_converts_its_vol_and_historical_cards_dont():
    card = strategy.build_trade("Bull Call Spread", "XOM", 161.01, 0.2792, AS_OF, 180)
    card["vol_source"] = "implied"
    out = strategy.price_with_dividends(card, "XOM", 161.01, AS_OF, XOM)
    assert out["listed_vol"] == 0.2792 and out["vol"] > 0.2792 and out["vol_for_divs"] is True
    assert not any(l.get("listed_vol") for l in out["trade_legs"])
    note = next(e for e in out["exercise"] if "allow for" in e)
    assert "The volatility is read" in note and "each strike matches" not in note
    hist = dict(card, vol_source="historical")
    h = strategy.price_with_dividends(hist, "XOM", 161.01, AS_OF, XOM)
    assert h["vol"] == 0.2792 and "listed_vol" not in h and not h.get("vol_for_divs")
    # historical vol: no_div is exactly the card as built (same vol, no dividends)
    assert h["no_div"]["net_cost"] == card["net_cost"]
    assert "isn't counted twice" not in next(e for e in h["exercise"] if "allow for" in e)


def _setup(tmp_path, monkeypatch, smile, divs):
    pytest.importorskip("yfinance")
    monkeypatch.setenv("MP_DATA_DIR", str(tmp_path))
    import backend.paper_trading as pt
    from backend.v4 import market
    eng = pt.PaperTradingEngine(db_path=str(tmp_path / "m.db"))
    monkeypatch.setattr(pt, "paper_engine", eng)
    monkeypatch.setattr(market, "latest_price", lambda t: 161.01)
    monkeypatch.setattr(market, "asset_info", lambda t: {"symbol": t})
    monkeypatch.setattr(market, "features", lambda t: {"vol60": 0.25})
    monkeypatch.setattr(market, "today", lambda: AS_OF)
    monkeypatch.setattr(market, "clock", lambda: {"is_open": True})
    monkeypatch.setattr(market, "option_iv_row", lambda u, kind, k, e: (e, k, smile[k]) if k in smile else None)
    monkeypatch.setattr(market, "option_iv", lambda u, kind, k, e: smile.get(k))
    monkeypatch.setattr(po, "_divs", lambda t: divs)
    return market


def test_practice_trade_opens_at_the_cards_price_and_marks_the_same_way(tmp_path, monkeypatch):
    smile = {}
    _setup(tmp_path, monkeypatch, smile, XOM)
    card = strategy.build_trade("Bull Call Spread", "XOM", 161.01, 0.2792, AS_OF, 180)
    lo, hi = sorted(float(l["strike_price"]) for l in card["trade_legs"] if l["instrument"] == "option")
    smile.update({lo: 0.27, hi: 0.255})
    priced = strategy.price_with_dividends(
        strategy.price_at_strike_vols(card, 161.01, AS_OF, lambda kind, k, e: (e, k, smile[k])),
        "XOM", 161.01, AS_OF, XOM)
    raw = [{k: v for k, v in l.items() if k in ("action", "instrument", "option_type", "strike_price", "expiration",
                                                 "quantity")} for l in card["trade_legs"]]
    q = po.quote("XOM", raw)
    assert q["vol_source"] == "strike"
    assert [l["vol"] for l in q["legs"]] == [l["vol"] for l in priced["trade_legs"]]
    assert all(l["vol_div"] and l["listed_vol"] == smile[float(l["strike_price"])] for l in q["legs"])
    assert q["unit_value"] == pytest.approx(priced["net_cost"] * 100, abs=0.02)
    po.open_trade("u1", "XOM", "Bull Call Spread", raw, 1)
    p = po.positions("u1")[0]
    assert p["marks"]["source"] == "today" and abs(p["pnl"]) < 0.01  # same quotes: no instant P&L
    assert all(r.get("div") for r in p["marks"]["legs"])  # the Portfolio says the vols allow for dividends


def test_trade_opened_before_this_change_marks_as_before(tmp_path, monkeypatch):
    # legs with dividends but no vol_div (opened Dec 11 between the dividend change and this one): the old read
    smile = {}
    _setup(tmp_path, monkeypatch, smile, XOM)
    legs = [{"action": "Buy", "instrument": "option", "option_type": "Call", "strike_price": 165.0, "quantity": 1,
             "expiration": EXP.isoformat(), "vol": 0.26, "divs": [{"ex_date": "2027-02-12", "rate": 1.03}]}]
    smile[165.0] = 0.28
    out, src = po.mark_legs("XOM", legs, 161.01)
    assert src == "today" and out[0]["vol"] == 0.28
    out, src = po.mark_legs("XOM", [dict(legs[0], vol_div=True)], 161.01)
    assert src == "today" and out[0]["vol"] > 0.28
