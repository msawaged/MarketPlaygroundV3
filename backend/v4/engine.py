"""
v4 belief engine — the flow for every belief, from any user or the seeder:

  1. Pull what the system has learned from all users (similar beliefs, ticker
     track records).
  2. ONE Claude call: interpret the belief, propose candidate tickers.
  3. Validate every candidate against Alpaca (real, tradable, has prices).
  4. Score: Claude's score + graded track record + neural network (when it
     has earned a say).
  5. Rules pick the trade structure; graded results can shift the rules.
  6. Save everything so it can be graded and learned from.

Returns the same response shape the existing frontend reads, plus a `picks`
list with the alternatives.
"""
from __future__ import annotations

import os
import hashlib
import re
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional

from . import calibration, db, interpreter, learning, lineages, market, names, nn, research, strategy

SHOW_TOP = 3


def card_vol(ticker: str, price: float, entry: date, horizon_days: int, hist_vol: float, live: bool) -> tuple[float, str]:
    """Volatility for pricing an options card: the market's implied volatility near the card's expiry and the
    money when we can get it (what the contracts actually cost), else the stock's 60-day historical volatility.
    Implied usually sits above historical, so pricing with historical makes buying options look cheaper than it is."""
    if live and os.getenv("ALPACA_API_KEY"):
        try:
            iv = market.option_iv(ticker, "call", float(price), strategy.pick_expiry(entry, horizon_days))
            if iv:
                return float(iv), "implied"
        except Exception:
            pass
    return float(hist_vol), "historical"
CACHE_HOURS = 24  # the same question gets the same companies all day


class BeliefError(ValueError):
    pass


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9$%.\s]", " ", text.lower())).strip()


class BudgetError(BeliefError):
    """Today's cap on Claude calls was reached (protects the bill from scripts and runaway use)."""


def _bump(key: str) -> int:
    row = db.query_one("SELECT v FROM kv_cache WHERE k = ?", (key,))
    n = int(row["v"]) + 1 if row and str(row["v"]).isdigit() else 1
    db.execute("DELETE FROM kv_cache WHERE k = ?", (key,))
    db.execute("INSERT INTO kv_cache (k, v, created_at) VALUES (?,?,?)", (key, str(n), datetime.now(timezone.utc).isoformat()))
    return n


def _spend_guard(user_id: str) -> None:
    """Caps on fresh Claude calls from people (cached repeats and the practice feed don't count):
    MP_DAILY_CLAUDE_CAP for everyone together per day (default 1500, roughly a few dollars),
    MP_USER_DAILY_CAP per person per day (default 60)."""
    day = market.today().isoformat()
    cap_all = int(os.getenv("MP_DAILY_CLAUDE_CAP", "1500"))
    cap_user = int(os.getenv("MP_USER_DAILY_CAP", "60"))
    total = db.query_one("SELECT v FROM kv_cache WHERE k = ?", (f"claude_calls:{day}",))
    if cap_all > 0 and total and str(total["v"]).isdigit() and int(total["v"]) >= cap_all:
        raise BudgetError("MarketPlayground is very busy today and hit its beta limit. Please try again tomorrow.")
    if cap_user > 0 and user_id and user_id != "anonymous":
        mine = db.query_one("SELECT v FROM kv_cache WHERE k = ?", (f"claude_calls:{day}:{user_id}",))
        if mine and str(mine["v"]).isdigit() and int(mine["v"]) >= cap_user:
            raise BudgetError("You've explored a lot of ideas today! Fresh ideas reset tomorrow; repeats still work.")
        _bump(f"claude_calls:{day}:{user_id}")
    _bump(f"claude_calls:{day}")


def _cached_interpretation(norm: str, risk: str) -> Optional[tuple[dict, dict]]:
    key = hashlib.sha1(f"{norm}|{risk}".encode()).hexdigest()  # risk carries the prefs too (see process_belief)
    row = db.query_one("SELECT v, created_at FROM kv_cache WHERE k = ?", (key,))
    if not row:
        return None
    if datetime.fromisoformat(row["created_at"]) < datetime.now(timezone.utc) - timedelta(hours=CACHE_HOURS):
        return None
    v = db.loads(row["v"])
    return v["interp"], {**v["usage"], "cost_usd": 0.0, "cached": True}


def _store_interpretation(norm: str, risk: str, interp: dict, usage: dict) -> None:
    key = hashlib.sha1(f"{norm}|{risk}".encode()).hexdigest()
    now = datetime.now(timezone.utc).isoformat()
    db.execute("DELETE FROM kv_cache WHERE k = ?", (key,))
    db.execute("INSERT INTO kv_cache (k, v, created_at) VALUES (?,?,?)",
               (key, db.dumps({"interp": interp, "usage": usage}), now))


# A practice call dated in the past is only fair if the ticker's history is that company's. A reused ticker pastes a
# new issuer's (reverse-split-adjusted) history over the old dates, e.g. PARA at $215,128 in Dec 2023 vs ~$3 today.
IMPLAUSIBLE_RATIO = 200.0


def _plausible_history(ticker: str, entry_price: float) -> bool:
    try:
        _, closes = market.daily_closes(ticker)
    except Exception:
        return True
    last = float(closes[-1]) if closes else 0.0
    if last <= 0 or not entry_price or entry_price <= 0:
        return True
    r = float(entry_price) / last
    return 1.0 / IMPLAUSIBLE_RATIO <= r <= IMPLAUSIBLE_RATIO


def _levels(ticker: str):
    """Key price levels from where the stock actually traded over ~6 months (volume profile, daily bars)."""
    try:
        vp = market.volume_profile(ticker)
    except Exception:
        return None
    if not vp:
        return None
    return {"poc": round(vp["poc"], 2), "vah": round(vp["vah"], 2), "val": round(vp["val"], 2),
            "close": round(vp["close"], 2), "rvol": round(vp["rvol"], 2), "sessions": vp["window"]}


def _trend(ticker: str):
    """MuLine (MuLabs' trend line) for the pick card: which way it points, since when, how choppy, versus a plain
    20-day average, plus the last ~3 months for the mini chart."""
    try:
        t = market.trend_state(ticker, chart=True)
    except Exception:
        return None
    if not t:
        return None
    return {k: t[k] for k in ("dir", "age", "flips", "as_of", "sma_dir", "sma_age", "sma_flips", "params", "chart", "volume_aware")} | {
        "close": round(t["close"], 2), "line": round(t["line"], 2), "dist": round(t["dist"], 4), "slope5": round(t["slope5"], 4)}


def _champion():
    try:
        return lineages.champion()
    except Exception:  # never let the lineages break a belief
        return None


def drop_same_side(cands: list[dict], avoid: set) -> list[dict]:
    """The candidates an opposite view ("I don't think <hunch>") may keep, given the hunch's (ticker, direction) picks.
    1. A stock bet the same way on both sides is dropped.
    2. If what's left bets only the hunch's main direction (most of its up/down picks), the opposite has no side of
       its own and those picks go too ("Bitcoin's selloff may signal a longer crypto downturn" -> crypto down; its
       opposite -> QQQ down). An opposite with any pick the other way keeps its winners and losers ("AI firms won't
       pay publishers" -> publishers down, META up). Volatility picks are never dropped."""
    def directional(c):
        return c.get("direction") in ("bullish", "bearish")
    out = [c for c in cands if not directional(c) or (str(c.get("ticker", "")).upper(), c["direction"]) not in avoid]
    ups = sum(1 for _, d in avoid if d == "bullish")
    downs = sum(1 for _, d in avoid if d == "bearish")
    main = "bullish" if ups > downs else "bearish" if downs > ups else None
    left = {c["direction"] for c in out if directional(c)}
    if main and left == {main}:
        out = [c for c in out if not directional(c)]
    return out


