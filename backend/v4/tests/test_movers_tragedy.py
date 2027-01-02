"""Moving now never offers a tragedy as something to invest in (live Dec 19, 2026: a mine blast with 50 dead)."""
import json

from backend.v4 import db, movers

MINE = {"headline": "Fatal Mine Explosion at Eastern Coalfields", "created_at": "2026-12-19T15:31:37Z",
        "summary": "A massive explosion at an Eastern Coalfields mine in Asansol, West Bengal, has resulted in at least 50 "
                   "fatalities, with rescue operations ongoing.",
        "hunch": "Coal prices will climb as mine accidents tighten Indian coal supply.",
        "companies": [{"ticker": "BTU", "direction": "up", "why": "Higher coal prices"}]}
CHIPS = {"headline": "Micron Announces $25 Billion Investment in New York", "summary": "", "created_at": "2026-12-19T15:00:00Z",
         "hunch": "Memory chip supply will grow.", "companies": [{"ticker": "MU", "direction": "up", "why": "More capacity"}]}


def test_tragedies_are_recognised():
    for h in ("Fatal Mine Explosion at Eastern Coalfields", "At least 50 dead", "Plane Crash Kills 120 Passengers in Peru",
              "Factory fire kills at least 12 in Dhaka", "Three workers killed at Tesla supplier plant",
              "Deadly Factory Fire Halts Output", "Death toll rises after Turkey earthquake",
              "Dozens killed as storm hits Gulf Coast", "Two miners died in Chile copper mine collapse",
              "Rescuers search for trapped miners"):
        assert movers.is_tragedy({"headline": h}), h


def test_ordinary_news_is_not():
    for h in ("Waymo Says Robotaxis Cut Fatal Crashes by 80%", "Regulators kill Kroger deal", "FTC Kills Two Mergers",
              "Keytruda Combination Reduces Risk of Death in Bladder Cancer", "Heart disease causes 700,000 deaths a year",
              "New filter kills 99% of bacteria", "Vaccine prevented 2 million deaths, study finds",
              "ERCOT Confirms Inclusion of Canaan's 1 GW Duval County Power Project in Batch Zero",
              "Barrick Mining Evacuates Personnel from Reko Diq Mine Following Militant Attack",
              "Swiss Re Institute Reports Global Insured Natural Catastrophe Losses for 2026",
              "Suncor Energy Confirms Steam Leak at Firebag Oil Sands Site", "Google Killed Three Products This Year",
              "Dead inventory weighs on Nike", "UPS Orders 20 Boeing 777 and 777-8 Freighters"):
        assert not movers.is_tragedy({"headline": h}), h


def test_a_tragedy_is_left_out_of_the_feed_the_archive_and_a_rebuild(monkeypatch):
    assert movers._shown([MINE, CHIPS]) == [CHIPS]  # feed, search, stories and the morning push all read through this
    db.execute("DELETE FROM kv_cache WHERE k = ?", (movers.ARCHIVE_KEY,))
    db.execute("INSERT INTO kv_cache (k, v, created_at) VALUES (?,?,?)", (movers.ARCHIVE_KEY, json.dumps([MINE, CHIPS]), "x"))
    assert [it["headline"] for it in movers.archived()] == [CHIPS["headline"]]
    db.execute("DELETE FROM kv_cache WHERE k = ?", (movers.ARCHIVE_KEY,))
    # a rebuild drops it even when Claude keeps it, and with no Claude at all; it isn't carried over either
    news = [dict(MINE, symbols=["BTU"]), dict(CHIPS, symbols=["MU"])]
    ai = {i: {"keep": True, "hunch": n["hunch"], "why": "w", "companies": n["companies"]} for i, n in enumerate(news)}
    assert [it["headline"] for it in movers._items(news, ai)] == [CHIPS["headline"]]
    assert [it["headline"] for it in movers._items(news, None)] == [CHIPS["headline"]]
    monkeypatch.setattr(movers, "_warm", lambda items: None)
    monkeypatch.setattr(movers, "_news_age_hours", lambda it: 1.0)
    assert [it["headline"] for it in movers._carry([], [MINE, CHIPS])] == [CHIPS["headline"]]


def test_deaths_are_never_the_hook():
    assert movers._hook("At least 50 dead", MINE["summary"]) == ""
    assert movers._hook("$25 billion", CHIPS["headline"]) != ""
    assert "tragedy" in movers.PROMPT and "Never deaths or injuries" in movers.STORY_PROMPT


def test_story_cards_keep_to_the_article():
    # live 2027-01-02: a BYD story invented "Europe's biggest", a copper tariff in force read "about to"
    p = movers.STORY_PROMPT
    assert "only facts written in the headline or summary" in p and '"about to"' in p
    assert movers.STORY_KEY == "story:v2:"  # old stories were written without the rule, so they are rewritten
    from backend.v4 import customstory
    assert "only facts written in the headline or summary" in customstory.CUSTOM_PROMPT
