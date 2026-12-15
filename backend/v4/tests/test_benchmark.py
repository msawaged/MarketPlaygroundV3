"""Practice trades next to the same money in the S&P 500 over the same days."""
from backend.v4 import benchmark

DATES = ["2026-11-09", "2026-11-10", "2026-11-11", "2026-11-12", "2026-11-13"]  # Mon..Fri
CLOSES = [600.0, 606.0, 612.0, 618.0, 630.0]


def test_spy_leg_starts_at_the_last_close_before_the_trade_new_york_time():
    # 2pm ET Tuesday: Tuesday hasn't closed yet, so Monday's close
    assert benchmark.level_before("2026-11-10T19:00:00+00:00", DATES, CLOSES) == ("2026-11-09", 600.0)
    # 4:30pm ET Tuesday: Tuesday's close
    assert benchmark.level_before("2026-11-10T21:30:00+00:00", DATES, CLOSES) == ("2026-11-10", 606.0)
    # a bare practice time is the server's UTC clock (01:00Z Wed = 8pm ET Tue)
    assert benchmark.level_before("2026-11-11 01:00:00", DATES, CLOSES) == ("2026-11-10", 606.0)
    # Saturday: Friday's close; before any history: nothing
    assert benchmark.level_before("2026-11-14T15:00:00+00:00", DATES, CLOSES) == ("2026-11-13", 630.0)
    assert benchmark.level_before("2026-11-01T15:00:00+00:00", DATES, CLOSES) is None


def test_same_money_in_the_sp500_adds_up_and_skips_what_it_cannot_measure():
    trades = [
        # $1,000 Tue 2pm -> Thu 5pm ET: S&P 600 -> 618 = +3.0% = +$30; the trade made +$50
        {"id": "a", "cost": 1000.0, "pnl": 50.0, "opened_at": "2026-11-10T19:00:00+00:00",
         "closed_at": "2026-11-12T22:00:00+00:00", "position_type": "long"},
        # $2,000 options set aside Tue 4:30pm ET, still open, moved like $2,000 of the S&P at the start:
        # 606 -> live 636.3 = +5.0% = +$100; the trade lost $40
        {"id": "b", "cost": 2000.0, "pnl": -40.0, "opened_at": "2026-11-10T21:30:00+00:00",
         "closed_at": None, "position_type": "options", "match": {"amount": 2000.0}},
        # an options trade with no S&P match (no beta / opening price) isn't compared at "same money"
        {"id": "u", "cost": 900.0, "pnl": 300.0, "opened_at": "2026-11-10T21:30:00+00:00",
         "closed_at": None, "position_type": "options"},
        {"id": "s", "cost": 500.0, "pnl": 20.0, "opened_at": "2026-11-10T19:00:00+00:00",
         "closed_at": None, "position_type": "short"},                       # shorts don't fit a long benchmark
        {"id": "old", "cost": None, "pnl": None, "opened_at": None,
         "closed_at": "2026-11-12T22:00:00+00:00", "position_type": "long"},  # older sale, cost not recorded
    ]
    r = benchmark.compare(trades, DATES, CLOSES, live=636.3)
    assert set(r["rows"]) == {"a", "b"}
    assert r["rows"]["a"] == {"spy_ret": 3.0, "spy_gain": 30.0, "ahead": 20.0, "from": "2026-11-09", "to": "2026-11-12"}
    assert r["rows"]["b"]["spy_gain"] == 100.0 and r["rows"]["b"]["ahead"] == -140.0 and r["rows"]["b"]["to"] == "now"
    s = r["summary"]
    assert s["trades"] == 2 and s["money"] == 3000.0 and s["open"] == 1 and s["skipped_short"] == 1
    assert s["options_matched"] == 1 and s["options_unmatched"] == 1
    assert s["gain"] == 10.0 and s["spy_gain"] == 130.0 and s["ahead"] == -120.0 and s["beat"] == 1
    assert s["since"] == "2026-11-09"
    # no live price: open trades are left out rather than measured against a stale price
    r2 = benchmark.compare(trades, DATES, CLOSES, live=None)
    assert set(r2["rows"]) == {"a"} and r2["summary"]["open"] == 0


