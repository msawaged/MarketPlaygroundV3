"""Practice options marks follow today's implied vols (practice_options.mark_legs, 2026-12-08).

A trade opened with each strike at its own listed implied vol used to be marked at those opening vols forever, so a
change in volatility never showed in its gain (no vega P&L). Now it's marked at each strike's listed vol today when
every strike has a sane quote, else at its opening vols; one-vol trades and Close Call spreads keep theirs."""
from datetime import date

import pytest

pytest.importorskip("yfinance")  # part of requirements.txt; skipped in the light test env


def _setup(tmp_path, monkeypatch, smile):
    monkeypatch.setenv("MP_DATA_DIR", str(tmp_path))
    import backend.paper_trading as pt
    from backend.v4 import market, practice_options as po, strategy
    eng = pt.PaperTradingEngine(db_path=str(tmp_path / "m.db"))
    monkeypatch.setattr(pt, "paper_engine", eng)
    as_of = date(2026, 11, 18)
    monkeypatch.setattr(market, "latest_price", lambda t: 350.0)
    monkeypatch.setattr(market, "asset_info", lambda t: {"symbol": t})
    monkeypatch.setattr(market, "features", lambda t: {"vol60": 0.3})
    monkeypatch.setattr(market, "today", lambda: as_of)
    monkeypatch.setattr(market, "clock", lambda: {"is_open": True})
    card = strategy.build_trade("Bull Call Spread", "AAPL", 350.0, 0.26, as_of, 30)
    lo, hi = sorted(float(l["strike_price"]) for l in card["trade_legs"] if l["instrument"] == "option")
    smile.update({lo: 0.26, hi: 0.21})
    monkeypatch.setattr(market, "option_iv_row", lambda u, kind, k, e: (e, k, smile[k]) if k in smile else None)
    monkeypatch.setattr(market, "option_iv", lambda u, kind, k, e: smile.get(k))
    return po, market, card, lo, hi


def test_a_rise_in_implied_vol_shows_in_a_long_calls_gain(tmp_path, monkeypatch):
    smile = {}
    po, market, card, lo, hi = _setup(tmp_path, monkeypatch, smile)
    po.open_trade("u1", "AAPL", "Bull Call Spread", card["trade_legs"], 2)
    p0 = po.positions("u1")[0]
    assert abs(p0["pnl"]) < 1e-6 and p0["marks"]["source"] == "today"  # same vols as at the open: no instant P&L

    # volatility jumps on both strikes, stock unchanged: the mark is today's vols, and the gain is exactly the
    # value difference at those vols (2 contracts)
    smile.update({lo: 0.34, hi: 0.30})
    p = po.positions("u1")[0]
    assert p["marks"]["source"] == "today"
    assert [r["vol"] for r in p["marks"]["legs"]] == [0.34, 0.30]
    assert [r["open_vol"] for r in p["marks"]["legs"]] == [0.26, 0.21]
    opened = [l for l in p["open_legs"] if l["instrument"] == "option"]
    now = [dict(l, vol=smile[float(l["strike_price"])]) for l in opened]
    want = (po.unit_value(now, 350.0, 0.3) - po.unit_value(opened, 350.0, 0.3)) * 2
    assert abs(want) > 1 and p["pnl"] == pytest.approx(want, abs=0.01)
    # risk card and odds read the marked legs; the S&P comparison keeps the opening ones
    assert [l.get("vol") for l in p["legs"] if l["instrument"] == "option"] == [0.34, 0.30]

    # closing pays the same mark the Portfolio showed
    r = po.close("u1", p["position_id"])
    assert r["pnl"] == pytest.approx(p["pnl"], abs=0.01)


def test_no_quote_or_a_wild_one_keeps_the_opening_vols(tmp_path, monkeypatch):
    smile = {}
    po, market, card, lo, hi = _setup(tmp_path, monkeypatch, smile)
    po.open_trade("u1", "AAPL", "Bull Call Spread", card["trade_legs"], 1)
    del smile[hi]  # one strike unquoted: all or none
    p = po.positions("u1")[0]
    assert p["marks"]["source"] == "opened" and abs(p["pnl"]) < 1e-6
    smile[hi] = 0.9  # more than twice its opening 21%: a stray quote, not a mark
    p = po.positions("u1")[0]
    assert p["marks"]["source"] == "opened" and abs(p["pnl"]) < 1e-6


def test_one_vol_trades_and_close_call_spreads_keep_their_vols(tmp_path, monkeypatch):
    smile = {}
    po, market, card, lo, hi = _setup(tmp_path, monkeypatch, smile)
    legs = [{k: v for k, v in l.items() if k != "vol"} for l in card["trade_legs"]]
    # opened at one vol (as when no per-strike quotes were there): re-marking at per-strike vols would book the skew
    out, src = po.mark_legs("AAPL", [dict(l, instrument=l.get("instrument", "option")) for l in legs], 350.0)
    assert src == "one_vol" and not any(l.get("vol") for l in out)
    cc = [dict(l, vol=0.25, whole_cents=True) for l in legs if l.get("instrument") == "option"]
    out, src = po.mark_legs("AAPL", cc, 350.0)
    assert src == "close_call" and [l["vol"] for l in out] == [0.25, 0.25]
    # no lookups when told not to (past expiry, or out of time this load)
    per = [dict(l, vol=0.3) for l in legs if l.get("instrument") == "option"]
    assert po.mark_legs("AAPL", per, 350.0, lookup=False)[1] == "opened"
