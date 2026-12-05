"""'fund' vs 'stock' as the reader sees it: companies whose names say Trust are not funds (live Dec 4: Moving now
showed Digital Realty Trust as "fund -1.1% today")."""
from backend.v4 import market, movers

FUNDS = ["SPDR S&P 500 ETF Trust", "Invesco QQQ Trust, Series 1", "Invesco DB Agriculture Fund",
         "United States Natural Gas Fund, LP Unit", "WisdomTree Trust WisdomTree Cloud Computing Fund",
         "Invesco CurrencyShares Japanese Yen Trust", "Fidelity Wise Origin Bitcoin Fund", "iShares Gold Trust",
         "PIMCO 25+ Year Zero Coupon U.S. Treasury Index Exchange-Traded Fund", "Vanguard Total Stock Market ETF",
         "First Trust NASDAQ Clean Edge Smart Grid Infrastructure Index Fund", "ProShares UltraPro QQQ"]
COMPANIES = ["Digital Realty Trust, Inc.", "Vornado Realty Trust", "Essex Property Trust, Inc", "Camden Property Trust",
             "Invesco LTD", "First Industrial Realty Trust, Inc.", "Northern Trust Corporation Common Stock",
             "Independence Realty Trust Inc.", "NVIDIA Corporation Common Stock", "Truist Financial Corporation",
             "Trustmark Corporation"]


def test_funds_and_trust_named_companies():
    assert [n for n in FUNDS if not market.looks_like_fund(n)] == []
    assert [n for n in COMPANIES if market.looks_like_fund(n)] == []


def test_cached_answer_corrects_a_card_stored_as_fund(monkeypatch):
    monkeypatch.setitem(market._asset_cache, "DLR", {"symbol": "DLR", "name": "Digital Realty Trust, Inc.", "is_etf": True})
    monkeypatch.setitem(market._asset_cache, "XLE", {"symbol": "XLE", "name": "Energy Select Sector SPDR Fund", "is_etf": True})
    assert movers._fund_label({"ticker": "DLR", "fund": True}) is False
    assert movers._fund_label({"ticker": "XLE", "fund": False}) is True
    assert movers._fund_label({"ticker": "ZZZQ", "fund": True}) is True  # not cached: the stored flag stands
