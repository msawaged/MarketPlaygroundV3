"""Is 4% the market's rate? (ratecheck): the rate SPY's and QQQ's own option quotes imply through put-call parity,
on planted chains priced at a known rate with dividends. Reporting only: the app's pricing rate is untouched."""
from __future__ import annotations

import math
from datetime import date, datetime, timedelta, timezone

import pytest

from backend.v4 import db, methods, ratecheck, strategy

TODAY = date(2026, 12, 14)


@pytest.fixture(autouse=True)
def _db(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("MP_SQLITE_PATH", str(tmp_path / "t.db"))
    db.reset_for_tests()
    # most tests check the fit itself; the allowance for the correction's own error is tested on its own below
    monkeypatch.setattr(ratecheck, "MODEL_ERR", 0.0)
    yield


def _bs(kind, s, k, t, r, q, vol):
    """European Black-Scholes-Merton with a dividend yield q (parity holds exactly)."""
    sq = vol * math.sqrt(t)
    d1 = (math.log(s / k) + (r - q + 0.5 * vol * vol) * t) / sq
    d2 = d1 - sq
    n = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))  # noqa: E731
    if kind == "call":
        return s * math.exp(-q * t) * n(d1) - k * math.exp(-r * t) * n(d2)
    return k * math.exp(-r * t) * n(-d2) - s * math.exp(-q * t) * n(-d1)


DIVS = [{"ex_date": TODAY + timedelta(days=4), "rate": 1.9, "special": False},
        {"ex_date": TODAY + timedelta(days=95), "rate": 1.9, "special": False}]


def _chain(spot, r, q=0.013, exps=(30, 58, 93), step=1.0, half_gap=0.02, stale=None, wide=False, american=False,
           divs=None):
    """Calls and puts at every `step` strike within 5% of spot, quoted mid +/- half_gap; `stale` = a strike whose
    call quote is 3 dollars off; `wide` = every quote 40% wide (unusable). american: priced like listed SPY options,
    Black-Scholes on the price less the cash dividends `divs` plus the binomial tree's early-exercise premium (q off)."""
    rows = []
    for d in exps:
        e = TODAY + timedelta(days=d)
        t = d / 365.0
        due = [x for x in divs or [] if TODAY < x["ex_date"] <= e]
        s_ex = spot - sum(x["rate"] * math.exp(-r * (x["ex_date"] - TODAY).days / 365.0) for x in due)
        k = math.floor(spot * 0.95)
        while k <= spot * 1.05:
            for kind in ("call", "put"):
                vol = 0.2 + 0.1 * (spot - k) / spot
                if american:
                    m = _bs(kind, s_ex, k, t, r, 0.0, vol) + strategy.early_exercise_premium(
                        spot, k, t, vol, kind, due, TODAY, steps=ratecheck.TREE_STEPS, rate=r)
                else:
                    m = _bs(kind, spot, k, t, r, q, vol)
                if stale is not None and k == stale and kind == "call":
                    m += 3.0
                g = 0.2 * m if wide else half_gap
                rows.append({"type": kind, "strike": float(k), "expiration": e, "bid": round(m - g, 2),
                             "ask": round(m + g, 2), "iv": vol})
            k += step
    return rows


def _fetch(chains):
    def chain(u, spot, mid, days=0, band=0.0):
        lo, hi = mid - timedelta(days=days), mid + timedelta(days=days)
        return [x for x in chains[u] if lo <= x["expiration"] <= hi and abs(x["strike"] / spot - 1) <= band]
    return chain


PRICES = {"SPY": 680.0, "QQQ": 610.0}
def _am(*a, **k):
    return _chain(*a, american=True, divs=DIVS, **k)


years = lambda e: (e - TODAY).days / 365.0  # noqa: E731


def test_parity_recovers_the_rate_with_dividends_and_skew():
    rows = [x for x in _chain(680.0, 0.0375) if x["expiration"] == TODAY + timedelta(days=58)]
    got = ratecheck.implied_rate(rows, 58 / 365.0, 680.0)
    assert got and abs(got["rate"] - 0.0375) < 0.0006      # quotes rounded to the cent
    assert got["strikes"] >= 50


def test_a_stale_quote_is_dropped_and_wide_or_sparse_quotes_give_nothing():
    rows = [x for x in _chain(680.0, 0.0375, stale=690.0) if x["expiration"] == TODAY + timedelta(days=93)]
    got = ratecheck.implied_rate(rows, 93 / 365.0, 680.0)
    assert got and abs(got["rate"] - 0.0375) < 0.0006
    wide = [x for x in _chain(680.0, 0.0375, wide=True) if x["expiration"] == TODAY + timedelta(days=93)]
    assert ratecheck.implied_rate(wide, 93 / 365.0, 680.0) is None
    few = [x for x in rows if 676 <= x["strike"] <= 681]
    assert ratecheck.implied_rate(few, 93 / 365.0, 680.0) is None