def process_belief(
    belief: str,
    user_id: str = "anonymous",
    risk_profile: str = "moderate",
    *,
    as_of: Optional[date] = None,
    source: str = "user",
    model: Optional[str] = None,
    claude_client: Any = None,
    prefs: Optional[dict] = None,
    avoid: Optional[set] = None,
    against: Optional[set] = None,
) -> dict:
    """avoid: (ticker, direction) pairs to leave out. The news seeder passes the picks of a hunch when it learns the
    hunch's opposite ("I don't think ..."): a stock bet the same way on both sides of one story is a misread, not a
    view, and would teach the brain that both sides mean the same thing.
    against: (ticker, direction) bets never to make, plainly dropped (none of avoid's opposite-view rules). A custom
    story passes the other side of its own "who it moves" read: its story says ALB gains if the hunch is right, so a
    bet that ALB falls would contradict the card right above it."""
    belief = (belief or "").strip()
    if not belief:
        raise BeliefError("Belief is required")
    if len(belief) > 1000:
        raise BeliefError("Belief is too long (max 1000 characters)")
    risk_profile = (risk_profile or "moderate").lower()
    if risk_profile not in ("conservative", "moderate", "aggressive"):
        risk_profile = "moderate"
    backfill = as_of is not None and as_of < market.today()
    as_of = as_of or market.today()
    norm = _norm(belief)

    # 1-2. learned context + one Claude call (live requests reuse a recent identical interpretation)
    prefs = strategy.normalize_prefs(prefs)
    cache_key = (f"p4|{risk_profile}|{prefs['instrument']}|{prefs['goal']}"  # p2: direction-first prompt
                 + (f"|b{prefs['budget_usd']:.0f}|h{prefs['horizon_days']}" if prefs.get("budget_usd") or prefs.get("horizon_days") else ""))
    # The companies a belief affects don't depend on how you trade it: the same question reuses the same
    # interpretation across Shares / Options / AI and risk levels; only the strategies are re-chosen below.
    same_q_key = "p4|any"
    cached = None if backfill else (_cached_interpretation(norm, cache_key) or _cached_interpretation(norm, same_q_key))
    if cached:
        interp, usage = cached
    else:
        if source == "user":
            _spend_guard(user_id)
        context = learning.build_context(belief)
        try:
            context["regime"] = market.regime(as_of if backfill else None)
        except Exception:
            pass
        interp, usage = interpreter.interpret(
            belief, risk_profile, as_of=as_of if backfill else None,
            context=context, model=model, client=claude_client, prefs=prefs,
        )
        if not backfill:
            _store_interpretation(norm, cache_key, interp, usage)
            _store_interpretation(norm, same_q_key, interp, usage)

    if prefs.get("horizon_days") and not backfill:  # their timeline wins over the AI's guess
        interp = {**interp, "ai_horizon_days": interp.get("horizon_days"), "horizon_days": prefs["horizon_days"]}
    belief_id = f"b-{uuid.uuid4().hex[:16]}"
    now = datetime.now(timezone.utc).isoformat()
    base = {
        "belief_id": belief_id, "user_id": user_id, "risk_profile": risk_profile,
        "interpretation": {k: interp.get(k) for k in ("summary", "causal_chain", "themes", "horizon_days", "conviction", "direction",
                                                      "wrong_if", "exit_rule", "clarify_question", "clarify_options")},
        "engine": "v4", "usage": usage, "prefs": prefs,
    }

    if not interp.get("is_market_belief") or not interp.get("candidates"):
        return {**base, "strategy": None, "picks": [], "valid": False,
                "error": "not_a_market_belief",
                "reason": interp.get("note") or "I couldn't find a market angle in that. Try describing what you think will grow, shrink, or change."}

    # 3. validate candidates
    # SPY is priced at the same moment as the picks so the "vs the market" grade compares like with like,
    # whatever hour the belief comes in (before the open, after the close, weekends).
    spy_entry: Optional[float] = None
    spy_day: Optional[str] = None
    if not backfill:
        try:
            spy_entry = float(market.latest_price("SPY"))
            spy_day = market.last_trade_day("SPY")
        except Exception:
            spy_entry = None
    cands = interp["candidates"]
    if avoid:
        cands = drop_same_side(cands, avoid)
        if not cands:
            return {**base, "strategy": None, "picks": [], "valid": False, "error": "same_side_as_original",
                    "reason": "Every idea for this opposite view bet the same way as the original view, so it was skipped."}
    if against:
        cands = [c for c in cands if (str(c.get("ticker", "")).upper(), c.get("direction")) not in against]
        if not cands:
            return {**base, "strategy": None, "picks": [], "valid": False, "error": "against_story",
                    "reason": "Every idea bet the opposite way to the story's own read of these companies."}
    valid: list[dict] = []
    name_mismatch: list[dict] = []  # ticker isn't the company the idea names (reused ticker or a misread)
    inverse: list[str] = []  # short/bear funds bet the view's own way: see the note below
    for rank, c in enumerate(cands):
        try:
            info = market.asset_info(c["ticker"])
            if not info:
                continue
            # An inverse fund flips the idea's sign: "bearish SOXS" on a chips-down view bets chips UP, and as a
            # same-direction pick it LEADS the belief (see _leads below). Real-time calls to Dec 2 2026: shown inverse
            # funds bet the same way as their view won 0 of 12 (7-day vs S&P avg -6.2%, 6 of them the #1),
            # while the rest (e.g. bullish SH on "stocks will crash") won 8 of 13 (+1.9%). Those stay.
            if interp.get("direction") in ("bullish", "bearish") and c.get("direction") == interp.get("direction") \
                    and market.is_inverse_fund(info.get("name", "")):
                inverse.append(c["ticker"])
                continue
            if not names.same_company(c.get("name", ""), info.get("name", ""), c["ticker"]):
                name_mismatch.append({"ticker": c["ticker"], "meant": c.get("name", ""), "is": info.get("name", "")})
                continue
            entry_date, price = market.price_on(c["ticker"], as_of if backfill else None)
            if backfill and not _plausible_history(c["ticker"], price):
                name_mismatch.append({"ticker": c["ticker"], "meant": c.get("name", ""), "is": "implausible price history"})
                continue
            feats = market.features(c["ticker"], as_of)
        except market.MarketDataError:
            continue
        valid.append({**c, "rank": rank, "info": info, "entry_date": entry_date, "price": price, "mkt": feats})
    if inverse:
        base["inverse_skipped"] = inverse
    if name_mismatch:
        base["name_mismatch"] = name_mismatch
        print(f"[engine] name_mismatch: {name_mismatch}")
    if not valid:
        return {**base, "strategy": None, "picks": [], "valid": False, "error": "no_tradable_tickers",
                "reason": "None of the suggested tickers could be verified as tradable right now. Try rephrasing the belief."}

    # 4. score
    records = [
        nn.make_features(
            belief_text=belief, themes=interp["themes"], core_direction=interp["direction"],
            horizon_days=interp["horizon_days"], conviction=interp["conviction"], cand=v,
            market=v["mkt"], rank=v["rank"], n_cands=len(cands), is_etf=v["info"]["is_etf"], backfill=backfill,
        )
        for v in valid
    ]
    for i, v in enumerate(valid):
        records[i]["claude_name"] = str(v.get("name") or "")[:120]  # the company meant, kept next to Alpaca's name
    preds, w, model_id = nn.predict(records)
    stats = {s["ticker"]: s for s in learning.ticker_stats(interp["themes"], [v["ticker"] for v in valid])}
    claude_parts = [v["score"] + learning.ticker_adjustment(stats.get(v["ticker"]), v.get("direction", "bullish")) for v in valid]
    # what people see: track records from real people's beliefs only (never the practice feed)
    shown_stats = {s["ticker"]: s for s in learning.ticker_stats(interp["themes"], [v["ticker"] for v in valid], real_only=True)}
    nn_parts = nn.on_claude_scale(preds, claude_parts) if preds else claude_parts
    for i, v in enumerate(valid):
        v["features"] = records[i]
        v["nn_score"] = preds[i] if preds else None
        v["final_score"] = (1 - w) * claude_parts[i] + w * nn_parts[i]
        v["track"] = shown_stats.get(v["ticker"])
    # Ranker v2: a model refit on every graded call, used only while it beats the old ranking on calls it never saw.
    try:
        rv2 = research.score_candidates([records[i]["num"] for i in range(len(valid))], [v.get("direction", "bullish") for v in valid])
    except Exception:
        rv2 = None
    if rv2:
        parts = nn.on_claude_scale(rv2, [v["final_score"] for v in valid])
        rk = research.ranker() or {}
        # live exactly as tested: a mix at its tested weight, a model that passed alone on its own (research.WEIGHT)
        wt = float(rk.get("weight") or research.MIX_WEIGHT) if rk.get("mix") else research.WEIGHT
        for i, v in enumerate(valid):
            # The app's own score before the ranker's say (2026-12-15 brain upgrade): with a ranker ordering the
            # call, the stored final_score/final_rank are the ranker's, so without this the app's #1 on that call
            # is lost and research.live_check could never compare the two on calls the ranker itself ordered.
            records[i]["app0"] = round(float(v["final_score"]), 6)
            v["final_score"] = (1 - wt) * v["final_score"] + wt * parts[i]
            v["rv2"] = float(rv2[i])
            records[i]["rv2"] = round(float(rv2[i]), 6)  # kept with the pick for the forward test (not a model input)
    # A strategist that proved itself on calls it never saw gets a modest say (see lineages.pick_champion).
    champ = _champion()
    raw = None
    if champ and len(valid) > 1:
        raw = lineages.score_candidates(champ["weights"], [records[i]["num"] for i in range(len(valid))],
                                        [v.get("direction", "bullish") for v in valid])
    if raw:
        parts = nn.on_claude_scale(raw, [v["final_score"] for v in valid])
        cw = lineages.CHAMPION_WEIGHT
        for i, v in enumerate(valid):
            v["final_score"] = (1 - cw) * v["final_score"] + cw * parts[i]
    # The user's stated direction always leads: on a bearish belief, bets against the companies it hurts
    # come first, and opposite-direction ideas (e.g. a competitor that benefits) can only follow them.
    # Scores still order picks within each group. (Without this, a network trained mostly in a rising
    # market learned "bullish picks score higher" and floated beneficiaries above the user's actual call.)
    _fix_direction_from_target(interp, valid, belief)
    core = interp["direction"]
    def _leads(v):
        return 1 if core not in ("bullish", "bearish") or v.get("direction") == core else 0
    valid.sort(key=lambda v: (_leads(v), v["final_score"]), reverse=True)
    if rv2 and not raw and valid and not backfill:
        try:
            note = why_first(valid, research.ranker() or {}, core)
            if note:
                valid[0]["why_first"] = note
                valid[0]["features"]["why_first"] = note  # kept with the pick, so the stated place can be re-checked
        except Exception as e:
            print(f"[engine] why_first: {e}")

    # How sure the live ranker is about the #1 idea: its score minus the belief's average, against the walk-forward
    # cuts for that model (thirds). In the walk-forward test the most confident third beat the S&P far more often.
    # With the ranker off, the same is measured on the app's own score (final_score), with that score's cuts.
    confidence = ""
    if valid and not backfill:
        try:
            if rv2 and "rv2" in valid[0] and not (research.ranker() or {}).get("mix"):
                spread = valid[0]["rv2"] - sum(v.get("rv2", 0.0) for v in valid) / len(valid)
            else:
                spread = valid[0]["final_score"] - sum(v["final_score"] for v in valid) / len(valid)
            conf_block = (research.ranker() or {}).get("confidence") or {}
            confidence = research.confidence_label(spread, conf_block.get("cuts"))
            if confidence:
                valid[0]["features"]["rv2_conf"] = confidence
                valid[0]["features"]["rv2_spread"] = round(spread, 6)
            # Recorded either way (the live forward test grades it); shown only while the test backs the badge.
            if not research.confidence_backed(conf_block):
                confidence = ""
        except Exception:
            confidence = ""

    # 5. structures
    picks_out = []
    rows_picks, rows_themes = [], []
    for final_rank, v in enumerate(valid):
        sstats = learning.structure_stats(v["direction"], interp["horizon_days"])
        tp = float(interp.get("target_price") or 0) if final_rank == 0 else 0.0
        structure, why = strategy.select(
            v["direction"], interp["horizon_days"], interp["conviction"], risk_profile, prefs,
            claude_pick=v.get("strategy", ""), claude_why=v.get("strategy_why", ""), stats=sstats, rank=final_rank,
            is_etf=bool(v["info"].get("is_etf")), price=float(v["price"]), target_price=tp,
        )
        cvol, cvol_src = card_vol(v["ticker"], v["price"], date.fromisoformat(v["entry_date"]), interp["horizon_days"],
                                  v["mkt"]["vol60"], live=(not backfill) and final_rank < SHOW_TOP)
        live_card = (not backfill) and final_rank < SHOW_TOP
        def mk(s_, tp_=0.0, v=v, cvol=cvol, cvol_src=cvol_src, live_card=live_card, width=None):
            # Live cards priced off the market get each strike's own implied vol (skew), when every leg is listed.
            # width: a spread narrowed to fit the budget (strategy.fit_budget).
            t_ = strategy.build_trade(s_, v["ticker"], v["price"], cvol, date.fromisoformat(v["entry_date"]),
                                      interp["horizon_days"], target_price=tp_, max_width=width)
            t_["vol_source"] = cvol_src
            if cvol_src == "implied":
                t_ = strategy.price_at_strike_vols(
                    t_, float(v["price"]), date.fromisoformat(v["entry_date"]),
                    lambda kind, k, exp, tk=v["ticker"]: market.option_iv_row(tk, kind, k, exp))
            if live_card and any(l.get("instrument") == "option" for l in t_.get("trade_legs") or []):
                try:  # priced for the stock's own dividends due before expiry, and a note saying so
                    t_ = strategy.price_with_dividends(t_, v["ticker"], float(v["price"]),
                                                       date.fromisoformat(v["entry_date"]),
                                                       market.cash_dividends(v["ticker"]))
                except Exception as e:
                    print(f"[engine] dividends {v['ticker']}: {e}")
            if live_card:
                try:  # risk-neutral chances of a gain / the max gain / the max loss, from the card's own vols
                    odds = strategy.expiry_odds(t_, float(v["price"]), date.fromisoformat(v["entry_date"]))
                    if odds:
                        t_["odds"] = odds
                except Exception as e:
                    print(f"[engine] odds {v['ticker']}: {e}")
                try:  # the implied vol it's priced at beside how much the stock has actually moved (display only)
                    vc = strategy.vol_context(t_, float(v["price"]), date.fromisoformat(v["entry_date"]),
                                              v["mkt"].get("vol20"), v["mkt"].get("vol60"),
                                              int(v["mkt"].get("history_days") or 0))
                    if vc:
                        t_["vol_context"] = vc
                except Exception as e:
                    print(f"[engine] vol context {v['ticker']}: {e}")
                try:  # what pricing American options as European (with the floor) leaves out, sized by a tree
                    t_ = strategy.with_early_exercise(t_, v["ticker"], float(v["price"]),
                                                      date.fromisoformat(v["entry_date"]))
                except Exception as e:
                    print(f"[engine] early exercise {v['ticker']}: {e}")
            return t_
        trade = mk(structure, tp if structure == "Long Call Butterfly" else 0.0)
        if prefs.get("budget_usd") and not backfill:
            structure, trade, bwhy = strategy.fit_budget(
                structure, trade, direction=v["direction"], risk=risk_profile, prefs=prefs, price=float(v["price"]),
                build=mk)
            if bwhy:
                why = bwhy
        gnote = strategy.goal_note(structure, v["direction"], risk_profile, prefs.get("goal", ""))
        if gnote:  # the goal they picked can't be met here: say so rather than "best fit for what you said"
            why = gnote if "what you said matters most" in why else f"{gnote} {why}"
        alt = None
        alt_name = strategy.alternative(structure, v["direction"], interp["horizon_days"], interp["conviction"],
                                        risk_profile, float(v["price"]))
        if alt_name:
            try:
                alt = {"structure": alt_name, "trade": mk(alt_name)}
            except Exception:
                alt = None
        pick_id = f"p-{uuid.uuid4().hex[:16]}"
        shown = final_rank < SHOW_TOP
        pick = {
            "pick_id": pick_id, "ticker": v["ticker"], "name": v["info"]["name"] or v.get("name"),
            "direction": v["direction"], "exposure": v["exposure"], "rationale": v["rationale"],
            "price": round(v["price"], 2), "entry_date": v["entry_date"],
            "structure": structure, "structure_reason": why, "trade": trade,
            "score": round(v["final_score"], 4), "claude_score": v["score"],
            "nn_score": None if v["nn_score"] is None else round(v["nn_score"], 4),
            "track_record": v["track"], "shown": shown, "alt": alt,
            "confidence": confidence if final_rank == 0 else "",
            "why_first": v.get("why_first") if final_rank == 0 else None,
            "budget": strategy.size_for_budget(trade, float(v["price"]), prefs["budget_usd"]) if prefs.get("budget_usd") else None,
            "levels": None if backfill else _levels(v["ticker"]),
            "trend": None if backfill or not shown else _trend(v["ticker"]),
        }
        picks_out.append(pick)
        rows_picks.append((
            pick_id, belief_id, v["ticker"], pick["name"], v["exposure"], v["direction"], v["rationale"],
            v["rank"], v["score"], v["nn_score"], v["final_score"], final_rank, 1 if shown else 0,
            v["entry_date"], v["price"], structure, db.dumps(trade), db.dumps(v["features"]),
            _spy_same_moment(v["ticker"], spy_entry, spy_day),
            1 if v["info"].get("is_etf") else 0,
        ))
        rows_themes += [(pick_id, t) for t in interp["themes"]]

    # With a budget, show ideas that fit it first: an expensive stock whose cheapest version still costs more than
    # the budget moves behind the ones that fit (kept, graded and still visible further down). Order is otherwise kept.
    if prefs.get("budget_usd") and not backfill and any(not (p_["budget"] or {}).get("fits", True) for p_ in picks_out):
        order = sorted(range(len(picks_out)), key=lambda i: 0 if picks_out[i]["budget"]["fits"] else 1)
        picks_out = [picks_out[i] for i in order]
        rows_picks = [rows_picks[i] for i in order]
        for r_, (p_, row) in enumerate(zip(picks_out, rows_picks)):
            sh = r_ < SHOW_TOP
            if sh and not p_["shown"]:
                p_["trend"] = _trend(p_["ticker"])
            p_["shown"] = sh
            rows_picks[r_] = row[:11] + (r_, 1 if sh else 0) + row[13:]

    # 6. persist
    db.execute(
        """INSERT INTO beliefs (id, user_id, text, norm_text, created_at, as_of_date, source, risk_profile,
                                direction, horizon_days, conviction, themes, interpretation, model, cost_usd)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (belief_id, user_id, belief, norm, now, as_of.isoformat(), source, risk_profile, interp["direction"],
         interp["horizon_days"], interp["conviction"], db.dumps(interp["themes"]), db.dumps(interp),
         usage.get("model"), usage.get("cost_usd", 0.0)),
    )
    db.executemany(
        """INSERT INTO picks (id, belief_id, ticker, name, exposure, direction, rationale, claude_rank, claude_score,
                              nn_score, final_score, final_rank, shown, entry_date, entry_price, structure, legs, features, spy_entry, is_etf)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        rows_picks,
    )
    db.executemany("INSERT INTO pick_themes (pick_id, theme) VALUES (?,?)", rows_themes)

    return _legacy_shape(base, interp, picks_out, model_id, w)


