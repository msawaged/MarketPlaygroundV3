"""strategy.vol_context: a live option card's implied vol beside the stock's own past volatility (display only)."""
import math
from datetime import date

from backend.v4 import market, strategy

AS_OF = date(2026, 12, 15)


def _card(vol=0.42, src="implied", exp="2027-01-15"):
    return {"vol": vol, "vol_source": src,
            "trade_legs": [{"instrument": "option", "action": "Buy", "option_type": "Call", "strike_price": 185,
                            "expiration": exp, "quantity": 1},
                           {"instrument": "option", "action": "Sell", "option_type": "Call", "strike_price": 200,
                            "expiration": exp, "quantity": 1}]}


def test_moves_and_ratio():
    vc = strategy.vol_context(_card(), 185.0, AS_OF, 0.38, 0.35, history_days=500)
    assert vc["days"] == 31 and vc["expiration"] == "2027-01-15"
    assert math.isclose(vc["move_implied"], round(0.42 * math.sqrt(31 / 365), 4))
    assert math.isclose(vc["move_past"], round(0.35 * math.sqrt(31 / 365), 4))
    assert math.isclose(vc["ratio"], 1.2)
    assert vc["implied"] == 0.42 and vc["past20"] == 0.38 and vc["past60"] == 0.35 and vc["price"] == 185.0


def test_per_strike_cards_count_too():
    assert strategy.vol_context(_card(src="implied_strike"), 185.0, AS_OF, 0.38, 0.35, 500) is not None


def test_nothing_to_compare():
    assert strategy.vol_context(_card(src="historical"), 185.0, AS_OF, 0.38, 0.35, 500) is None  # priced at past vol
    assert strategy.vol_context(_card(), 185.0, AS_OF, 0.38, 0.35, history_days=40) is None    # under 60 sessions
    assert strategy.vol_context(_card(), 185.0, AS_OF, 0.38, 2.5, 500) is None                  # clamped value
    assert strategy.vol_context(_card(), 185.0, AS_OF, 0.38, None, 500) is None
    shares = {"vol": 0.4, "vol_source": "implied", "trade_legs": [{"instrument": "stock", "action": "Buy"}]}
    assert strategy.vol_context(shares, 185.0, AS_OF, 0.38, 0.35, 500) is None
    vc = strategy.vol_context(_card(), 185.0, AS_OF, 0.05, 0.35, 500)   # a clamped 20-day reading is dropped alone
    assert vc and vc["past20"] is None


def test_past_vol_is_the_annualized_sample_sd_of_log_returns():
    # alternating +1% / -1% log moves: sample sd ~0.01 a day, ~15.9% a year at sqrt(252)
    closes = [100.0]
    for k in range(80):
        closes.append(closes[-1] * math.exp(0.01 if k % 2 == 0 else -0.01))
    v = market.realized_vol(closes, len(closes) - 1, 60)
    rets = [0.01 if k % 2 == 0 else -0.01 for k in range(80)][-60:]
    m = sum(rets) / 60
    sd = math.sqrt(sum((r - m) ** 2 for r in rets) / 59)
    assert math.isclose(v, sd * math.sqrt(252), rel_tol=1e-9)