def test_run_blends_both_underlyings_and_skips_near_expirations():
    chains = {"SPY": _am(680.0, 0.037, exps=(7, 30, 58, 93)), "QQQ": _am(610.0, 0.039, exps=(30, 93, 150))}
    out = ratecheck.run(_fetch(chains), lambda u: PRICES[u], years, TODAY, lambda u: DIVS)
    spy, qqq = out["per"]
    assert [x["days"] for x in spy["expirations"]] == [30, 58, 93]   # 7 days is too short
    assert [x["days"] for x in qqq["expirations"]] == [30, 93]        # 150 days is past MAX_DAYS
    assert abs(spy["rate"] - 0.037) < 0.0005 and abs(qqq["rate"] - 0.039) < 0.0005
    assert 0.037 <= out["rate"] <= 0.039
    assert out["used"] == strategy.RISK_FREE
    # pricing at the higher flat rate makes a call dearer and the odds of a close above today's price higher
    assert out["effect"]["call_pct"] > 0 and out["effect"]["odds_pts"] > 0


def test_price_effect_matches_black_scholes():
    e = ratecheck.price_effect(0.035, 0.04, vol=0.2, days=30)
    t = 30 / 365.0
    c_used, c_mkt = _bs("call", 100, 100, t, 0.04, 0, 0.2), _bs("call", 100, 100, t, 0.035, 0, 0.2)
    assert abs(e["call_pct"] - (c_used / c_mkt - 1) * 100) < 0.01
    assert ratecheck.price_effect(0.04, 0.04)["call_pct"] == 0


def test_store_keeps_the_last_good_report_and_methods_shows_the_summary(monkeypatch):
    chains = {"SPY": _am(680.0, 0.037), "QQQ": _am(610.0, 0.039)}
    good = ratecheck.store(ratecheck.run(_fetch(chains), lambda u: PRICES[u], years, TODAY, lambda u: DIVS))
    bad = ratecheck.store(ratecheck.run(_fetch({"SPY": [], "QQQ": []}), lambda u: PRICES[u], years, TODAY, lambda u: DIVS))
    assert bad["rate"] == good["rate"] and bad["last_error"]["error"]
    s = methods.facts()["ratecheck"]
    assert s["day"] == "2026-12-14" and s["used"] == strategy.RISK_FREE
    assert [p["underlying"] for p in s["per"]] == ["SPY", "QQQ"]
    assert s["per"][0]["n"] == 3 and s["per"][0]["min_days"] == 30 and s["per"][0]["max_days"] == 93
    assert s["per"][0]["raw"] < s["per"][0]["rate"] - 0.02     # the page can say what the raw quotes read


def test_due_once_a_trading_day_while_open():
    ny = datetime(2026, 12, 14, 12, 5)
    assert ratecheck.due(ny, open_now=False) == "market closed"
    assert ratecheck.due(datetime(2026, 12, 14, 10, 5), open_now=True).startswith("before")
    assert ratecheck.due(ny, open_now=True) is None
    ratecheck.store({"at": datetime.now(timezone.utc).isoformat(), "day": "2026-12-14", "rate": 0.038, "per": []})
    assert ratecheck.due(ny, open_now=True) == "already checked today"
    assert ratecheck.due(datetime(2026, 12, 15, 12, 5), open_now=True) is None


def test_the_app_still_prices_at_its_flat_rate():
    assert strategy.RISK_FREE == 0.04   # the check reports; it never changes the pricing rate


def test_a_failed_run_says_where_each_expiration_fell_short():
    """2026-12-14: the first live runs stored 'expirations: []' for SPY and QQQ and nothing about why. Now each
    underlying keeps how many quotes came back and, per skipped expiration, the counts that fell short."""
    spy = _am(680.0, 0.037, exps=(30,), wide=True) + [
        x for x in _am(680.0, 0.037, exps=(58,)) if 676 <= x["strike"] <= 681]
    out = ratecheck.run(_fetch({"SPY": spy, "QQQ": []}), lambda u: PRICES[u], years, TODAY, lambda u: DIVS)
    assert out["error"]
    s, q = out["per"]
    assert s["fetched"] > 0 and s["n_skipped"] == 2 and not s["feed_failed"]
    wide, few = s["skipped"]
    assert wide["days"] == 30 and wide["pairs"] == 0 and wide["loose"] == wide["quotes"] > 0
    assert few["days"] == 58 and 0 < few["pairs"] < ratecheck.MIN_STRIKES and few["loose"] == 0
    assert "tight" in few["why"]
    assert q["fetched"] == 0 and q["skipped"] == []
    # a usable run keeps the same fields, and the page's summary is unchanged
    ok = ratecheck.run(_fetch({"SPY": _am(680.0, 0.037), "QQQ": _am(610.0, 0.039)}), lambda u: PRICES[u],
                       years, TODAY, lambda u: DIVS)
    assert ok["per"][0]["n_skipped"] == 0 and ok["rate"]