def why_first(valid: list[dict], rk: dict, core: str) -> dict | None:
    """What put the shown #1 first, for the pick card's "Why it's #1" line (docs/feature_ideas.md, 2026-12-25).

    Only facts read from this call's own stored scores, never assumed: with a single fixed research rule live (kind
    "rule", one input), the #1's place on the rule among the lead group's ranked ideas (1 = what the rule likes most),
    how many there were, and the idea the app's own score (app0, before the rule) would have put first when that
    differs. A learned model or a mix has no single reason: {"kind": "learned"}. None when the #1 isn't one the
    ranker ordered (a 'volatile' idea, or a lead group of one), or when it isn't the rule's own first choice (then the
    rule isn't the reason it's first and the line would mislead). Display only; changes no order or grade."""
    if not valid or not rk or not rk.get("active"):
        return None
    top = valid[0]
    def _lead(v):
        return core not in ("bullish", "bearish") or v.get("direction") == core
    group = [v for v in valid if _lead(v) and "rv2" in v and research.directional(v.get("direction"))]
    if top not in group or len(group) < 2:
        return None
    if rk.get("kind") != "rule" or rk.get("mix") or len(rk.get("keys") or []) != 1:
        return {"kind": "learned"}
    key = str(rk["keys"][0])
    place = 1 + sum(1 for v in group if v["rv2"] > top["rv2"] + 1e-12)
    if place != 1:
        return None
    app_first = max(group, key=lambda v: v["features"].get("app0", v.get("final_score", 0.0)))
    w = float((rk.get("w") or [1.0])[0])
    oos = rk.get("oos") or {}
    name = str(rk.get("model") or "")
    inp = key[2:] if key.startswith("z_") else key
    # which end of the raw input the rule favours for THIS idea: a directional input is sign-flipped for a bearish
    # idea before the rule reads it (research.score_candidates), so "least right-skewed" to buy is "most" to bet against
    flip = -1 if (inp in research.DIRECTIONAL and str(top.get("direction")).lower() == "bearish") else 1
    return {
        "kind": "rule", "rule": name[5:] if name.startswith("rule:") else name,
        "input": inp, "favours": "high" if w * flip > 0 else "low",
        "direction": top.get("direction"), "place": place, "of": len(group),
        "app_first": None if app_first is top else app_first["ticker"],
        "lift": oos.get("lift"), "n": oos.get("n"),
    }