def test_portfolio_rows_get_their_sp500_comparison():
    pf = {
        "positions": [{"position_id": "p1", "quantity": 10, "avg_price": 100.0, "unrealized_pnl": 25.0,
                       "opened_at": "2026-11-10T19:00:00+00:00", "position_type": "long"}],
        "option_positions": [],
        # an SPY call that expired worthless; it opened with the stock at $600, 100 shares x 0.5 delta-ish
        "closed_trades": [{"kind": "options", "id": "o1", "ticker": "SPY", "contracts": 1, "pricing_vol": 0.2,
                           "open_spot": 600.0, "cost": 500.0, "pnl": -500.0,
                           "legs": [{"action": "Buy", "instrument": "option", "option_type": "Call",
                                     "strike_price": 600.0, "expiration": "2026-12-18", "quantity": 1}],
                           "opened_at": "2026-11-10T19:00:00+00:00", "closed_at": "2026-11-13T21:00:00+00:00"}],
    }
    benchmark.attach(pf, bars=lambda s: (DATES, CLOSES), live=lambda s: 612.0, at=lambda ny: None)
    assert pf["positions"][0]["vs_spy"]["spy_gain"] == 20.0          # $1,000 x (612/600 - 1)
    m = pf["closed_trades"][0]["vs_spy"]["matched"]
    assert 50 < m["delta"] < 60 and m["beta"] == 1.0 and m["spot"] == 600.0
    assert abs(m["amount"] - m["delta"] * 600.0) <= 30.1   # delta shown to 0.1 share
    # the S&P leg is the matched amount, not the $500 set aside: amount x (630/600 - 1)
    assert abs(pf["closed_trades"][0]["vs_spy"]["spy_gain"] - m["amount"] * 0.05) < 0.01
    assert pf["benchmark"]["gain"] == -475.0 and pf["benchmark"]["options_matched"] == 1
    empty = benchmark.attach({"positions": [], "option_positions": [], "closed_trades": []})
    assert empty["benchmark"] is None


def test_a_trade_opened_during_market_hours_starts_from_spy_at_that_moment_not_the_morning():
    """A 2pm trade isn't charged with the S&P's move from the previous close to 2pm. The old close-to-close rule did,
    so a brand-new trade showed 'behind the S&P' before it could move."""
    from datetime import datetime, timedelta, timezone
    # Tue Nov 10 bars: 9:30 open 601, 14:00 bar opens at 604.8 (SPY up 0.8% since Monday's 600 close)
    bars = [(datetime(2026, 11, 10, 14, 30, tzinfo=timezone.utc), 601.0),   # 9:30 ET
            (datetime(2026, 11, 10, 19, 0, tzinfo=timezone.utc), 604.8),    # 2:00 ET
            (datetime(2026, 11, 10, 19, 55, tzinfo=timezone.utc), 606.0)]   # 2:55 ET
    at = benchmark._price_at_factory(fetch=lambda day: bars if day == "2026-11-10" else [])
    # 2:02pm ET: the 2:00 bar's open
    assert benchmark.level_at("2026-11-10T19:02:00+00:00", DATES, CLOSES, at) == ("2026-11-10", 604.8)
    # 9:30 sharp (a queued order's fill, with the winter offset): the session's first bar = SPY's open
    assert benchmark.level_at("2026-11-10T09:30:00-05:00", DATES, CLOSES, at) == ("2026-11-10", 601.0)
    # outside regular hours, or a day with no bars: the last close before it, as before
    assert benchmark.level_at("2026-11-10T21:30:00+00:00", DATES, CLOSES, at) == ("2026-11-10", 606.0)
    assert benchmark.level_at("2026-11-11T19:02:00+00:00", DATES, CLOSES, at) == ("2026-11-10", 606.0)
    # open since 2:02pm, SPY now 604.8: no S&P move charged; the old rule said +0.8% (+$8 on $1,000)
    t = [{"id": "n", "cost": 1000.0, "pnl": 0.0, "opened_at": "2026-11-10T19:02:00+00:00", "closed_at": None,
          "position_type": "long"}]
    assert benchmark.compare(t, DATES, CLOSES, live=604.8, at=at)["rows"]["n"]["spy_gain"] == 0.0
    assert benchmark.compare(t, DATES, CLOSES, live=604.8)["rows"]["n"]["spy_gain"] == 8.0
    # opened 2:02pm, closed 2:57pm the same day: SPY 604.8 -> 606.0 = +$1.98 on $1,000
    t2 = [dict(t[0], id="d", closed_at="2026-11-10T19:57:00+00:00")]
    assert benchmark.compare(t2, DATES, CLOSES, live=None, at=at)["rows"]["d"]["spy_gain"] == 1.98
    # a fetch that fails falls back to the close rule, never an error
    boom = benchmark._price_at_factory(fetch=lambda day: (_ for _ in ()).throw(RuntimeError("down")))
    assert benchmark.level_at("2026-11-10T19:02:00+00:00", DATES, CLOSES, boom) == ("2026-11-09", 600.0)


