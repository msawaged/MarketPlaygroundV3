"""'How much risk you hold': beta, concentration and volatility of the practice account's current holdings."""
import math
import random
from datetime import date, timedelta

import pytest

from backend.v4 import risk

N = 260
DATES = [(date(2025, 11, 3) + timedelta(days=k)).isoformat() for k in range(N)]


def _closes(rets, start=100.0):
    out = [start]
    for r in rets:
        out.append(out[-1] * (1 + r))
    return out


rng = random.Random(7)
SPY_R = [rng.gauss(0.0004, 0.01) for _ in range(N - 1)]
IDIO = [rng.gauss(0, 0.004) for _ in range(N - 1)]
SERIES = {
    "SPY": (DATES, _closes(SPY_R, 600.0)),
    "HI": (DATES, _closes([2 * m for m in SPY_R])),             # beta exactly 2
    "LO": (DATES, _closes([0.5 * m + e for m, e in zip(SPY_R, IDIO)])),  # beta ~0.5, own news on top
    "NEW": (DATES[-60:], _closes([0.01] * 59)),                 # listed 3 months ago: too little history
}


def bars(t):
    if t not in SERIES:
        raise KeyError(t)
    return SERIES[t]


def _pf(positions, total, cash, opts=()):
    return {"account": {"total_value": total, "cash_balance": cash}, "positions": list(positions),
            "option_positions": list(opts)}


def test_account_beta_is_the_value_weighted_sum_with_cash_at_zero():
    pf = _pf([{"ticker": "HI", "market_value": 30000, "position_type": "long"},
              {"ticker": "LO", "market_value": 20000, "position_type": "long"}], 100000, 50000)
    r = risk.measure(pf, bars)
    hi = next(x for x in r["rows"] if x["ticker"] == "HI")
    lo = next(x for x in r["rows"] if x["ticker"] == "LO")
    assert hi["beta"] == 2.0 and hi["weight"] == 30.0
    assert 0.4 < lo["beta"] < 0.6
    assert r["beta"] == pytest.approx(0.3 * 2.0 + 0.2 * lo["beta"], abs=0.01)
    # the headline is the table as shown, added up
    assert r["beta"] == round(sum(x["weight"] / 100 * x["beta"] for x in r["rows"]), 2)
    # "if the S&P fell 10%": beta x -10% x account
    assert r["shock_usd"] == round(r["beta"] * -0.10 * 100000)
    assert r["cash_pct"] == 50.0 and r["measured_pct"] == 50.0 and r["unmeasured"] == []
    # concentration: 30k and 20k -> 50^2 / (30^2 + 20^2) = 1.9 equal-sized holdings; largest 30% of the account
    assert r["effective_n"] == 1.9 and r["largest"] == {"ticker": "HI", "kind": "long", "pct": 30.0}
    # volatility of today's mix replayed, half in cash: about 0.7x the S&P's (mostly market moves), far below HI's
    assert r["vol"] is not None and r["vol_days"] >= risk.MIN_RETURNS
    assert 0.6 < r["vol"] / r["spy_vol"] < 0.8 and r["vol"] < hi["vol"]


def test_short_counts_against_the_market_and_short_history_is_not_guessed():
    pf = _pf([{"ticker": "HI", "market_value": 10000, "position_type": "short"},
              {"ticker": "NEW", "market_value": 5000, "position_type": "long"}], 100000, 85000)
    r = risk.measure(pf, bars)
    assert r["beta"] == pytest.approx(-0.2, abs=1e-9)   # -10% weight x beta 2
    new = next(x for x in r["rows"] if x["ticker"] == "NEW")
    assert new["beta"] is None and new["vol"] is None   # never a made-up 1.0
    assert r["unmeasured"] == ["NEW"] and r["measured_pct"] == 10.0


def test_options_without_a_delta_count_in_size_only_and_empty_accounts_show_nothing():
    pf = _pf([{"ticker": "HI", "market_value": 10000, "position_type": "long"}], 100000, 80000,
             opts=[{"ticker": "LO", "structure": "call spread", "value": 10000}])
    r = risk.measure(pf, bars)
    assert r["options_pct"] == 10.0 and r["holdings"] == 2 and r["beta"] == 0.2
    assert r["effective_n"] == 2.0 and r["options_measured"] == 0 and r["options_unmeasured_pct"] == 10.0
    assert risk.measure(_pf([], 100000, 100000), bars) is None
    # the largest holding names an options trade's strategy (the Portfolio says "LO call spread", not just "options")
    r = risk.measure(_pf([], 100000, 80000, opts=[{"ticker": "LO", "structure": "call spread", "value": 20000}]), bars)
    assert r["largest"] == {"ticker": "LO", "kind": "options", "pct": 20.0, "structure": "call spread"}
    # market data down: rows still show, nothing measured, no crash
    r = risk.measure(_pf([{"ticker": "HI", "market_value": 10000}], 100000, 90000), lambda t: 1 / 0)
    assert r["beta"] is None and r["shock_usd"] is None and r["vol"] is None and r["unmeasured"] == ["HI"]