_FLIP = {"bullish": "bearish", "bearish": "bullish"}


def _fix_direction_from_target(interp: dict, valid: list[dict], belief: str) -> None:
    """A stated price target settles the direction: "SLS will fall to $5" while SLS trades at $9 is bearish,
    whatever the model labelled it. When the target contradicts the label, flip the belief and its picks."""
    tp = float(interp.get("target_price") or 0)
    core = interp.get("direction")
    if tp <= 0 or core not in _FLIP or not valid:
        return
    text = belief.upper()
    named = next((v for v in valid if re.search(rf"\b{re.escape(v['ticker'])}\b", text)), valid[0])
    price = float(named.get("price") or 0)
    if price <= 0:
        return
    implied = "bullish" if tp > price * 1.03 else "bearish" if tp < price * 0.97 else None
    if implied and implied != core:
        interp["direction"] = implied
        for v in valid:
            if v.get("direction") in _FLIP:
                v["direction"] = _FLIP[v["direction"]]


def _legacy_shape(base: dict, interp: dict, picks: list[dict], model_id: Optional[str], w: float) -> dict:
    """Top pick in the fields the existing ChatInterface reads, plus all picks."""
    top = picks[0]
    trade = top["trade"]
    is_option = any(l.get("instrument") == "option" for l in trade["trade_legs"])
    others = [p["ticker"] for p in picks[1:SHOW_TOP]]
    explanation = f"{interp['causal_chain']} {top['ticker']}: {top['rationale']}"
    if others:
        explanation += f" Also consider: {', '.join(others)}."
    if trade.get("estimated"):
        explanation += " Option prices are estimates — check the live quote before trading."
    first_opt = next((l for l in trade["trade_legs"] if l.get("instrument") == "option"), {})
    return {
        **base,
        "pick_id": top["pick_id"],
        "strategy": {
            "type": trade["type"],
            "description": f"{trade['type']} on {top['ticker']}",
            "trade_legs": trade["trade_legs"],
            "expiration": trade.get("expiration"),
            "explanation": explanation,
            "source": "claude+nn" if w > 0 else "claude",
            "structure_reason": top["structure_reason"],
            "ticker": top["ticker"],
        },
        "ticker": top["ticker"],
        "asset_class": "options" if is_option else ("etf" if top["exposure"] == "etf" else "equity"),
        "tags": interp["themes"],
        "direction": top["direction"],
        "price_info": {"latest": top["price"]},
        "confidence": round(max(0.05, min(0.99, top["score"])), 2),
        "timeframe": f"{interp['horizon_days']} days",
        "goal_type": "express_belief",
        "expiry_date": trade.get("expiration") or "N/A",
        "explanation": explanation,
        "strike_price": first_opt.get("strike_price"),
        "premium": first_opt.get("est_premium"),
        "break_even": trade.get("break_even"),
        "max_profit": trade.get("max_profit"),
        "max_loss": trade.get("max_loss"),
        "valid": True,
        "picks": picks,
        "nn": {"model_id": model_id, "weight": round(w, 3)},
    }


def record_feedback(belief_id: str, kind: str, user_id: str = "anonymous", pick_id: Optional[str] = None) -> dict:
    kind = kind.lower()
    if kind in ("good", "like", "thumbs_up"):
        kind = "up"
    if kind in ("bad", "dislike", "thumbs_down"):
        kind = "down"
    if kind not in ("up", "down", "executed"):
        raise BeliefError("kind must be up, down or executed")
    if not db.query_one("SELECT id FROM beliefs WHERE id = ?", (belief_id,)):
        raise BeliefError("unknown belief_id")
    if pick_id is None:
        top = db.query_one("SELECT id FROM picks WHERE belief_id = ? ORDER BY final_rank LIMIT 1", (belief_id,))
        pick_id = top["id"] if top else None
    fid = f"f-{uuid.uuid4().hex[:16]}"
    db.execute(
        "INSERT INTO feedback (id, belief_id, pick_id, user_id, kind, created_at) VALUES (?,?,?,?,?,?)",
        (fid, belief_id, pick_id, user_id, kind, datetime.now(timezone.utc).isoformat()),
    )
    return {"status": "ok", "feedback_id": fid}