def test_a_trade_within_50_cents_of_the_sp500_is_even_not_a_win():
    # $70 Close Call opened Mon after the close (SPY 600), now 600.6: S&P leg +$0.07; the trade +$0.20 -> "even"
    trades = [{"id": "e", "cost": 70.0, "pnl": 0.2, "opened_at": "2026-11-09T22:00:00+00:00",
               "closed_at": None, "position_type": "options", "match": {"amount": 70.0}}]
    s = benchmark.compare(trades, DATES, CLOSES, live=600.6)["summary"]
    assert abs(s["ahead"]) < benchmark.EVEN and s["beat"] == 0 and s["even"] == 1
    trades[0]["pnl"] = 5.0
    assert benchmark.compare(trades, DATES, CLOSES, live=600.6)["summary"]["beat"] == 1


def _spy_call_spread(**kw):
    o = {"ticker": "SPY", "contracts": 1, "pricing_vol": 0.15, "open_spot": 600.0,
         "opened_at": "2026-11-10T21:30:00+00:00",
         "legs": [{"action": "Buy", "instrument": "option", "option_type": "Call", "strike_price": 595.0,
                   "expiration": "2026-11-20", "quantity": 1, "whole_cents": True},
                  {"action": "Sell", "instrument": "option", "option_type": "Call", "strike_price": 605.0,
                   "expiration": "2026-11-20", "quantity": 1, "whole_cents": True}]}
    o.update(kw)
    return o


def test_an_options_trade_is_compared_with_the_sp500_amount_that_moved_like_it_not_the_same_money():
    """A $500 call spread on SPY that acts like ~26 shares moves like ~$16,000 of the S&P. 'Same money' credited that
    leverage as skill: SPY +1% made the spread ~+$160, 'ahead by $155' of $5 in the index."""
    from backend.v4.practice_options import unit_delta
    from datetime import date
    o = _spy_call_spread()
    m = benchmark.option_match(o, 600.0, 1.0)
    d = unit_delta(o["legs"], 600.0, 0.15, on=date(2026, 11, 10))
    assert m["delta"] == round(d, 1) and 20 < d < 35
    assert abs(m["amount"] - d * 600.0) < 0.01 and m["beta"] == 1.0
    # a stock with beta 1.5: 1.5x the S&P dollars; a bearish trade (put) is a negative amount (a short S&P position)
    assert abs(benchmark.option_match(o, 600.0, 1.5)["amount"] - d * 600.0 * 1.5) < 0.01
    put = _spy_call_spread(legs=[dict(o["legs"][0], option_type="Put")])
    assert benchmark.option_match(put, 600.0, 1.0)["amount"] < 0
    # nothing to size it with: no beta, no opening price, no vol, no legs
    assert benchmark.option_match(o, 600.0, None) is None
    assert benchmark.option_match(o, None, 1.0) is None
    assert benchmark.option_match(dict(o, pricing_vol=0), 600.0, 1.0) is None
    assert benchmark.option_match(dict(o, legs=[]), 600.0, 1.0) is None

    # SPY 606 -> 612.06 (+1%) while the spread made $160 on $500 set aside
    t = [{"id": "x", "cost": 500.0, "pnl": 160.0, "opened_at": o["opened_at"], "closed_at": None,
          "position_type": "options", "match": m}]
    row = benchmark.compare(t, DATES, CLOSES, live=612.06)["rows"]["x"]
    assert abs(row["spy_gain"] - m["amount"] * 0.01) < 0.02 and row["spy_gain"] > 140   # ~$157, not $5
    assert abs(row["ahead"] - (160.0 - m["amount"] * 0.01)) < 0.02
    assert row["matched"] == m