EXP = (date.today() + timedelta(days=30)).isoformat()
SPREAD = [{"instrument": "option", "action": "Buy", "option_type": "Call", "strike_price": 600.0, "expiration": EXP, "quantity": 1},
          {"instrument": "option", "action": "Sell", "option_type": "Call", "strike_price": 620.0, "expiration": EXP, "quantity": 1}]


def _opt(ticker, legs, contracts, spot, vol, **kw):
    from backend.v4 import practice_options as po
    unit = po.unit_value(legs, spot, vol)
    return dict({"ticker": ticker, "structure": "Bull Call Spread", "legs": legs, "contracts": contracts, "spot": spot,
                 "pricing_vol": vol, "value": round(unit * contracts, 2),
                 "delta": round(po.unit_delta(legs, spot, vol) * contracts, 1)}, **kw)


def test_unit_delta_is_the_slope_of_the_practice_marks():
    from backend.v4 import practice_options as po
    for legs in (SPREAD, [dict(SPREAD[0], option_type="Put", action="Buy")]):
        d = po.unit_delta(legs, 610.0, 0.3)
        fd = (po.unit_value(legs, 611.0, 0.3) - po.unit_value(legs, 609.0, 0.3)) / 2.0
        assert d == pytest.approx(fd, abs=1.0)  # marks round each leg to the cent
    assert 0 < po.unit_delta(SPREAD, 610.0, 0.3) < 100
    # at or past expiry a leg is its payoff's slope: 100 shares in the money, 0 out of it
    today = date.fromisoformat(EXP)
    assert po.unit_delta(SPREAD, 610.0, 0.3, on=today) == 100.0
    assert po.unit_delta(SPREAD, 630.0, 0.3, on=today) == 0.0
    assert po.unit_delta([dict(SPREAD[0], option_type="Put")], 590.0, 0.3, on=today) == -100.0


def test_options_count_at_the_exposure_they_act_like_and_are_repriced_for_the_fall():
    from backend.v4 import practice_options as po
    o = _opt("HI", SPREAD, 2, 600.0, 0.3)
    pf = _pf([{"ticker": "LO", "market_value": 20000, "position_type": "long"}], 100000, 100000 - 20000 - o["value"], opts=[o])
    r = risk.measure(pf, bars)
    row = next(x for x in r["rows"] if x["kind"] == "options")
    lo = next(x for x in r["rows"] if x["ticker"] == "LO")
    # acts like delta shares of HI: exposure = delta x price, beta = HI's own (2)
    assert row["beta"] == 2.0 and row["delta"] == o["delta"]
    assert row["exposure"] == pytest.approx(o["delta"] * 600.0, abs=0.01)
    assert row["exposure_pct"] == round(o["delta"] * 600.0 / 100000 * 100, 1)
    assert row["weight"] == round(o["value"] / 100000 * 100, 1)        # sizes still use what it's worth
    # the headline adds up from the table: stocks at their share, options at their exposure
    assert r["beta"] == round(lo["weight"] / 100 * lo["beta"] + row["exposure_pct"] / 100 * 2.0, 2)
    # the fall: stocks scale by beta; the spread is repriced with HI down 2 x 10% = 20%
    want = round((po.unit_value(SPREAD, 480.0, 0.3) - po.unit_value(SPREAD, 600.0, 0.3)) * 2)
    assert r["shock_options_usd"] == want == row["shock_usd"]
    assert r["shock_usd"] == r["shock_stocks_usd"] + want
    assert r["shock_stocks_usd"] == round(round(lo["weight"] / 100 * lo["beta"], 2) * -0.10 * 100000)
    # a long spread can't lose more than it's worth; the straight-line delta estimate says it would
    assert -o["value"] - 1 <= want < 0
    assert r["shock_options_linear_usd"] < -o["value"]
    # ...from the row's dollar exposure and beta as shown, not the rounded 0.1%-of-account weight
    assert r["shock_options_linear_usd"] == round(row["exposure"] * row["beta"] * -0.10)
    assert r["options_measured"] == 1 and r["measured_pct"] == round((20000 + o["value"]) / 100000 * 100, 1)
    assert r["vol"] is not None  # the replay includes the option at today's delta