def get_belief(belief_id: str) -> Optional[dict]:
    b = db.query_one("SELECT * FROM beliefs WHERE id = ?", (belief_id,))
    if not b:
        return None
    b["themes"] = db.loads(b["themes"], [])
    b["interpretation"] = db.loads(b["interpretation"], {})
    picks = db.query("SELECT * FROM picks WHERE belief_id = ? ORDER BY final_rank", (belief_id,))
    for p in picks:
        p["legs"] = db.loads(p["legs"], {})
        p.pop("features", None)
        p["outcomes"] = db.query(
            "SELECT checkpoint_days, eval_date, ret, spy_ret, dir_excess, structure_ret FROM outcomes WHERE pick_id = ? ORDER BY checkpoint_days",
            (p["id"],),
        )
    b["picks"] = picks
    return b


def stats() -> dict:
    by_source = db.query("SELECT source, COUNT(*) AS n, SUM(cost_usd) AS cost FROM beliefs GROUP BY source")
    graded = db.query_one(
        "SELECT COUNT(DISTINCT pick_id) AS n FROM outcomes WHERE checkpoint_days = ?", (learning.LABEL_DAYS,)
    )
    users = db.query_one("SELECT COUNT(DISTINCT user_id) AS n FROM beliefs WHERE source = 'user'")
    return {
        "beliefs": {r["source"]: {"count": int(r["n"]), "claude_cost_usd": round(float(r["cost"] or 0), 4)} for r in by_source},
        "users": int(users["n"] if users else 0),
        "graded_picks": int(graded["n"] if graded else 0),
        "label_days": learning.LABEL_DAYS,
        "network": nn.status(),
    }


_MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov",
                                        "dec"), 1)}
# Only words that set a deadline ("by", "before", "through"...): "a crash in March 2025" is history, not a deadline.
# Month names must be capitalised ("by may" is not a date).
_MONTH_RE = re.compile(r"\b(?i:by|before|until|till|through)\s+(?i:the\s+)?(?i:end\s+of\s+)?(?i:this\s+)?"
                       r"(January|February|March|April|May|June|July|August|September|October|November|December|"
                       r"Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept|Sep|Oct|Nov|Dec)\b\.?(?:,?\s+(20\d\d))?\b")
_YEAR_RE = re.compile(r"\b(?:by|before|until|till|through)\s+(?:the\s+)?(?:end\s+of\s+)?(20\d\d)\b", re.I)
_REL_RE = re.compile(r"\b(this|next|coming)\s+(week|month|year)\b", re.I)


def _month_end(y: int, m: int) -> date:
    return (date(y + (m == 12), m % 12 + 1, 1) - timedelta(days=1))


def belief_deadline(text: str, created: Optional[str]) -> Optional[date]:
    """The latest date a belief's own words tie it to ("before the end of December", "by 2027", "over the next month"),
    read against when it was made, or None when it names none. Lenient on purpose: the latest date mentioned, a month
    without a year is its next one on or after the belief's month, "before 2029" counts to the end of 2029, so a
    belief is only called past when it plainly is."""
    try:
        made = datetime.fromisoformat(str(created).replace("Z", "+00:00")).date()
    except (TypeError, ValueError):
        return None
    s = text or ""
    found: list[date] = []
    for m in _MONTH_RE.finditer(s):
        mon = _MONTHS[m.group(1).lower()[:3]]
        y = int(m.group(2)) if m.group(2) else made.year + (mon < made.month)
        found.append(_month_end(y, mon))
    for m in _YEAR_RE.finditer(s):
        found.append(date(int(m.group(1)), 12, 31))
    for m in _REL_RE.finditer(s):
        which, unit = m.group(1).lower(), m.group(2).lower()
        step = 0 if which == "this" else 1
        if unit == "week":
            found.append(made + timedelta(days=7 * step + 7))
        elif unit == "month":
            y, mo = divmod(made.month - 1 + step, 12)
            found.append(_month_end(made.year + y, mo + 1))
        else:
            found.append(date(made.year + step, 12, 31))
    return max(found) if found else None


def trending(days: int = 14, limit: int = 8) -> dict:
    """
    What people believe right now, across all users: top themes with how many
    beliefs mention them, the usual direction, a sample view (Claude's one-line
    summary, never a user's own words), and the tickers most picked for it with
    their graded track record.
    """
    from collections import Counter, defaultdict

    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    cols = "SELECT id, user_id, norm_text, themes, direction, interpretation, source, created_at FROM beliefs "
    rows = db.query(cols + "WHERE created_at >= ? AND source = 'user' ORDER BY created_at DESC LIMIT 5000", (cutoff,))
    window = f"last {days} days"
    if len(rows) < 5:  # quiet period: fall back to all recent history
        rows = db.query(cols + "WHERE source = 'user' ORDER BY created_at DESC LIMIT 5000")
        window = "all time"
    # One entry per distinct belief (re-runs and risk changes of the same text count once, newest wins),
    # filed under its main theme only, so the same belief never shows up as two cards.
    counts: Counter = Counter()
    people: dict = defaultdict(set)
    dirs: dict = defaultdict(Counter)
    examples: dict = {}
    ids_by_theme: dict = defaultdict(list)
    seen_text: set = set()
    today = market.today()
    key_of = lambda r: (r["norm_text"] or r["id"]).strip().lower()  # noqa: E731
    who: dict = defaultdict(set)
    for r in rows:
        who[key_of(r)].add(r["user_id"])
    for r in rows:
        key = key_of(r)
        themes = db.loads(r["themes"], [])
        if key in seen_text or not themes:
            continue
        seen_text.add(key)
        t = themes[0]
        interp = db.loads(r["interpretation"], {})
        # A belief whose own deadline has passed ("SLS will fall to $5 before the end of December", in January) is
        # no longer one people are backing, and "Try this belief" would hand a new user an expired call.
        dl = belief_deadline(interp.get("summary") or r["norm_text"] or "", r.get("created_at"))
        if dl and dl < today:
            continue
        counts[t] += 1
        people[t] |= who[key]
        dirs[t][r["direction"] or "neutral"] += 1
        ids_by_theme[t].append(r["id"])
        if interp.get("summary"):
            examples.setdefault(t, []).append((r["direction"] or "neutral", interp["summary"]))
    out = []
    for theme, n in counts.most_common(limit):
        direction = dirs[theme].most_common(1)[0][0]
        # The sample view must agree with the label next to it: newest summary in the theme's usual direction
        # (a bullish summary under a "Bearish" tag reads as a contradiction).
        ex = examples.get(theme, [])
        example = next((txt for d, txt in ex if d == direction), "")
        ids = ids_by_theme[theme][:500]
        ph = ",".join("?" for _ in ids)
        top = db.query(
            f"SELECT ticker, COUNT(*) AS n FROM picks WHERE belief_id IN ({ph}) AND shown = 1 "
            f"GROUP BY ticker ORDER BY COUNT(*) DESC LIMIT 3",
            ids,
        )
        stats = {s["ticker"]: s for s in learning.ticker_stats([theme], [t["ticker"] for t in top], real_only=True)} if top else {}
        out.append({
            "theme": theme,
            "beliefs": n,
            "people": len(people[theme]),
            "direction": direction,
            "example": example,
            "tickers": [
                {"ticker": t["ticker"], "picked": int(t["n"]),
                 "graded": (stats.get(t["ticker"]) or {}).get("n", 0),
                 "avg_vs_spy": (stats.get(t["ticker"]) or {}).get("mean"),
                 "hit_rate": (stats.get(t["ticker"]) or {}).get("hit")}
                for t in top
            ],
        })
    return {"window": window, "label_days": learning.LABEL_DAYS, "themes": out}


# ---------------- what users see about learning and their own calls ----------------