def test_portfolio_options_use_the_stored_opening_price_or_the_stocks_price_when_it_opened():
    nvda_dates = DATES
    nvda = [100.0, 104.0, 104.0, 106.0, 110.0]

    def bars(sym):
        if sym == "SPY":
            return DATES, CLOSES
        if sym == "NEW":
            return DATES[-2:], [10.0, 11.0]   # too little history for a beta
        return nvda_dates, nvda
    old = _spy_call_spread(ticker="NVDA", open_spot=None, position_id="old", set_aside=500.0, pnl=100.0,
                           legs=[{"action": "Buy", "instrument": "option", "option_type": "Call", "strike_price": 105.0,
                                  "expiration": "2026-12-18", "quantity": 1}])
    new = dict(old, ticker="NEW", position_id="new", open_spot=10.0)
    pf = {"positions": [], "closed_trades": [], "option_positions": [old, new]}
    from backend.v4 import risk
    real = risk.MIN_RETURNS
    risk.MIN_RETURNS = 3
    try:
        benchmark.attach(pf, bars=bars, live=lambda s: 612.0, at=lambda ny: None)
    finally:
        risk.MIN_RETURNS = real
    m = pf["option_positions"][0]["vs_spy"]["matched"]
    assert m["spot"] == 104.0                     # no stored price: NVDA's last close before Tue 4:30pm ET
    assert m["beta"] is not None
    assert pf["option_positions"][1]["vs_spy"] is None   # no beta: not compared rather than at "same money"
    assert pf["benchmark"]["options_matched"] == 1 and pf["benchmark"]["options_unmatched"] == 1


def test_shares_also_held_against_their_beta_times_the_money_in_the_sp500():
    # compare(): a $1,000 beta-2 share trade over a +3.0% S&P leg is held against $2,000 of SPY = +$60 (headline: +$30)
    trades = [
        {"id": "a", "cost": 1000.0, "pnl": 50.0, "opened_at": "2026-11-10T19:00:00+00:00",
         "closed_at": "2026-11-12T22:00:00+00:00", "position_type": "long", "beta": 2.0},
        {"id": "n", "cost": 500.0, "pnl": 10.0, "opened_at": "2026-11-10T19:00:00+00:00",
         "closed_at": "2026-11-12T22:00:00+00:00", "position_type": "long", "beta": None},   # no beta: headline only
        {"id": "b", "cost": 2000.0, "pnl": -40.0, "opened_at": "2026-11-10T21:30:00+00:00",
         "closed_at": None, "position_type": "options", "match": {"amount": 2000.0}},
    ]
    r = benchmark.compare(trades, DATES, CLOSES, live=636.3)
    a = r["rows"]["a"]
    assert a["spy_gain"] == 30.0 and a["ahead"] == 20.0                       # headline unchanged
    assert a["beta"] == 2.0 and a["beta_amount"] == 2000.0 and a["spy_gain_beta"] == 60.0 and a["ahead_beta"] == -10.0
    assert "ahead_beta" not in r["rows"]["n"] and "ahead_beta" not in r["rows"]["b"]
    risk = r["summary"]["risk"]
    # a (50 vs 60) + b (options already matched: -40 vs 100); n has no beta and is left out of this view only
    assert risk == {"trades": 2, "gain": 10.0, "spy_gain": 160.0, "ahead": -150.0, "beat": 0, "even": 0,
                    "shares": 1, "shares_unmeasured": 1}
    assert r["summary"]["trades"] == 3 and r["summary"]["gain"] == 20.0        # headline still counts every trade
    # no share with a beta: no separate view (it would only repeat the headline)
    assert benchmark.compare([trades[1], trades[2]], DATES, CLOSES, live=636.3)["summary"]["risk"] is None


def test_attach_measures_each_held_stocks_beta_from_its_own_past_year():
    import math
    n = 200
    dates = [f"d{i:03d}" for i in range(n)]
    spy, hi = [500.0], [100.0]
    for i in range(1, n):
        m = 0.01 * math.sin(i * 1.7)
        spy.append(spy[-1] * (1 + m))
        hi.append(hi[-1] * (1 + 1.5 * m))                                    # moves 1.5x the S&P every day
    series = {"SPY": (dates, spy), "HI": (dates, hi), "NEW": (dates[-30:], hi[-30:])}
    beta = benchmark._betas(["HI", "NEW", "SPY"], lambda s: series[s])
    assert beta["HI"] == 1.5 and beta["NEW"] is None and beta["SPY"] == 1.0
    trades = [{"id": "x", "cost": 100.0, "pnl": 1.0, "position_type": "long", "ticker": "hi"},
              {"id": "y", "cost": 100.0, "pnl": 1.0, "position_type": "short", "ticker": "HI"},
              {"id": "z", "cost": None, "pnl": None, "position_type": "long", "ticker": "HI"}]
    benchmark._attach_matches(trades, lambda s: series[s], None)
    assert trades[0]["beta"] == 1.5 and "beta" not in trades[1] and "beta" not in trades[2]


