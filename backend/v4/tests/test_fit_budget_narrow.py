"""fit_budget narrows a spread to fit the amount set, before switching structure or saying nothing fits (2026-12-12)."""
from datetime import date

from backend.v4 import library, strategy

D = date(2026, 12, 11)


def _mk(price, ticker="NVDA"):
    return lambda s, width=None: strategy.build_trade(s, ticker, price, 0.4, D, 90, max_width=width)


def _fit(structure, direction, price, budget):
    mk = _mk(price)
    t = mk(structure)
    prefs = {"budget_usd": budget, "instrument": "options", "goal": "limited"}
    return t, strategy.fit_budget(structure, t, direction=direction, risk="moderate", prefs=prefs, build=mk, price=price)


def test_bull_call_spread_narrows_to_the_widest_that_fits():
    t, (s2, t2, why) = _fit("Bull Call Spread", "bullish", 185.0, 1000)
    assert t["capital"] > 1000 and s2 == "Bull Call Spread"
    ks = sorted(float(l["strike_price"]) for l in t2["trade_legs"])
    k0 = sorted(float(l["strike_price"]) for l in t["trade_legs"])
    assert ks[0] == k0[0] and ks[1] < k0[1]            # long strike kept, short one moved in
    assert t2["capital"] <= 1000
    wider = _mk(185.0)("Bull Call Spread", width=ks[1] - ks[0] + strategy.strike_step(185.0))
    assert wider["capital"] > 1000                      # one step wider wouldn't fit: it's the widest that does
    assert strategy.size_for_budget(t2, 185.0, 1000)["fits"]
    assert "closer together" in why and "$185/$215" in why and strategy.strikes_text(t2) in why
    assert "No version" not in why
    # economics read off the narrowed legs
    e = library.economics(t2["trade_legs"], 185.0)
    assert e["max_loss"] == t2["max_loss"] and e["max_profit"] == t2["max_profit"]


def test_every_narrowable_structure_keeps_its_near_strike():
    for structure, direction in (("Bear Put Spread", "bearish"), ("Bull Put Spread", "bullish"),
                                 ("Bear Call Spread", "bearish"), ("Iron Condor", "neutral")):
        t, (s2, t2, why) = _fit(structure, direction, 185.0, 500)
        assert s2 == structure and t2["capital"] <= 500 < t["capital"], structure
        sold = lambda tr: sorted(float(l["strike_price"]) for l in tr["trade_legs"] if l["action"] == "Sell")
        bought = lambda tr: sorted(float(l["strike_price"]) for l in tr["trade_legs"] if l["action"] == "Buy")
        if structure == "Bear Put Spread":
            assert bought(t2) == bought(t)               # the at-the-money put stays
        else:
            assert sold(t2) == sold(t)                   # the strikes sold stay, the protection moves in
        assert strategy.spread_width(t2) < strategy.spread_width(t)


def test_too_small_for_even_one_step_still_says_so():
    t, (s2, t2, why) = _fit("Bull Call Spread", "bullish", 185.0, 100)
    assert t2 is t and "No version of this idea fits" in why


def test_fits_already_or_not_a_spread_is_unchanged():
    t, (s2, t2, why) = _fit("Bull Call Spread", "bullish", 185.0, 5000)
    assert t2 is t and why == ""
    mk = _mk(185.0)
    call = mk("Long Call")
    assert strategy.narrow_to_fit("Long Call", call, build=mk, price=185.0, budget=100) is None
    assert strategy.spread_width(call) is None


def test_max_width_never_below_one_step_or_above_usual():
    mk = _mk(185.0)
    usual = strategy.spread_width(mk("Bull Call Spread"))
    assert strategy.spread_width(mk("Bull Call Spread", width=0.01)) == strategy.strike_step(185.0)
    assert strategy.spread_width(mk("Bull Call Spread", width=10_000)) == usual


def test_over_budget_note_shows_what_the_amount_is_made_of():
    # Polish 2026-12-16: "One Cash-Secured Put contract ties up about $5,418" sat over a Bull Put Spread selling the
    # $57 put, so the reader couldn't check it. Now it names the strike and the premium, which add up to the amount.
    mk = lambda s, width=None: strategy.build_trade(s, "DAL", 58.0, 0.314, date(2026, 12, 16), 30, max_width=width)
    prefs = {"budget_usd": 1000, "instrument": "options", "goal": "income"}
    for structure in ("Cash-Secured Put", "Covered Call"):
        t = mk(structure)
        leg = [l for l in t["trade_legs"] if l.get("instrument") == "option"][0]
        k, prem = float(leg["strike_price"]), float(leg["est_premium"])
        _, _, why = strategy.fit_budget(structure, t, direction="bullish", risk="moderate", prefs=prefs, build=mk, price=58.0)
        base = 100 * k if structure == "Cash-Secured Put" else 100 * 58.0
        assert abs(base - 100 * prem - t["capital"]) < 0.01            # the parts add up to the amount quoted
        assert f"${t['capital']:,.0f}" in why and f"less the ${prem * 100:,.0f}" in why
        assert (f"100 shares at {library._k(k)}" in why) if structure == "Cash-Secured Put" else (
            "100 shares at $58.00" in why and f"{library._k(k)} call collects" in why)