def expression_scorecard(checkpoint: int = 30, real_only: bool = False) -> dict:
    """The two questions, kept apart:
    calls  — how often the beliefs themselves came true (the user's part)
    picks  — how the shown picks did vs the simple way to trade the same idea (our part)"""
    real = " AND b.source = 'user'" if real_only else ""
    calls = db.query_one(
        f"""SELECT COUNT(*) AS n, AVG(r) AS rate FROM (
                SELECT p.belief_id, MAX(o.belief_right) AS r
                FROM outcomes o JOIN picks p ON p.id = o.pick_id JOIN beliefs b ON b.id = p.belief_id
                WHERE o.checkpoint_days = ? AND o.belief_right IS NOT NULL{real}
                GROUP BY p.belief_id) x""", (checkpoint,)) or {}

    def picks(extra: str = "") -> dict:
        r = db.query_one(
            f"""SELECT COUNT(*) AS n, AVG(o.sel_edge) AS edge,
                       AVG(CASE WHEN o.sel_edge > 0 THEN 1.0 ELSE 0.0 END) AS beat
                FROM outcomes o JOIN picks p ON p.id = o.pick_id JOIN beliefs b ON b.id = p.belief_id
                WHERE o.checkpoint_days = ? AND o.sel_edge IS NOT NULL AND p.shown = 1{real}{extra}""",
            (checkpoint,)) or {}
        return {"n": int(r.get("n") or 0), "avg_edge": round(float(r.get("edge") or 0.0), 4),
                "beat_rate": round(float(r.get("beat") or 0.0), 3)}

    return {
        "checkpoint_days": checkpoint,
        "calls": {"n": int(calls.get("n") or 0), "came_true_rate": round(float(calls.get("rate") or 0.0), 3)},
        "picks": picks(),
        "picks_when_right": picks(" AND o.belief_right = 1"),
        "top_pick": picks(" AND p.final_rank = 0"),
    }


def learning_status() -> dict:
    """Plain-English, aggregate-only view of how the shared learning is going (public)."""
    st = stats()
    seeds = sum(v["count"] for k, v in st["beliefs"].items() if k.startswith("seed"))
    users_beliefs = st["beliefs"].get("user", {}).get("count", 0)
    graded = st["graded_picks"]
    net = st["network"]
    m = net.get("metrics") or {}
    if net.get("status") == "active":
        net_line = (f"It earned a {int(round(net.get('weight', 0) * 100))}% say in ranking by improving "
                    "picks on later beliefs it had never seen.")
    elif net.get("status") == "shadow":
        net_line = f"Practicing in the background. Not changing your picks yet: {m.get('reason', 'still learning')}."
    else:
        need = nn.MIN_TRAIN + nn.MIN_TEST
        net_line = f"Waiting for data. Starts training after {need} graded picks ({graded} so far)."
    track_on = graded >= 20
    versions = []
    for h in reversed(nn.history(12)):
        hm = h["metrics"] or {}
        versions.append({
            "date": (h["created_at"] or "")[:10], "status": h["status"], "examples": h["n_train"],
            "accuracy": round(float(hm.get("spearman", 0.0)), 3),
            "gain_vs_claude": round(float(hm.get("blend_gain_vs_claude", 0.0)), 4),
        })
    return {
        "beliefs_from_people": users_beliefs,
        "people": st["users"],
        "practice_beliefs": seeds,
        "graded_picks": graded,
        "label_days": st["label_days"],
        "layers": [
            {"name": "Claude", "on": True,
             "what": "Reads your belief and finds the companies and funds it affects."},
            {"name": "Track record", "on": track_on,
             "what": ("Nudges picks up or down based on how similar picks actually did." if track_on
                      else "Turns on once enough picks have been graded.")},
            {"name": "MarketPlayground network", "on": net.get("status") == "active", "status": net.get("status", "none"),
             "what": net_line + " It's judged on one thing: picking companies and trades that express each belief "
                                "better than the simple choice (the sector fund). Whether a belief comes true is up to the person."},
        ],
        "versions": versions,
        "scorecard": expression_scorecard(30),
        "scorecard_real": expression_scorecard(30, real_only=True),
        "network_target": nn.TARGET,
    }


_live_cache: dict = {}


def _live_price(symbol: str) -> Optional[float]:
    """Latest trade, cached 60s per symbol (My calls shows many picks at once)."""
    import time as _t
    hit = _live_cache.get(symbol)
    if hit and _t.time() - hit[0] < 60:
        return hit[1]
    try:
        v = float(market.latest_price(symbol))
    except Exception:
        return None
    _live_cache[symbol] = (_t.time(), v)
    return v


def _close_on(symbol: str, d: str) -> Optional[float]:
    try:
        dates, closes = market.daily_closes(symbol)
    except Exception:
        return None
    import bisect
    i = bisect.bisect_right(dates, d) - 1
    return closes[i] if i >= 0 else None


def _spy_same_moment(ticker: str, spy_entry: Optional[float], spy_day: Optional[str]) -> Optional[float]:
    """SPY's price for a real-time pick, at the moment of the pick's own price. Normally that is spy_entry (both read
    seconds apart). But a thin stock's latest trade on our feed can be from an earlier session than SPY's (BETZ on
    Mon Nov 23 2026 at noon: Friday's $14.90, while SPY was up 4% since Friday): then the stock is priced at that
    session and SPY's live price would grade the call on the S&P's move it never had. Such a pick gets SPY's raw
    official close of the stock's last trading day instead. Uses only prices from before the call (no look-ahead);
    any data problem keeps spy_entry. Same-day staleness (a stock last traded at 10 am) is not caught."""
    if spy_entry is None or not spy_day:
        return spy_entry
    day = market.last_trade_day(ticker)
    if not day or day >= spy_day:
        return spy_entry
    try:
        got = market.session_close_on("SPY", date.fromisoformat(day))
    except Exception:
        got = None
    if not got or not got[1] or got[0] != day:
        return spy_entry
    return float(got[1])


def _split_since(symbol: str, entry_date: str, entry_price) -> float:
    """How a split since entry rescales the pick (market.split_factor; 1.0 if none or unknown), so a 3-for-1 split
    doesn't show as down 67%."""
    try:
        dates, closes = market.daily_closes(symbol)
        return market.split_factor(dates, closes, entry_date, entry_price) or 1.0
    except Exception:
        return 1.0