def test_spy_leg_uses_prices_adjusted_for_splits_only_not_dividends(monkeypatch):
    # Both sides are price changes: the trade's gain leaves out dividends, so SPY's must too. Alpaca's "all"
    # adjustment takes past dividends out of earlier prices (SPY $600 before a $6 ex-date reads $594), which would
    # credit the S&P with its dividend.
    calls = []

    class R:
        status_code = 200

        def __init__(self, params):
            self.params = params

        def json(self):
            return {"bars": [{"t": d + "T05:00:00Z", "o": c, "c": c} for d, c in zip(DATES, CLOSES)]}

    def get(url, headers=None, params=None, timeout=None):
        calls.append(params)
        return R(params)

    monkeypatch.setenv("ALPACA_API_KEY", "x")
    monkeypatch.setattr(benchmark.market._session, "get", get)
    monkeypatch.setattr(benchmark.market, "daily_closes", lambda s: (_ for _ in ()).throw(AssertionError("dividend-adjusted")))
    benchmark._price_cache.clear()
    assert benchmark.price_closes("SPY") == (DATES, CLOSES)
    assert calls[-1]["adjustment"] == "split"
    benchmark._bars5.clear()
    benchmark._five_minute_bars("2026-11-10")
    assert calls[-1]["adjustment"] == "split"
    benchmark._price_cache.clear()
    benchmark._bars5.clear()


def test_price_closes_falls_back_to_daily_closes_without_market_keys(monkeypatch):
    monkeypatch.delenv("ALPACA_API_KEY", raising=False)
    benchmark._price_cache.clear()
    monkeypatch.setattr(benchmark.market, "daily_closes", lambda s: (DATES, CLOSES))
    assert benchmark.price_closes("SPY") == (DATES, CLOSES)


def test_an_options_trade_starts_its_sp500_leg_at_spys_live_price_recorded_when_it_opened():
    """Opened in pre-market at 8:30am ET Wed at the live price, with SPY at 609 then: a brand-new trade (no gain yet)
    must start level with the S&P, not 'behind' by SPY's move from Tuesday's 606 close to 609."""
    o = _spy_call_spread(opened_at="2026-11-11T13:30:00+00:00", open_spy=609.0, position_id="p", set_aside=500.0,
                         pnl=0.0)
    m = benchmark.option_match(o, 600.0, 1.0)
    trade = {"id": "x", "cost": 500.0, "pnl": 0.0, "opened_at": o["opened_at"], "closed_at": None,
             "position_type": "options", "match": m}
    row = benchmark.compare([dict(trade, spy_open=609.0)], DATES, CLOSES, live=609.0)["rows"]["x"]
    assert row["spy_gain"] == 0.0 and row["ahead"] == 0.0 and row["from"] == "2026-11-11"
    # without the recorded price (trades opened before it was stored): the last close, as before
    old = benchmark.compare([trade], DATES, CLOSES, live=609.0)["rows"]["x"]
    assert old["from"] == "2026-11-10" and old["spy_gain"] > 0
    # the Portfolio's options rows carry it through to the comparison
    pf = {"positions": [], "closed_trades": [], "option_positions": [o]}
    ts = benchmark._trades(pf)
    assert ts[0]["spy_open"] == 609.0


def test_summary_counts_options_trades_whose_sp500_start_is_rebuilt():
    """The Portfolio only mentions the older 'rebuilt from SPY's 5-minute bar or last close' start for options trades
    when some were opened before SPY's live price was recorded (Dec 14 2026)."""
    o = _spy_call_spread(opened_at="2026-11-11T13:30:00+00:00", open_spy=609.0, position_id="p", set_aside=500.0,
                         pnl=0.0)
    m = benchmark.option_match(o, 600.0, 1.0)
    trade = {"id": "x", "cost": 500.0, "pnl": 0.0, "opened_at": o["opened_at"], "closed_at": None,
             "position_type": "options", "match": m}
    new = benchmark.compare([dict(trade, spy_open=609.0)], DATES, CLOSES, live=609.0)["summary"]
    assert new["options_matched"] == 1 and new["options_rebuilt"] == 0
    both = benchmark.compare([dict(trade, spy_open=609.0), dict(trade, id="y")], DATES, CLOSES, live=609.0)["summary"]
    assert both["options_matched"] == 2 and both["options_rebuilt"] == 1