def test_settling_and_unmeasured_options():
    settling = _opt("HI", SPREAD, 1, 600.0, 0.3, settling=True)
    new = _opt("NEW", SPREAD, 1, 600.0, 0.3)
    r = risk.measure(_pf([], 100000, 99000, opts=[settling, new]), bars)
    s = next(x for x in r["rows"] if x["ticker"] == "HI")
    assert s["exposure"] == 0 and s["shock_usd"] == 0 and r["beta"] == 0.0
    assert r["unmeasured_options"] == ["NEW"] and r["options_measured"] == 1


def test_stats_matches_a_textbook_beta():
    spy = dict(zip(DATES[1:], SPY_R))
    st = risk.stats({d: 1.5 * x for d, x in spy.items()}, spy)
    assert st["beta"] == 1.5
    sd = math.sqrt(sum((x - sum(SPY_R) / len(SPY_R)) ** 2 for x in SPY_R) / (len(SPY_R) - 1))
    assert st["vol"] == round(1.5 * sd * math.sqrt(252) * 100, 1)
    assert risk.stats(dict(list(spy.items())[:50]), spy) is None


def test_bad_days_reads_the_tail_the_textbook_way():
    days = [f"d{i:03d}" for i in range(252)]
    pnl = [float(i) for i in range(-20, 232)]  # worst day -20, then -19, ...
    b = risk.bad_days(pnl, days, 100000)
    # 95% VaR: the 13th worst of 252 (ceil(12.6)); 97.5% ES: the mean of the worst 7 (ceil(6.3))
    assert b["var_rank"] == 13 and b["var_usd"] == 8 and b["var_pct"] == 0.01
    assert b["es_n"] == 7 and b["es_usd"] == round(sum(range(14, 21)) / 7)
    assert b["worst_usd"] == 20 and b["worst_day"] == "d000"
    assert b["es_usd"] >= b["var_usd"]
    # exactly 200 days: 5% is 10 days, 2.5% is 5 (no float rounding up to 11 / 6)
    b = risk.bad_days(pnl[:200], days[:200], 100000)
    assert b["var_rank"] == 10 and b["es_n"] == 5
    assert risk.bad_days(pnl[:50], days[:50], 100000) is None


def test_bad_days_replays_shares_in_dollars_and_reprices_options_in_full():
    from backend.v4 import practice_options as po
    pf = _pf([{"ticker": "HI", "market_value": 30000, "position_type": "long"},
              {"ticker": "LO", "market_value": 10000, "position_type": "short"}], 100000, 60000)
    r = risk.measure(pf, bars)
    hi = dict(zip(*[SERIES["HI"][0][1:], [b / a - 1 for a, b in zip(SERIES["HI"][1], SERIES["HI"][1][1:])]]))
    lo = dict(zip(*[SERIES["LO"][0][1:], [b / a - 1 for a, b in zip(SERIES["LO"][1], SERIES["LO"][1][1:])]]))
    hi = dict(list(hi.items())[-risk.WINDOW:])   # the past year: the last 252 returns
    pnl = sorted(30000 * hi[d] - 10000 * lo[d] for d in hi)
    b = r["bad_days"]
    assert b["days"] == len(pnl) == r["vol_days"]
    assert b["var_usd"] == round(-pnl[b["var_rank"] - 1])
    assert b["es_usd"] == round(-sum(pnl[: b["es_n"]]) / b["es_n"])
    assert b["worst_usd"] == round(-pnl[0])
    # a long call spread alone: every day's loss is capped at what it's worth (full repricing, not delta)
    o = _opt("HI", SPREAD, 3, 600.0, 0.3)
    r = risk.measure(_pf([], 100000, 100000 - o["value"], opts=[o]), bars)
    b = r["bad_days"]
    assert 0 < b["var_usd"] <= b["es_usd"] <= b["worst_usd"] <= o["value"] + 1
    worst = min(hi.values())
    want = (po.unit_value(SPREAD, 600.0 * (1 + worst), 0.3) - po.unit_value(SPREAD, 600.0, 0.3)) * 3
    assert b["worst_usd"] == round(-want)
    # a trade waiting for its settlement close doesn't move
    s = _opt("HI", SPREAD, 1, 600.0, 0.3, settling=True)
    r = risk.measure(_pf([{"ticker": "HI", "market_value": 10000}], 100000, 89000, opts=[s]), bars)
    assert r["bad_days"]["worst_usd"] == round(-10000 * worst)