def my_beliefs(user_id: str, limit: int = 30) -> dict:
    """A user's own beliefs with how the picks they were shown are doing so far."""
    if not user_id or user_id == "anonymous":
        return {"beliefs": [], "summary": None}
    rows = db.query(
        "SELECT id, text, norm_text, created_at, as_of_date, direction, horizon_days, interpretation, wrong_if, wrong_if_px, "
        "wrong_if_ticker, wrong_if_answer, wrong_if_answered_at, user_prob FROM beliefs WHERE user_id = ? AND source = 'user' ORDER BY created_at DESC LIMIT ?",
        (user_id, int(limit) * 3),
    )
    if not rows:
        return {"beliefs": [], "summary": None}
    rows, runs = _one_per_call(rows)
    rows = rows[: int(limit)]
    ids = [r["id"] for r in rows]
    ph = ",".join("?" for _ in ids)
    # shown picks, plus any sector fund among the ideas (the "simple choice" each pick is compared with)
    picks = db.query(
        f"SELECT id, belief_id, ticker, name, direction, entry_date, entry_price, structure, final_rank, spy_entry, shown, is_etf "
        f"FROM picks WHERE (shown = 1 OR is_etf = 1) AND belief_id IN ({ph}) ORDER BY final_rank",
        ids,
    )
    today_s = market.today().isoformat()
    spy_now = _live_price("SPY") or _close_on("SPY", today_s)
    by_belief: dict = {}
    for p in picks:
        now = _live_price(p["ticker"]) or _close_on(p["ticker"], today_s)
        spy0 = p.get("spy_entry") or _close_on("SPY", p["entry_date"])
        p["ret"] = (now / (float(p["entry_price"]) * _split_since(p["ticker"], p["entry_date"], p["entry_price"])) - 1) \
            if now and p["entry_price"] else None
        p["spy_r"] = (spy_now / spy0 - 1) if spy_now and spy0 else None
        p["now"] = now
        by_belief.setdefault(p["belief_id"], []).append(p)

    def _signed(direction: str, x: float) -> float:
        return -x if direction == "bearish" else x

    graded = _graded_checks(ids)
    out = []
    calls_tracked = calls_right = ahead = tracked = 0
    ages: dict = {"call": [], "pick": []}  # calendar days since each scored call / pick, for an honest "early days"

    def _age(d) -> Optional[int]:
        try:
            return (market.today() - date.fromisoformat(str(d)[:10])).days
        except Exception:
            return None

    for r in rows:
        interp = db.loads(r["interpretation"], {}) or {}
        ps = [p for p in by_belief.get(r["id"], []) if p["ret"] is not None]
        # the simple choice per direction: the sector fund if there is one, else the average of the shown picks
        bench: dict = {}
        for d in {p["direction"] for p in ps}:
            g = [p for p in ps if p["direction"] == d]
            # a real fund: the stored is_etf also tags companies named "... Trust" (Digital Realty Trust) as funds
            funds = [p for p in g if p.get("is_etf") and market.looks_like_fund(p.get("name") or "")]
            if funds:
                bench[d] = (sum(p["ret"] for p in funds) / len(funds), funds[0]["ticker"], {p["id"] for p in funds})
            elif len([p for p in g if p["shown"]]) > 1:
                sg = [p for p in g if p["shown"]]
                bench[d] = (sum(p["ret"] for p in sg) / len(sg), None, set())
        items = []
        for p in by_belief.get(r["id"], []):
            if not p["shown"]:
                continue
            item = {"pick_id": p["id"], "ticker": p["ticker"], "name": p["name"], "direction": p["direction"],
                    "structure": p["structure"], "entry_date": p["entry_date"], "entry_price": p["entry_price"],
                    "price_now": p["now"], "return": None, "vs_spy": None, "vs_simple": None, "simple": None}
            if p["ret"] is not None:
                item["return"] = round(p["ret"], 4)
                if p["spy_r"] is not None:
                    v = abs(p["ret"]) - abs(p["spy_r"]) if p["direction"] == "volatile" else _signed(p["direction"], p["ret"] - p["spy_r"])
                    item["vs_spy"] = round(v, 4)
                    if p["entry_date"] < today_s:
                        tracked += 1
                        ahead += v > 0
                        ages["pick"].append(_age(p["entry_date"]))
                b = bench.get(p["direction"])
                if b and p["id"] not in b[2]:
                    e = abs(p["ret"]) - abs(b[0]) if p["direction"] == "volatile" else _signed(p["direction"], p["ret"] - b[0])
                    item["vs_simple"] = round(e, 4)
                    item["simple"] = b[1] or "the other picks"
            items.append(item)
        # the user's part: is the call itself playing out? (theme vs the S&P 500, in the direction they called)
        call = None
        core = r["direction"]
        spy_r = next((p["spy_r"] for p in ps if p["spy_r"] is not None), None)
        theme = bench.get(core)
        if theme is None:
            same = [p["ret"] for p in ps if p["direction"] == core and p["shown"]]
            theme = (sum(same) / len(same), None, set()) if same else None
        if theme and spy_r is not None and core in ("bullish", "bearish", "volatile") and r["as_of_date"] < today_s:
            v = abs(theme[0]) - abs(spy_r) if core == "volatile" else _signed(core, theme[0] - spy_r)
            call = {"playing_out": v > 0, "vs_spy": round(v, 4), "measured_by": theme[1] or "your picks"}
            calls_tracked += 1
            calls_right += v > 0
            ages["call"].append(_age(r["as_of_date"]))
        out.append({"belief_id": r["id"], "text": r["text"], "created_at": r["created_at"],
                    "summary": interp.get("summary"), "direction": r["direction"],
                    "horizon_days": r["horizon_days"], "picks": items, "call": call,
                    "wrong_if": _wrong_if_view(r, [p for p in by_belief.get(r["id"], []) if p["shown"]]),
                    "sure": _sure_view(r), "graded": graded.get(r["id"]), "runs": runs.get(r["id"], 1)})
    summary = None
    if tracked or calls_tracked:
        summary = {"tracked": tracked, "ahead": ahead, "calls": calls_tracked, "calls_playing_out": calls_right,
                   "oldest_days": max((a for a in ages["call" if calls_tracked else "pick"] if a is not None), default=None)}
    return {"beliefs": out, "summary": summary, "as_of": today_s, "calibration": calibration.for_user(user_id)}


def _one_per_call(rows: list) -> tuple:
    """The same idea typed again on the same day ("Run again", or trying other amounts/strategies) is one call, not
    several: My beliefs shows it once and counts it once in "N of M of your calls". Keeps the run the user wrote
    something on (how sure / wrong if), else the newest; rows come newest first. Returns (rows, {kept id: runs})."""
    groups: dict = {}
    order = []
    for r in rows:
        k = ((r.get("norm_text") or r.get("text") or "").strip().lower(), r.get("as_of_date"), r.get("direction"))
        if k not in groups:
            groups[k] = []
            order.append(k)
        groups[k].append(r)
    kept, runs = [], {}
    for k in order:
        g = groups[k]
        r = next((x for x in g if x.get("user_prob") is not None or x.get("wrong_if") or x.get("wrong_if_px") is not None), g[0])
        kept.append(r)
        runs[r["id"]] = len(g)
    return kept, runs


def _graded_checks(belief_ids: list) -> dict:
    """Each call's newest graded checkpoint, measured the way the base rate and its spread are (baserate._spreads:
    one number per call, the theme vs the S&P in the direction called, whose sign is belief_right). So My beliefs can
    mark where the user's own result fell among calls like it at that same check. One small grouped query."""
    if not belief_ids:
        return {}
    from . import baserate   # lazy, like the other optional readers here
    ph = ",".join("?" for _ in belief_ids)
    rows = db.query(
        f"""SELECT p.belief_id AS belief_id, b.direction AS direction, o.checkpoint_days AS cp,
                   MAX(o.bench_ret) AS br, MAX(o.spy_ret) AS sr, MAX(o.belief_right) AS r, MAX(o.eval_date) AS on_date
            FROM outcomes o JOIN picks p ON p.id = o.pick_id JOIN beliefs b ON b.id = p.belief_id
            WHERE p.belief_id IN ({ph}) AND o.belief_right IS NOT NULL AND p.direction = b.direction
            GROUP BY p.belief_id, o.checkpoint_days, b.direction""",
        belief_ids)
    out: dict = {}
    for r in rows:
        x = baserate._call_excess(r["direction"], r["br"], r["sr"])
        if x is None:
            continue
        cp = int(r["cp"])
        if r["belief_id"] in out and out[r["belief_id"]]["checkpoint_days"] > cp:
            continue
        out[r["belief_id"]] = {"checkpoint_days": cp, "vs_spy": round(x, 4), "right": bool(r["r"]),
                               "on": str(r["on_date"] or "")[:10] or None}
    return out


# ---------------- "How sure are you?" (the user's own probability, scored later) ----------------

def _sure_view(r: dict) -> Optional[dict]:
    if r.get("direction") not in ("bullish", "bearish", "volatile"):
        return None
    p = r.get("user_prob")
    return {"prob": float(p) if p is not None else None, "checkpoint_days": calibration.checkpoint_for(r.get("horizon_days")),
            "can_set": calibration.can_set(r.get("as_of_date") or "")}


def set_user_prob(belief_id: str, user_id: str, prob) -> dict:
    """Store how sure the user is that their own call plays out (one of calibration.CHOICES). Only the person
    who made the call, only for up/down/volatile calls, and only until the day after the call, so it's said
    before the result is known."""
    if not user_id or user_id == "anonymous":
        raise BeliefError("sign in or use this device's calls to add this")
    b = db.query_one("SELECT id, user_id, source, direction, as_of_date, horizon_days FROM beliefs WHERE id = ?", (belief_id,))
    if not b or b["user_id"] != user_id or b["source"] != "user":
        raise BeliefError("unknown belief_id")
    if b["direction"] not in ("bullish", "bearish", "volatile"):
        raise BeliefError("this call has no direction to score")
    if not calibration.can_set(b["as_of_date"]):
        raise BeliefError("how sure you were can only be set until the day after the call")
    p = calibration.normalize(prob)
    if p is None:
        raise BeliefError("pick 55, 65, 75 or 90%")
    db.execute("UPDATE beliefs SET user_prob = ? WHERE id = ?", (p, belief_id))
    return {"status": "ok", "sure": {"prob": p, "checkpoint_days": calibration.checkpoint_for(b["horizon_days"]), "can_set": True}}


# ---------------- "I'm wrong if..." (the user's own pre-mortem) ----------------

WRONG_IF_MAX = 140