def test_american_quotes_read_low_until_early_exercise_comes_off():
    """2026-12-14: live SPY read -8% to -21% from the raw mids. American puts deep in the money carry early-exercise
    value that bends call-minus-put down at high strikes; the tree's premium, taken off each mid at the rate being
    solved for, gives the rate back."""
    chains = {"SPY": _am(680.0, 0.04, exps=(32, 74)), "QQQ": _am(610.0, 0.04, exps=(32,))}
    out = ratecheck.run(_fetch(chains), lambda u: PRICES[u], years, TODAY, lambda u: DIVS)
    spy = out["per"][0]
    assert abs(spy["rate"] - 0.04) < 0.0015 and abs(out["rate"] - 0.04) < 0.0015
    assert spy["raw"] < 0.04 - 0.03                    # the uncorrected reading is points too low
    raw = ratecheck.measure("SPY", _fetch(chains), lambda u: PRICES[u], years, TODAY, lambda u: DIVS, american=False)
    assert raw["rate"] < 0.01 and "raw" not in raw["expirations"][0]
    # the premium the correction uses runs at the rate passed, not the app's flat one
    lo = strategy.early_exercise_premium(680, 700, 0.2, 0.2, "put", rate=0.01)
    hi = strategy.early_exercise_premium(680, 700, 0.2, 0.2, "put", rate=0.06)
    assert 0 < lo < hi


def test_a_check_that_never_read_a_rate_says_so_with_how_uncertain_it_was():
    """Like the first live runs: every expiration's reading too uncertain. /methods gets 'unread' and the typical
    standard error instead of nothing."""
    rows = _am(680.0, 0.04, exps=(32, 74))
    for i, r in enumerate(rows):  # scatter the calls by +/- 40 cents, strike by strike
        if r["type"] == "call":
            j = 0.4 if int(r["strike"]) % 3 == 0 else -0.4 if int(r["strike"]) % 3 == 1 else 0.0
            r["bid"], r["ask"] = r["bid"] + j, r["ask"] + j
    out = ratecheck.store(ratecheck.run(_fetch({"SPY": rows, "QQQ": []}), lambda u: PRICES[u], years, TODAY,
                                        lambda u: DIVS))
    assert out["error"] and out["per"][0]["n_skipped"] == 2
    assert all(x["why"] == "too noisy" for x in out["per"][0]["skipped"])
    s = methods.facts()["ratecheck"]
    assert s["unread"] and s["day"] == out["day"] and s["typical_se"] > ratecheck.MAX_SE and s["max_se"] == 0.01


def test_a_big_early_exercise_correction_counts_against_the_one_point_bar(monkeypatch):
    """Live Dec 14 19:13: the correction moved SPY's readings 16-24 points (to +4..+8%), and two passed on the fit's
    noise alone with a blended 7.6%. A share of the move now counts as error, so a big correction can't pass, and the
    page gets the corrected readings' range instead of a rate."""
    monkeypatch.setattr(ratecheck, "MODEL_ERR", 0.15)
    out = ratecheck.store(ratecheck.run(_fetch({"SPY": _am(680.0, 0.04, exps=(32, 74)), "QQQ": []}),
                                        lambda u: PRICES[u], years, TODAY, lambda u: DIVS))
    assert out["error"]
    for x in out["per"][0]["skipped"]:
        assert x["fit_se"] < ratecheck.MAX_SE <= x["se"]
        assert abs(x["se"] - 0.15 * abs(x["rate"] - x["raw"])) < x["fit_se"] + 1e-5
    s = methods.facts()["ratecheck"]
    assert s["unread"] and s["typical_move"] > 0.05
    (rng,) = s["ranges"]
    assert rng["underlying"] == "SPY" and rng["n"] == 2 and 0.035 < rng["low"] <= rng["high"] < 0.045
    assert ratecheck.KEY == "ratecheck:v2"