def set_wrong_if(belief_id: str, user_id: str, text: Optional[str], price: Optional[float] = None,
                 ticker: Optional[str] = None) -> dict:
    """Store the user's one-line 'I'm wrong if...' for their own call, with an optional price line on one of the
    picks they were shown. A bullish line must sit below that pick's entry price, a bearish one above it (it marks
    where the idea fails). Information only: nothing trades when it's crossed."""
    if not user_id or user_id == "anonymous":
        raise BeliefError("sign in or use this device's calls to add this")
    b = db.query_one("SELECT id, user_id, source FROM beliefs WHERE id = ?", (belief_id,))
    if not b or b["user_id"] != user_id or b["source"] != "user":
        raise BeliefError("unknown belief_id")
    text = " ".join((text or "").split())[:WRONG_IF_MAX] or None
    px = tk = None
    if price is not None:
        try:
            px = float(price)
        except (TypeError, ValueError):
            raise BeliefError("price must be a number")
        if not (px > 0) or px != px or px > 1e7:
            raise BeliefError("price must be above $0")
        q = "SELECT ticker, direction, entry_price FROM picks WHERE belief_id = ? AND shown = 1"
        args: tuple = (belief_id,)
        if ticker:
            q += " AND ticker = ?"
            args = (belief_id, str(ticker).upper()[:10])
        pk = db.query_one(q + " ORDER BY final_rank LIMIT 1", args)
        if not pk:
            raise BeliefError("that ticker isn't one of this call's picks")
        entry = float(pk["entry_price"] or 0)
        if pk["direction"] == "bullish" and not px < entry:
            raise BeliefError(f"for a bullish call, pick a price below where {pk['ticker']} was (${entry:.2f})")
        if pk["direction"] == "bearish" and not px > entry:
            raise BeliefError(f"for a bearish call, pick a price above where {pk['ticker']} was (${entry:.2f})")
        if pk["direction"] not in ("bullish", "bearish"):
            raise BeliefError("a price line only works for an up or down call")
        px, tk = round(px, 2), pk["ticker"]
    if text is None and px is None:
        raise BeliefError("write a line or pick a price")
    old = db.query_one("SELECT wrong_if FROM beliefs WHERE id = ?", (belief_id,)) or {}
    if (old.get("wrong_if") or None) != text:
        # a new line is a new test: an answer given to the old one no longer applies
        db.execute("UPDATE beliefs SET wrong_if_answer = NULL, wrong_if_answered_at = NULL WHERE id = ?", (belief_id,))
    db.execute("UPDATE beliefs SET wrong_if = ?, wrong_if_px = ?, wrong_if_ticker = ? WHERE id = ?",
               (text, px, tk, belief_id))
    return {"status": "ok", "wrong_if": {"text": text, "price": px, "ticker": tk}}


WRONG_IF_ANSWERS = ("yes", "partly", "no")
WRONG_IF_ASK_DAYS = 7   # the first checkpoint (grader.CHECKPOINTS): before that there's little to look back on


def wrong_if_ask_from(as_of_date: str) -> Optional[str]:
    try:
        return (date.fromisoformat(str(as_of_date)[:10]) + timedelta(days=WRONG_IF_ASK_DAYS)).isoformat()
    except ValueError:
        return None


def answer_wrong_if(belief_id: str, user_id: str, answer: Optional[str]) -> dict:
    """'Did that happen?': the user's own yes / partly / no on their written 'I'm wrong if...' line, from the
    first checkpoint (7 days after the call) on. They can change it as things play out; None clears it.
    Information only: it's their reflection, not used by ranking, research or anything that trades."""
    if not user_id or user_id == "anonymous":
        raise BeliefError("sign in or use this device's calls to add this")
    b = db.query_one("SELECT id, user_id, source, as_of_date, wrong_if FROM beliefs WHERE id = ?", (belief_id,))
    if not b or b["user_id"] != user_id or b["source"] != "user":
        raise BeliefError("unknown belief_id")
    if not b["wrong_if"]:
        raise BeliefError("write an 'I'm wrong if...' line first")
    a = (str(answer).strip().lower() or None) if answer is not None else None
    if a is not None and a not in WRONG_IF_ANSWERS:
        raise BeliefError("answer yes, partly or no")
    start = wrong_if_ask_from(b["as_of_date"])
    if a is not None and (not start or market.today().isoformat() < start):
        raise BeliefError(f"you can answer this from {start}, a week after the call")
    at = market.today().isoformat() if a else None
    db.execute("UPDATE beliefs SET wrong_if_answer = ?, wrong_if_answered_at = ? WHERE id = ?", (a, at, belief_id))
    return {"status": "ok", "answer": a, "answered_at": at}


def tripwire(direction: str, price: float, dates: list[str], closes: list[float], after: str,
             now: Optional[float] = None) -> dict:
    """Has the pick closed past the user's price line on any day after the call (`after`, exclusive)?
    Bullish lines are crossed by a close at or below, bearish by a close at or above. `now` (live price) only
    says where it is right now; it doesn't count as a close."""
    import bisect
    hit = (lambda c: c <= price) if direction == "bullish" else (lambda c: c >= price)
    i = bisect.bisect_right(dates, after)
    for d, c in zip(dates[i:], closes[i:]):
        if hit(c):
            return {"crossed_on": d, "crossed_close": round(c, 2), "past_now": bool(now is not None and hit(now))}
    return {"crossed_on": None, "crossed_close": None, "past_now": bool(now is not None and hit(now)),
            "checked_through": dates[-1] if len(dates) > i else None}


def _wrong_if_view(r: dict, picks: list[dict]) -> Optional[dict]:
    text, px, tk = r.get("wrong_if"), r.get("wrong_if_px"), r.get("wrong_if_ticker")
    if not text and px is None:
        return None
    out: dict = {"text": text, "price": px, "ticker": tk}
    if text:
        start = wrong_if_ask_from(r.get("as_of_date") or "")
        out["ask_from"] = start
        out["can_answer"] = bool(start and market.today().isoformat() >= start)
        out["answer"] = r.get("wrong_if_answer")
        out["answered_at"] = r.get("wrong_if_answered_at")
    if px is not None and tk:
        p = next((p for p in picks if p["ticker"] == tk), None)
        if p and p["direction"] in ("bullish", "bearish"):
            out["direction"] = p["direction"]
            try:
                dates, closes = market.daily_closes(tk)
                out.update(tripwire(p["direction"], float(px), dates, closes, r["as_of_date"], p.get("now")))
            except Exception:
                pass
    return out


# ---------------- one-year replay ----------------

def replay(tickers: list[str], directions: list[str], days: int = 365) -> dict:
    """How these picks did over the past `days`, vs SPY, from real daily closes. No Claude call."""
    days = int(max(30, min(days, 365 * 3)))
    import bisect
    end_d = market.today()
    start_s = (end_d - timedelta(days=days)).isoformat()
    try:
        sdates, scloses = market.daily_closes("SPY")
    except Exception as e:
        raise market.MarketDataError(f"no SPY history: {e}")
    i0 = bisect.bisect_left(sdates, start_s)
    if i0 >= len(sdates) - 5:
        raise market.MarketDataError("not enough history")
    axis = sdates[i0:]
    step = max(1, len(axis) // 52)
    marks = axis[::step] + ([axis[-1]] if axis[-1] not in axis[::step] else [])
    spy0 = scloses[i0]
    spy_pts = [round(scloses[bisect.bisect_left(sdates, d)] / spy0 - 1, 4) for d in marks]

    picks, series = [], []
    for t, dirn in zip(tickers[:5], directions[:5]):
        try:
            dates, closes = market.daily_closes(t)
        except Exception:
            continue
        j0 = bisect.bisect_left(dates, axis[0])
        if j0 >= len(dates) or dates[j0] > (end_d - timedelta(days=days - 10)).isoformat():
            continue  # listed too recently for a fair replay
        p0 = closes[j0]
        pts = []
        for d in marks:
            k = bisect.bisect_right(dates, d) - 1
            pts.append(round(closes[max(k, j0)] / p0 - 1, 4))
        ret = closes[-1] / p0 - 1
        sign = -1.0 if dirn == "bearish" else 1.0
        if dirn == "volatile":
            vs, right = abs(ret) - abs(spy_pts[-1]), abs(ret) > max(0.1, abs(spy_pts[-1]))
        else:
            vs, right = sign * (ret - spy_pts[-1]), sign * ret > 0
        picks.append({"ticker": t, "direction": dirn, "return": round(ret, 4), "vs_spy": round(vs, 4), "right": right})
        series.append(pts)
    if not picks:
        raise market.MarketDataError("no history for these picks")
    basket = [round(sum(s[i] for s in series) / len(series), 4) for i in range(len(marks))]
    bull = sum(1 for p in picks if p["direction"] != "bearish") >= len(picks) / 2
    return {
        "days": days, "start": axis[0], "end": axis[-1], "dates": marks,
        "basket": basket, "spy": spy_pts, "picks": picks,
        "basket_return": basket[-1], "spy_return": spy_pts[-1],
        "belief_right": (basket[-1] > 0) if bull else (basket[-1] < 0),
        "beat_spy": (basket[-1] > spy_pts[-1]) if bull else (basket[-1] < spy_pts[-1]),
    }
