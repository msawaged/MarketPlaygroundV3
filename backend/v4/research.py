"""
Ranker research: which way of choosing the #1 pick for a belief actually works on calls it has never seen?

Walk-forward by market date (the as-of date of each belief), with a 90-day embargo between training and test so no
training outcome overlaps a test period. For each candidate ranker we report, on the test calls only:
  - beat:  how often its #1 pick beat the S&P 500 (in the belief's direction) 90 days later
  - avg:   average excess return of its #1 pick
  - lift:  #1 pick vs the average idea for the same belief (the part that is skill, not the belief being right)
Results go to kv_cache["research:ranker"]; the brain uses none of this automatically.
"""
from __future__ import annotations

import json
import math
import os
from datetime import date, datetime, timedelta, timezone
from typing import Callable

import numpy as np

from . import db

DAYS = 90
FEATS = ("mom20", "mom60", "mom250", "rs60", "dist_high", "vol20", "vol60", "log_price", "is_etf", "same_dir",
         "claude_rank_frac", "log_horizon", "conviction",
         # volume profile: where the price sits versus where the stock actually traded (see market.volume_profile)
         "vp_poc_dist", "vp_vah_dist", "vp_val_dist", "vp_above_value", "vp_below_value", "rvol",
         # 12-1 momentum: past year skipping the latest month (Jegadeesh & Titman 1993)
         "mom_12_1",
         # frog in the pan (Da, Gurun & Warachka 2014): was the 12-1 move steady (-1) or a few jumps (+1)? not directional
         "fip_id",
         # residual momentum (Blitz, Huij & Martens 2011): 12-1 return SPY-beta can't explain, per unit of residual risk
         "resid_mom",
         # market beta vs SPY over the past year (as of the pick's date); betting against beta (Frazzini & Pedersen 2014)
         "beta",
         # MAX effect (Bali, Cakici & Whitelaw 2011): mean of the 5 biggest daily returns in the past month ("lottery")
         "max5",
         # intermediate momentum (Novy-Marx 2012): return from ~12 to ~6 months ago, skipping the latest six months
         "mom_12_7",
         # moving average distance (Avramov, Kaplanski & Subrahmanyam 2021): 21-day over 200-day average close, minus 1
         "mad",
         # Amihud (2002) illiquidity: log(1 + 1e8 * mean daily |return| per dollar traded) over the past year
         "amihud",
         # continuing overreaction (Byun, Lim & Yun 2016): weighted signed volume over 12 months, -1 (down) to +1 (up)
         "co",
         # return seasonality (Heston & Sadka 2008): average return over the same ~3 months in up to 4 past years
         "seas",
         # relative downside beta (Ang, Chen & Xing 2006): beta on below-average market days minus ordinary beta
         "dbeta",
         # idiosyncratic volatility (Ang, Hodrick, Xing & Zhang 2006): 1-month residual volatility vs SPY, annualized
         "ivol",
         # long-term reversal (De Bondt & Thaler 1985): return from ~3 years to ~1 year ago, skipping the latest year
         "ltr",
         # price delay (Hou & Moskowitz 2005): 1 - R2(same-week SPY) / R2(with 4 lagged weeks), weekly returns over a year
         "delay",
         # realized skewness (Amaya, Christoffersen, Jacobs & Vasquez 2015): skewness of daily log returns, ~3 months
         "rskew",
         # coskewness (Harvey & Siddique 2000): standardized co-movement of the stock's residual with SPY's squared
         # moves, daily returns over ~1 year
         "coskew",
         # variability of trading activity (Chordia, Subrahmanyam & Anshuman 2001): coefficient of variation of daily
         # dollar volume over ~1 year
         "cvvol",
         # timing of the 52-week high (Bhootra & Hur 2013): sessions since the highest close of the past ~year, as a
         # share of the year (0 = today, 1 = a year ago)
         "hi_age",
         # level of trading activity (Brennan, Chordia & Subrahmanyam 1998): log mean daily dollar volume, ~1 year
         "ldvol",
         # volatility of volatility (Baltussen, van Bekkum & van der Grient 2018): coefficient of variation of 12 monthly
         # realized vols over ~1 year (a realized stand-in for the paper's implied-vol measure)
         "vov",
         # risk-adjusted momentum (MSCI Momentum Indexes): 6- and 12-month return skipping the latest month, each over
         # 3-year weekly volatility, averaged
         "rmom",
         # exponential-regression momentum (Clenow 2015): annualized slope of ln(close) over 90 sessions x the fit's R^2
         "eslope",
         # earnings announcement return (Chan, Jegadeesh & Lakonishok 1996; Brandt et al. 2008): stock minus SPY return
         # over the 3 days around the biggest abnormal-volume day of the last ~quarter (a proxy for the earnings report)
         "ear",
         # return acceleration (Ardila-Alvarez, Forro & Sornette 2021): last ~6 months' return minus the ~6 months before
         "acc",
         # betting against correlation (Asness, Frazzini, Gormsen & Pedersen 2020): correlation of overlapping 3-day log
         # returns with SPY over ~5 years (the part of beta that is not volatility)
         "corr",
         # salience theory (Cosemans & Frehen 2021): salience-weighted minus plain mean daily return over the last month,
         # salience = how far a day's return stood out from the S&P's (high = the standout days were up days)
         "st",
         # short-term momentum (Medhat & Schmeling 2022): abnormal turnover, log of last month's mean daily volume over
         # the ~11 months before (not directional; the rule multiplies it with last month's return, z_mom20)
         "atv",
         # left-tail momentum (Atilgan, Bali, Demirtas & Gunaydin 2020): 5% expected shortfall of daily returns over ~a
         # year, as a positive loss (high = big recent left-tail losses, which the paper finds keep underperforming)
         "ltail",
         # capital gains overhang (Grinblatt & Han 2005): 1 - turnover-weighted reference price / price, lagged a week
         # (high = holders sit on big unrealised gains, which the paper finds drift up as the disposition effect unwinds)
         "cgo",
         # new issues puzzle (Ritter 1991; Loughran & Ritter 1995): years the stock has traded, first bar we have to the
         # pick's date, capped at 2.5 (recent listings have lagged for years after listing)
         "list_age",
         # change in trading activity (Lee & Swaminathan 2000): log of the last ~6 months' mean volume over the year ~2-3
         # years back (high = trading has picked up, which the paper finds lowers later returns)
         "dvol",
         # aggregate volatility risk (Ang, Hodrick, Xing & Zhang 2006): 1-month daily beta to VIXY returns (a dVIX
         # stand-in) beside SPY (high = rises when market volatility jumps, a hedge the paper finds earns less)
         "vxb",
         # short-term residual reversal (Blitz, Huij, Lansdorp & Verbeek 2013): last month's return beyond what SPY explains
         # (alpha, beta and noise fitted on the year before that month), per unit of usual residual noise (high = beat it)
         "srev",
         # dividend yield (Litzenberger & Ramaswamy 1979; payers vs non-payers, Conover, Jensen & Simpson 2016): trailing
         # 12-month dividends over price, from the dividend-adjusted vs split-only history (0 = pays none)
         "dyld",
         # MuLine (MuLabs' trend line): which way it points, how far price is from it, how long since it turned, how choppy
         "mu_dist", "mu_slope", "mu_up", "mu_age", "mu_flips")
# beta is directional: in a bearish call the low-alpha side is the high-beta stock (short it), so -z_beta reads
# "low beta for longs, high beta for shorts", the betting-against-beta trade in either direction. max5 likewise:
# lottery stocks tend to lag, so -z_max5 avoids them for longs and shorts them for bearish calls
DIRECTIONAL = {"mom20", "mom60", "mom250", "rs60", "dist_high", "mom_12_1", "resid_mom", "beta", "max5", "mom_12_7", "mad",
               "amihud", "co", "seas", "dbeta", "ivol", "ltr", "delay", "rskew", "coskew", "cvvol", "hi_age", "ldvol", "vov", "rmom", "eslope", "ear", "acc", "corr", "st", "ltail", "cgo", "list_age", "dvol", "vxb", "srev", "dyld", "vp_poc_dist", "vp_vah_dist", "vp_val_dist", "vp_above_value", "vp_below_value",
               "mu_dist", "mu_slope", "mu_up"}
VP_KEYS = ("vp_poc_dist", "vp_vah_dist", "vp_val_dist", "vp_above_value", "vp_below_value", "rvol")
# market regime (same for every idea of a belief, so it only matters through interactions with the styles)
REG_KEYS = ("reg_trend", "reg_crisis", "reg_calm")
INTERACTIONS = (("mom60", "reg_trend"), ("mom250", "reg_trend"), ("vol60", "reg_crisis"), ("dist_high", "reg_crisis"),
                ("mom60", "reg_calm"), ("vp_above_value", "reg_trend"))
XKEYS = tuple(f"zx_{a}_{b}" for a, b in INTERACTIONS)
KEY = "research:ranker"
NEUTRAL = {"rvol": 1.0, "beta": 1.0, "ivol": 0.30, "delay": 0.20, "hi_age": 0.5, "ldvol": 15.0, "vov": 0.35, "corr": 0.5, "ltail": 0.045, "list_age": 2.5}  # value for a feature a pick never stored (anything else: 0)
# Feature coverage (docs/feature_ideas.md 2026-11-14 extra run): every input a rule can read, with one bit per key
# on each candidate saying whether the pick stored it. A rule scored while one of its inputs is under COVERAGE_OK
# is reported "provisional": part of its score comes from placeholder values, not data. Reporting only.
COV_KEYS = FEATS + REG_KEYS
COV_BIT = {k: 1 << i for i, k in enumerate(COV_KEYS)}
COVERAGE_OK = 0.99


def _with_derived(num: dict) -> dict:
    """Fill features that can be computed exactly from what each pick already stored (as of its own date, so no
    look-ahead): mom_12_1 = (1 + mom250) / (1 + mom20) - 1 for picks made before it was saved directly."""
    if "mom_12_1" not in num and num.get("mom250") not in (None, 0, 0.0):
        m20 = float(num.get("mom20", 0.0) or 0.0)
        if 1.0 + m20 > 1e-6:
            num = {**num, "mom_12_1": (1.0 + float(num["mom250"])) / (1.0 + m20) - 1.0}
    return num


# Real-time calls (anything but practice backfill) are enriched as of the last close BEFORE their entry: a live call is
# made during the day, and its entry day's close is part of the move it is graded on (using it would be look-ahead).
# Found 2026-12-04: all 3,399 real-time picks graded at 30 days (and 45-71% of those graded at 7) lacked ~20 features
# (beta, amihud, rskew, coskew, ivol, ear, ...), because enrich only looked at picks with a DAYS grade, which real-time
# calls first reach in late January. live_check / realtime_scores, the real-time checks a ranker must pass, were scoring
# every model with those inputs stuck at the belief's average (z = 0), not as the model runs live.
# 2026-12-06 brain upgrade: in priority order. 30 days first (LIVE_DAYS, the horizon of live_check, the real-time
# proof a ranker or fixed rule must pass), whole calls at a time (ORDER BY belief): live_check(need=...) only counts a
# call once EVERY idea stored the input. Unordered, the 30-day picks (~1/6 of the real-time queue) competed with 7-day
# ones and with re-fills each time the scout added a feature (acc, corr), so on prod only 93 of 787 real-time 30-day
# calls had rskew on every idea after two days, and the -z_rskew rule's real-time proof read 90 of the 300 it needs.
REALTIME_ENRICH_DAYS = (30, 7)
REALTIME_ENRICH_SHARE = 3  # up to 1/3 of each hourly batch goes to real-time picks (some thousands in all)


def _enrich_as_of(r: dict) -> date:
    """The date a pick's features may use data up to: its own as_of_date for practice backfill (made as of that day's
    close), the day before entry for a real-time call (market data on/before it, i.e. the previous trading close)."""
    if str(r.get("source") or "") == "seed_backfill" or not r.get("entry_date"):
        return date.fromisoformat(str(r["as_of_date"])[:10])
    return date.fromisoformat(str(r["entry_date"])[:10]) - timedelta(days=1)


def enrich(limit: int = 300) -> dict:
    """Add newer features (volume profile, regime, trend line, ...) to graded picks that were made before they existed,
    computed with data up to each pick's own date only (_enrich_as_of). Runs in batches from the hourly job. Real-time
    picks graded at 7 or 30 days get up to 1/REALTIME_ENRICH_SHARE of each batch first, so the real-time checks
    (live_check, realtime_scores) score models on the inputs they actually use."""
    rt_limit = min(limit, max(1, limit // REALTIME_ENRICH_SHARE))
    rt = {"enriched": 0, "remaining": 0}
    for d in REALTIME_ENRICH_DAYS:  # 30 days first, whole calls at a time (see REALTIME_ENRICH_DAYS)
        part = _enrich_rows("o.checkpoint_days = ?", (d,), rt_limit - rt["enriched"], realtime=True)
        rt = {k: rt[k] + part[k] for k in rt}
    main = _enrich_rows("o.checkpoint_days = ?", (DAYS,), max(0, limit - rt["enriched"]))
    return {"enriched": main["enriched"] + rt["enriched"], "remaining": main["remaining"] + rt["remaining"],
            "realtime_enriched": rt["enriched"], "realtime_remaining": rt["remaining"]}


def _enrich_rows(cond: str, params: tuple, limit: int, realtime: bool = False) -> dict:
    from . import market
    if limit <= 0:
        return {"enriched": 0, "remaining": 0}
    # filter in SQL so the database only sends the few rows still missing features (not every graded pick)
    rows = db.query(
        """SELECT p.id, p.ticker, p.features, p.entry_date, b.as_of_date, b.source FROM picks p
           JOIN beliefs b ON b.id = p.belief_id
           WHERE EXISTS (SELECT 1 FROM outcomes o WHERE o.pick_id = p.id AND """ + cond + """)""" +
        (" AND b.source <> 'seed_backfill'" if realtime else "") + """
             AND (p.features NOT LIKE '%reg_trend%' OR p.features NOT LIKE '%vp_poc_dist%'
                  OR p.features NOT LIKE '%mu_dist%' OR p.features NOT LIKE '%fip_id%'
                  OR p.features NOT LIKE '%resid_mom%' OR p.features NOT LIKE '%"beta"%'
                  OR p.features NOT LIKE '%"max5"%' OR p.features NOT LIKE '%"mom_12_7"%'
                  OR p.features NOT LIKE '%"mad"%' OR p.features NOT LIKE '%"amihud"%'
                  OR p.features NOT LIKE '%"co"%' OR p.features NOT LIKE '%"seas"%'
                  OR p.features NOT LIKE '%"dbeta"%' OR p.features NOT LIKE '%"ivol"%'
                  OR p.features NOT LIKE '%"ltr"%' OR p.features NOT LIKE '%"delay"%'
                  OR p.features NOT LIKE '%"rskew"%' OR p.features NOT LIKE '%"coskew"%'
                  OR p.features NOT LIKE '%"cvvol"%' OR p.features NOT LIKE '%"hi_age"%'
                  OR p.features NOT LIKE '%"ldvol"%' OR p.features NOT LIKE '%"vov"%'
                  OR p.features NOT LIKE '%"rmom"%' OR p.features NOT LIKE '%"eslope"%'
                  OR p.features NOT LIKE '%"ear"%' OR p.features NOT LIKE '%"acc"%'
                  OR p.features NOT LIKE '%"corr"%' OR p.features NOT LIKE '%"st"%'
                  OR p.features NOT LIKE '%"atv"%' OR p.features NOT LIKE '%"ltail"%'
                  OR p.features NOT LIKE '%"cgo"%'
                  OR p.features NOT LIKE '%"list_age"%' OR p.features NOT LIKE '%"dvol"%'
                  OR p.features NOT LIKE '%"vxb"%' OR p.features NOT LIKE '%"srev"%'
                  OR p.features NOT LIKE '%"dyld"%')""" +
        # real-time: whole calls together (a call counts in live_check only once every idea has the input)
        (" ORDER BY p.belief_id, p.id" if realtime else "") + """
           LIMIT ?""", (*params, max(1, limit) * 2))
    def _need(r):
        num = (db.loads(r["features"], {}) or {}).get("num") or {}
        return "vp_poc_dist" not in num or "reg_trend" not in num or "mu_dist" not in num or "fip_id" not in num \
            or "resid_mom" not in num or "beta" not in num or "max5" not in num \
            or "mom_12_7" not in num or "mad" not in num or "amihud" not in num or "co" not in num \
            or "seas" not in num or "dbeta" not in num or "ivol" not in num or "ltr" not in num or "delay" not in num \
            or "rskew" not in num or "coskew" not in num or "cvvol" not in num \
            or "hi_age" not in num or "ldvol" not in num or "vov" not in num or "rmom" not in num \
            or "eslope" not in num or "ear" not in num or "acc" not in num or "corr" not in num \
            or "st" not in num or "atv" not in num or "ltail" not in num or "cgo" not in num \
            or "list_age" not in num or "dvol" not in num or "vxb" not in num or "srev" not in num \
            or "dyld" not in num
    missing = [r for r in rows if _need(r)]
    todo = missing[:limit]
    done = 0
    for r in todo:
        f = db.loads(r["features"], {}) or {}
        try:
            d0 = _enrich_as_of(r)
            market.daily_closes(r["ticker"])  # a data outage skips the pick (retried next hour), never stores zeros
            have = f.get("num") or {}
            vp = {}
            if "vp_poc_dist" not in have or "reg_trend" not in have or "mu_dist" not in have:
                vp.update({**market.vp_features(r["ticker"], d0), **market.regime_features(d0, strict=True),
                           **market.trend_features(r["ticker"], d0)})
            if "fip_id" not in have:
                vp.update(market.fip_features(r["ticker"], d0))
            if "resid_mom" not in have or "beta" not in have:
                vp.update(market.resid_features(r["ticker"], d0))
            if "max5" not in have:
                vp.update(market.max_features(r["ticker"], d0))
            if "mom_12_7" not in have:
                vp.update(market.echo_features(r["ticker"], d0))
            if "mad" not in have:
                vp.update(market.mad_features(r["ticker"], d0))
            if "amihud" not in have:
                vp.update(market.amihud_features(r["ticker"], d0))
            if "co" not in have:
                vp.update(market.co_features(r["ticker"], d0))
            if "seas" not in have:
                vp.update(market.seas_features(r["ticker"], d0))
            if "dbeta" not in have:
                vp.update(market.dbeta_features(r["ticker"], d0))
            if "ivol" not in have:
                vp.update(market.ivol_features(r["ticker"], d0))
            if "ltr" not in have:
                vp.update(market.ltr_features(r["ticker"], d0))
            if "delay" not in have:
                vp.update(market.delay_features(r["ticker"], d0))
            if "rskew" not in have:
                vp.update(market.rskew_features(r["ticker"], d0))
            if "coskew" not in have:
                vp.update(market.coskew_features(r["ticker"], d0))
            if "cvvol" not in have:
                vp.update(market.cvvol_features(r["ticker"], d0))
            if "hi_age" not in have:
                vp.update(market.hi_age_features(r["ticker"], d0))
            if "ldvol" not in have:
                vp.update(market.ldvol_features(r["ticker"], d0))
            if "vov" not in have:
                vp.update(market.vov_features(r["ticker"], d0))
            if "rmom" not in have:
                vp.update(market.rmom_features(r["ticker"], d0))
            if "eslope" not in have:
                vp.update(market.eslope_features(r["ticker"], d0))
            if "ear" not in have:
                vp.update(market.ear_features(r["ticker"], d0))
            if "acc" not in have:
                vp.update(market.acc_features(r["ticker"], d0))
            if "corr" not in have:
                vp.update(market.corr_features(r["ticker"], d0))
            if "st" not in have:
                vp.update(market.st_features(r["ticker"], d0))
            if "atv" not in have:
                vp.update(market.atv_features(r["ticker"], d0))
            if "ltail" not in have:
                vp.update(market.ltail_features(r["ticker"], d0))
            if "cgo" not in have:
                vp.update(market.cgo_features(r["ticker"], d0))
            if "list_age" not in have:
                vp.update(market.list_age_features(r["ticker"], d0))
            if "dvol" not in have:
                vp.update(market.dvol_features(r["ticker"], d0))
            if "vxb" not in have:
                vp.update(market.vxb_features(r["ticker"], d0))
            if "srev" not in have:
                vp.update(market.srev_features(r["ticker"], d0))
            if "dyld" not in have:
                vp.update(market.dyld_features(r["ticker"], d0))
        except Exception:
            continue
        f.setdefault("num", {}).update(vp)
        db.execute("UPDATE picks SET features = ? WHERE id = ?", (db.dumps(f), r["id"]))
        done += 1
    return {"enriched": done, "remaining": max(0, len(missing) - done)}


class FeatRow:
    """One candidate's numbers in a single float array behind a shared name->slot map. Reads like a dict
    (row["z_mom60"]); takes a fraction of the memory of a dict of Python floats, which matters with tens of
    thousands of graded calls on a 512 MB job."""
    __slots__ = ("v",)
    KEYS: tuple = ()
    IDX: dict = {}

    def __init__(self, d: dict):
        self.v = np.fromiter((d.get(k, 0.0) for k in FeatRow.KEYS), dtype=np.float64, count=len(FeatRow.KEYS))

    @classmethod
    def from_array(cls, v: np.ndarray) -> "FeatRow":
        r = cls.__new__(cls)
        r.v = np.array(v, dtype=np.float64)
        return r

    def __getitem__(self, k: str) -> float:
        return float(self.v[FeatRow.IDX[k]])

    def get(self, k: str, default: float = 0.0) -> float:
        i = FeatRow.IDX.get(k)
        return default if i is None else float(self.v[i])

    def __contains__(self, k: str) -> bool:
        return k in FeatRow.IDX


def _set_keys() -> None:
    keys = tuple(FEATS) + ("bearish",) + tuple(REG_KEYS) + tuple("z_" + k for k in FEATS) + tuple(XKEYS)
    FeatRow.KEYS, FeatRow.IDX = keys, {k: i for i, k in enumerate(keys)}


def directional(direction) -> bool:
    """Ranker v2 compares ideas on directional excess vs the S&P. 'volatile' ideas are graded on |move| - |S&P move|,
    which is positive ~75% of the time for any single stock, so mixing them into the same comparison made 'pick the
    volatile idea' look like skill (on 2026-11-05 data: about 45% of gbm's raw lift and its whole beat-rate edge over
    the app). They are left out of training and evaluation, and the ranker never reorders them."""
    return str(direction).lower() in ("bullish", "bearish")


AUG_MAX = int(os.getenv("MP_AUG_MAX", "40000"))  # cap on time-shifted training ideas held in memory (512 MB jobs)


PIT_DAYS = 90  # the checkpoint learning.ticker_stats reads (LABEL_DAYS) and so the one the app's nudge used


def _pit_index(rows: list) -> dict:
    """Per ticker, every graded outcome sorted by the day it was graded, with running sums of what
    learning.ticker_stats averages. Lets us rebuild the app's track-record nudge for a practice call as of the call's
    own date: only outcomes already graded before that date count (no look-ahead)."""
    by: dict[str, list] = {}
    for r in rows:
        if not r.get("ticker") or r.get("eval_date") is None or r.get("dir_excess") is None:
            continue
        d, ex, se = str(r["direction"]).lower(), float(r["dir_excess"]), r.get("sel_edge")
        by.setdefault(r["ticker"], []).append((str(r["eval_date"])[:10], -ex if d == "bearish" else ex,
                                               None if se is None or d != "bullish" else float(se),
                                               None if se is None or d != "bearish" else float(se)))
    out = {}
    for t, v in by.items():
        v.sort(key=lambda x: x[0])
        def cum(j):
            s, c, ss, cc = 0.0, 0, [0.0], [0]
            for x in v:
                if x[j] is not None:
                    s, c = s + x[j], c + 1
                ss.append(s); cc.append(c)
            return ss, cc
        out[t] = ([x[0] for x in v], cum(1), cum(2), cum(3))
    return out


def _pit_app(pit: dict | None, r: dict, app: float) -> float:
    """The app's own score for this idea on the call's date, before the engine's direction-first sort: what the
    engine mixes a live ranker into (engine.process_belief: final_score before _leads). Practice calls: Claude's
    score + the track-record nudge from outcomes graded before the call's date (see _pit_score); calls made in real
    time: their stored final_score, which was already point-in-time."""
    if pit is None or r.get("source") != "seed_backfill":
        return app
    from bisect import bisect_left
    from . import learning
    d = str(r["direction"]).lower()
    stat = None
    hit = pit.get(r.get("ticker"))
    if hit:
        dates, (rs, rc), (bs, bc), (es, ec) = hit
        i = bisect_left(dates, str(r["as_of_date"])[:10])  # graded strictly before the call's date
        if i:
            stat = {"n": i, "raw_mean": rs[i] / max(rc[i], 1),
                    "n_sel_bull": bc[i], "sel_bull": bs[i] / bc[i] if bc[i] else None,
                    "n_sel_bear": ec[i], "sel_bear": es[i] / ec[i] if ec[i] else None}
    return float(r.get("claude_score") or 0.0) + learning.ticker_adjustment(stat, d)


def _pit_score(pit: dict | None, r: dict, top: bool, app: float) -> float:
    """The app's score for this idea as it would have been on the call's own date: Claude's score plus the
    track-record nudge (learning.ticker_adjustment) from outcomes graded before that date, with the user's
    direction leading (as engine.process_belief sorts). Practice calls were scored long after their date, so their
    stored final_score / final_rank used track records that include later outcomes (look-ahead). Calls made in real
    time already were point-in-time: their stored #1 stays the #1. Approximation: the nudge here counts the ticker's
    outcomes under any theme (the live one filters by the belief's themes) and ignores user votes."""
    if pit is None or r.get("source") != "seed_backfill":
        return 100.0 + app if top else app
    d, core = str(r["direction"]).lower(), str(r.get("bdir") or "").lower()
    lead = 1.0 if core not in ("bullish", "bearish") or d == core else 0.0
    return 10.0 * lead + _pit_app(pit, r, app)


def load(include_aug: bool = False, days: int = DAYS, live_only: bool = False) -> list[dict]:
    """One dict per belief: {date, cands: [{f: {...}, ex, top}]}. With include_aug, time-shifted practice calls
    (augment.py) are added as beliefs flagged aug=True with src_date; they are only ever used for training.
    live_only: calls made in real time only (no practice/backfill), for the live check."""
    rows = db.query(
        """SELECT p.belief_id, p.direction, p.features, p.final_rank, p.final_score, o.dir_excess, o.ret, o.spy_ret,
                  b.as_of_date, p.ticker, p.claude_score, o.sel_edge, o.eval_date, b.direction AS bdir, b.source"""
        + (", o.dir_excess_tr" if live_only else "") + """
           FROM outcomes o JOIN picks p ON p.id = o.pick_id JOIN beliefs b ON b.id = p.belief_id
           WHERE o.checkpoint_days = ?""" + (" AND b.source <> 'seed_backfill'" if live_only else ""), (days,))
    pit = _pit_index(rows) if days == PIT_DAYS and not live_only else None
    if include_aug:
        try:
            from . import augment
            augment.ensure_table()
            for a in db.query(
                    """SELECT basket, shift, src_date, as_of, direction, num, dir_excess, ret, spy_ret FROM aug_ideas
                       WHERE dir_excess IS NOT NULL ORDER BY id LIMIT ?""", (AUG_MAX,)):
                rows.append({"belief_id": f"aug:{a['basket']}:{a['shift']}", "direction": a["direction"],
                             "features": a["num"], "final_rank": None, "dir_excess": a["dir_excess"], "ret": a["ret"],
                             "spy_ret": a["spy_ret"], "as_of_date": a["as_of"], "src_date": a["src_date"],
                             "num_only": True})
        except Exception:
            pass
    by: dict[str, dict] = {}
    for r in rows:
        if not directional(r["direction"]):
            continue  # graded on |move| (see grader), not comparable with the others' directional excess
        raw = db.loads(r["features"], {}) or {}
        num = _with_derived(raw if r.get("num_only") else raw.get("num", {}))
        sign = -1.0 if str(r["direction"]).lower() == "bearish" else 1.0
        # raw values as one small float array (FEATS, bearish, regime); z-scores are added per belief below.
        # A dict of Python floats per idea here was the job's memory peak (~5 KB x every graded idea).
        f = np.fromiter([float(num.get(k, NEUTRAL.get(k, 0.0)) or 0.0) * (sign if k in DIRECTIONAL else 1.0) for k in FEATS]
                        + [1.0 if sign < 0 else 0.0] + [float(num.get(k, 0.0) or 0.0) for k in REG_KEYS],
                        dtype=np.float64, count=len(FEATS) + 1 + len(REG_KEYS))
        b = by.setdefault(r["belief_id"], {"date": str(r["as_of_date"])[:10], "cands": []})
        if not r.get("num_only") and raw.get("rv2") is not None:
            b["rv2"] = True  # ranker v2 was ordering this call when it was made (engine stores rv2 only then)
        if r.get("src_date"):
            b["aug"], b["src_date"] = True, str(r["src_date"])[:10]
        ex = float(r["dir_excess"])
        # risk-matched outcome: beat what the S&P would have done at this stock's own beta (as of the pick's date).
        # Without a stored beta (older picks not yet backfilled) it equals the plain outcome.
        beta = num.get("beta")
        exa = ex if beta is None or r["ret"] is None or r["spy_ret"] is None else \
            sign * (float(r["ret"]) - float(beta) * float(r["spy_ret"]))
        top = r["final_rank"] == 0
        app = float(r.get("final_score") or 0.0)
        # A call ranker v2 ordered stores the ranker's blend as final_score; the engine keeps the app's own score
        # beside it as "app0" (from 2026-12-15). Read that instead, so "the app's #1" on such a call is the app's.
        app0 = None if r.get("num_only") else raw.get("app0")
        if app0 is not None:
            app = float(app0)
            b["app0"] = b.get("app0", True)
        elif b.get("rv2") or raw.get("rv2") is not None:
            b["app0"] = False
        miss = zero = 0  # bitmasks over COV_KEYS: never stored / stored as exactly 0 (a heuristic: some can be 0)
        for k, bit in COV_BIT.items():
            v = num.get(k)
            if v is None:
                miss |= bit
            elif v == 0:
                zero |= bit
        core = str(r.get("bdir") or "").lower()
        b["cands"].append({"f": f, "ex": ex, "exa": exa, "has_beta": beta is not None, "top": top,  # 0 is the #1 shown
                           "miss": miss, "zero": zero,
                           "app": app,
                           "pit": (10.0 * (core not in ("bullish", "bearish") or str(r["direction"]).lower() == core)
                                   + app) if app0 is not None else _pit_score(pit, r, top, app),
                           # the app score a mix is tested with: point-in-time, as a live mix would get it
                           "pit_app": _pit_app(pit, r, app),
                           # the engine always shows an idea in the belief's own direction first (engine._leads)
                           "lead": core not in ("bullish", "bearish") or str(r["direction"]).lower() == core})
        if live_only:  # "same yardstick": the total-return grade (grader._tr_basis), real-time calls only (memory)
            b["cands"][-1]["ex_tr"] = None if r.get("dir_excess_tr") is None else float(r["dir_excess_tr"])
    _set_keys()
    del rows, pit  # the raw rows (full feature JSON) are the biggest thing in memory; drop them before building more
    out = [b for b in by.values() if len(b["cands"]) >= 2]
    nf, idx = len(FEATS), FeatRow.IDX
    xa = [(idx["z_" + a], idx[g]) for a, g in INTERACTIONS]
    for b in out:  # within-belief versions: selection is a choice among this belief's ideas
        raw = np.vstack([c["f"] for c in b["cands"]])                 # ideas x (FEATS, bearish, regime)
        mu, sd = raw[:, :nf].mean(0), raw[:, :nf].std(0)
        z = (raw[:, :nf] - mu) / np.where(sd > 1e-9, sd, 1.0)
        full = np.zeros((len(b["cands"]), len(FeatRow.KEYS)))
        full[:, :raw.shape[1]] = raw
        full[:, raw.shape[1]:raw.shape[1] + nf] = z
        for j, (zi, gi) in enumerate(xa):
            full[:, raw.shape[1] + nf + j] = full[:, zi] * full[:, gi]
        for c, v in zip(b["cands"], full):
            c["f"] = FeatRow.from_array(v)
        # Training label: the idea's outcome minus the average of the ideas it actually competes with. The engine
        # picks the #1 inside the lead group (belief's own direction, _lead), so a long is compared with the other
        # longs, not with a short on a competitor. Against the whole-belief mean, the 2,341 off-direction ideas in
        # mixed beliefs moved every lead label by a belief-level offset (sd 18% for the off group, prod 2026-11-14)
        # and 1,269 lone off-direction ideas taught only "which direction won". A group of one has nothing to be
        # ranked against, so it is left out of training (train=False). Test scoring (_pick) is unchanged.
        groups: dict[bool, list[dict]] = {}
        for c in b["cands"]:
            groups.setdefault(bool(c["lead"]), []).append(c)
        if len(groups) == 1:  # one group (or no lead idea at all: _lead falls back to everyone)
            groups = {True: b["cands"]}
        for g in groups.values():
            mean_ex = float(np.mean([c["ex"] for c in g]))
            mean_exa = float(np.mean([c["exa"] for c in g]))
            for c in g:
                c["rel"] = c["ex"] - mean_ex
                c["rela"] = c["exa"] - mean_exa
                c["train"] = len(g) >= 2
    out.sort(key=lambda b: b["date"])
    return out


def _se_overlap(x: np.ndarray, dates: list[str], window: int = DAYS) -> float:
    """Standard error of x.mean() that counts overlapping windows honestly (Newey & West 1987 / Driscoll & Kraay 1998
    style, Petersen 2009). Each call is graded over `window` calendar days, so calls made on the same day share one
    market path and calls a few days apart share most of it. Residuals are summed per call date, and each pair of dates
    is weighted by how much their windows overlap: 1 - gap/window (Bartlett weights in calendar time; positive
    semi-definite, so never negative). Same-day pairs get weight 1, which nests date-clustered errors."""
    n = len(x)
    if n < 2:
        return 0.0
    u = x - x.mean()
    by: dict[str, float] = {}
    for d, v in zip(dates, u):
        by[d] = by.get(d, 0.0) + float(v)
    keys = sorted(by)
    s = np.array([by[k] for k in keys])
    t = np.array([date.fromisoformat(k).toordinal() for k in keys], dtype=float)
    w = np.clip(1.0 - np.abs(t[:, None] - t[None, :]) / float(window), 0.0, None)
    var = float(s @ w @ s) / (n * n) * n / (n - 1)  # same small-sample factor as the plain ddof=1 se
    return math.sqrt(var) if var > 0 else 0.0


def _metrics(picks: list[tuple], cuts: tuple[float, float] | None = None, window: int = DAYS) -> dict:
    """picks: [(ex of chosen, belief mean ex, risk-matched ex of chosen, belief mean risk-matched ex[, belief date])].
    beat/lift: against the S&P 500. beat_adj/lift_adj: against the S&P scaled to each stock's beta, so leaning on
    riskier stocks in a rising market doesn't count as skill.
    With dates: lift_t_nw / lift_adj_t_nw are the same lifts' t with overlap-honest errors (_se_overlap), `dates` the
    distinct call dates and n_eff about how many independent calls the n is worth; the overlap-honest error is never
    below the plain one (overlap_floor = it was, so the overlap couldn't be measured). Reporting only: _passes and
    fit_production read the plain t's, exactly as before.
    Separate stretches (with dates, _block_t): im_q stretches one window apart, lift_t_im / lift_adj_t_im the t across
    their averages, im_need its 5% bar, im_lifts each stretch's lift. Reporting only.
    Base rate (with a 7th item, _pick): base_beat = how often the average idea for the same beliefs beat the S&P, the
    yardstick for beat. Reporting only.
    Outlier check (always): lift_med = median per-call lift; top10_share = share of the summed lift that the 10 best
    calls contribute (None unless the summed lift is positive). With `cuts` and winsorized belief means (6th item):
    lift_w / lift_w_t (/ lift_w_t_nw) = the same lift with every outcome clipped to the cuts. Reporting only.
    Time blocks (with dates, _time_blocks): blocks = per-stretch n / lift / beat, pos_blocks = stretches with lift > 0
    (of n_blocks), last_block_lift, block_spread = best minus worst stretch. Reporting only.
    Is the edge fading? (with dates, _decay / _cusum_backtest): decay = a trend line through each date's mean lift with
    an overlap-honest t; cusum = when, if ever, Page's CUSUM would have flagged the lead as gone. Reporting only."""
    if not picks:
        return {"n": 0}
    def tstat(x):
        se = x.std(ddof=1) / math.sqrt(len(x)) if len(x) > 1 else 0.0
        return round(float(x.mean() / se), 2) if se > 0 else 0.0
    dts = [str(p[4])[:10] for p in picks] if len(picks[0]) >= 5 and all(p[4] for p in picks) else None
    def tnw(x):
        # Overlap can only make calls less independent, never more: with call dates inside about one window the date
        # sums nearly cancel and _se_overlap comes out far too small (ranker:v2.live stored t_nw 30.93 beside a plain
        # 7.37 on 14 call days). So the overlap-honest error is never smaller than the plain one, as brain._forward
        # and the real-time block already do.
        se_p = x.std(ddof=1) / math.sqrt(len(x)) if len(x) > 1 else 0.0
        se = max(_se_overlap(x, dts, window), se_p)
        return round(float(x.mean() / se), 2) if se > 0 else 0.0
    ex = np.array([p[0] for p in picks]); lift = np.array([p[0] - p[1] for p in picks])
    out = {"n": len(picks), "beat": round(float((ex > 0).mean()), 4), "avg": round(float(ex.mean()), 4),
           "lift": round(float(lift.mean()), 4), "lift_t": tstat(lift), "lift_med": round(float(np.median(lift)), 4)}
    if len(picks[0]) >= 7 and all(p[6] is not None for p in picks):
        # base rate: how often the average idea for the same beliefs beat the S&P (each belief counts once, as in lift)
        out["base_beat"] = round(float(np.mean([p[6] for p in picks])), 4)
    tot = float(lift.sum())
    out["top10_share"] = round(float(np.sort(lift)[::-1][:10].sum()) / tot, 3) if tot > 0 and len(lift) > 10 else None
    if cuts and len(picks[0]) >= 6 and all(p[5] is not None for p in picks):
        lw = np.clip(ex, cuts[0], cuts[1]) - np.array([p[5] for p in picks], dtype=float)
        out.update({"lift_w": round(float(lw.mean()), 4), "lift_w_t": tstat(lw)})
        if dts:
            out["lift_w_t_nw"] = tnw(lw)
    if dts:
        se_p = lift.std(ddof=1) / math.sqrt(len(lift)) if len(lift) > 1 else 0.0
        se_h = _se_overlap(lift, dts, window)
        out.update({"lift_t_nw": tnw(lift), "dates": len(set(dts)), "overlap_floor": bool(se_h < se_p),
                    "n_eff": int(round(min(len(lift), len(lift) * (se_p / se_h) ** 2))) if se_h > 0 else len(lift)})
        im = _block_t(lift, dts, window)
        if im:  # "how many independent stretches back this?" (reporting only)
            out.update(im)
            if len(picks[0]) >= 4:
                ima = _block_t(np.array([p[2] - p[3] for p in picks]), dts, window)
                if ima and ima.get("lift_t_im") is not None:
                    out["lift_adj_t_im"] = ima["lift_t_im"]
        bl = _time_blocks(lift, ex, dts)
        if bl:  # "does it hold every year?" (reporting only)
            ls = [b["lift"] for b in bl]
            out.update({"blocks": bl, "pos_blocks": sum(1 for v in ls if v > 0), "n_blocks": len(bl),
                        "last_block_lift": ls[-1], "block_spread": round(max(ls) - min(ls), 4)})
        dec = _decay(lift, dts, window)
        if dec:  # "is the edge fading?" (reporting only)
            out["decay"] = dec
            cs = _cusum_backtest(lift, dts, window)
            if cs:
                out["cusum"] = cs
    if len(picks[0]) >= 4:
        exa = np.array([p[2] for p in picks]); lifta = np.array([p[2] - p[3] for p in picks])
        out.update({"beat_adj": round(float((exa > 0).mean()), 4), "avg_adj": round(float(exa.mean()), 4),
                    "lift_adj": round(float(lifta.mean()), 4), "lift_adj_t": tstat(lifta)})
        if dts:
            out["lift_adj_t_nw"] = tnw(lifta)
    return out


IM_MIN_CALLS = 10  # a separate stretch with fewer calls than this joins its neighbour (its mean would be mostly noise)


def _block_t(lift: np.ndarray, dates: list[str], window: int = DAYS) -> dict | None:
    """"How many independent stretches back this?" (docs/feature_ideas.md 2026-12-11; Ibragimov & Mueller 2010,
    Cameron & Miller 2015). Calls are cut into consecutive stretches one grading window long in call date (window days
    from the first call date; a stretch with fewer than IM_MIN_CALLS calls joins the one before it, the first joins the
    next), so calls in different stretches are graded over market days that are mostly not shared. q = stretches. The
    lift is averaged inside each stretch and a plain t-test is run on the q averages with q - 1 degrees of freedom:
    valid however strongly calls inside a stretch move together, and conservative at 5% for q as small as 2. Fixed cut
    rule (never tuned, outcomes never decide a cut). Reporting only: no gate reads it.
    Returns im_q, and with q >= 2: lift_t_im, im_p (two-sided), im_need (the 5% two-sided bar for q - 1 df), im_lifts
    (each stretch's lift, oldest first), im_from / im_to (call-date span)."""
    if len(lift) < 2 or not dates:
        return None
    o = np.array([date.fromisoformat(d).toordinal() for d in dates])
    raw = (o - o.min()) // max(int(window), 1)
    cnt = {int(k): int(v) for k, v in zip(*np.unique(raw, return_counts=True))}
    grp, g, have = {}, 0, 0
    for k in sorted(cnt):
        if have >= IM_MIN_CALLS:
            g, have = g + 1, 0
        grp[k] = g
        have += cnt[k]
    if have < IM_MIN_CALLS and g > 0:  # a thin last stretch joins the one before it
        grp = {k: (g - 1 if v == g else v) for k, v in grp.items()}
    idx = np.array([grp[int(k)] for k in raw])
    q = int(idx.max()) + 1
    out = {"im_q": q, "im_from": min(dates), "im_to": max(dates)}
    if q < 2:
        return out
    means = np.array([float(lift[idx == j].mean()) for j in range(q)])
    sd = float(means.std(ddof=1))
    from scipy import stats
    t = float(means.mean() / (sd / math.sqrt(q))) if sd > 0 else 0.0
    out.update({"lift_t_im": round(t, 2), "im_p": round(float(2 * stats.t.sf(abs(t), q - 1)), 4),
                "im_need": round(float(stats.t.ppf(0.975, q - 1)), 2),
                "im_lifts": [round(float(v), 4) for v in means]})
    return out


TIME_BLOCKS = 4  # "does it hold every year?": each result is also split into this many chronological stretches
STEADY_MIN = 3  # stretches (of TIME_BLOCKS) a cleared result must be ahead in to count as steady


def _time_blocks(lift: np.ndarray, ex: np.ndarray, dates: list[str], k: int = TIME_BLOCKS) -> list[dict]:
    """Split the calls into k chronological stretches of about equal call count, cut on call dates (all calls made on
    one date stay in one stretch; outcomes never decide a cut). Per stretch: its first and last call date, n, the
    lift and beat rate. McLean & Pontiff (2016): an average over a long window can hide an edge that lived in one
    stretch and is gone. Reporting only."""
    if len(lift) < 2 * k:
        return []
    cnt: dict[str, int] = {}
    for d in dates:
        cnt[d] = cnt.get(d, 0) + 1
    n, seen, blk = len(dates), 0, {}
    for d in sorted(cnt):
        blk[d] = min(k - 1, int((seen + cnt[d] / 2) * k / n))  # a date goes where its middle call falls
        seen += cnt[d]
    idx = np.array([blk[d] for d in dates])
    out = []
    for j in range(k):
        m = idx == j
        if not m.any():
            continue
        ds = sorted({d for d, keep in zip(dates, m) if keep})
        out.append({"from": ds[0], "to": ds[-1], "n": int(m.sum()), "lift": round(float(lift[m].mean()), 4),
                    "beat": round(float((ex[m] > 0).mean()), 4)})
    return out


DECAY_MIN_DATES = 30   # call dates before a trend line is fitted
DECAY_T = 2.0          # |t| (overlap-honest) before a trend is called a trend rather than "not yet clear"
CUSUM_ARL_YEARS = 7.0  # a steady edge should raise the alarm about once in this many years of call dates (Philips,
#                        Yashchin & Stein 2003 use ~84 months for a manager with an edge). At 4 years a steady edge
#                        alarmed in about half of simulated 3-year test runs, too often to mean anything
CUSUM_PATHS = 400


def _per_date(x: np.ndarray, dates: list[str]) -> tuple[list[str], np.ndarray]:
    """Mean of x per call date, in date order."""
    by: dict[str, list[float]] = {}
    for d, v in zip(dates, x):
        by.setdefault(d, []).append(float(v))
    keys = sorted(by)
    return keys, np.array([np.mean(by[k]) for k in keys])


def _decay(lift: np.ndarray, dates: list[str], window: int = DAYS) -> dict | None:
    """"Is the edge fading?" (docs/feature_ideas.md 2026-12-05; McLean & Pontiff 2016, Falck, Rej & Thesmar 2022).
    A straight line through each call date's mean lift against time (years). The slope's error counts overlapping
    windows the _se_overlap way (each pair of dates weighted 1 - gap/window), so 90-day windows that share a market path
    are not counted as independent. slope = lift per year; start / now = the line's value at the first and last date;
    half_life = years until the line halves from `now`, only when the slope is negative with |t_nw| >= DECAY_T and the
    line is still above 0. Reporting only: no gate reads it."""
    keys, x = _per_date(lift, dates)
    nd = len(keys)
    if nd < DECAY_MIN_DATES:
        return None
    o = np.array([date.fromisoformat(k).toordinal() for k in keys], dtype=float)
    t = (o - o[0]) / 365.25
    if t[-1] < 0.25:
        return None
    tb = t.mean()
    sxx = float(((t - tb) ** 2).sum())
    b = float(((t - tb) * (x - x.mean())).sum() / sxx)
    a = float(x.mean() - b * tb)
    e = x - a - b * t
    s = (t - tb) * e
    w = np.clip(1.0 - np.abs(o[:, None] - o[None, :]) / float(window), 0.0, None)
    var = float(s @ w @ s) / sxx ** 2 * nd / (nd - 2)
    se = math.sqrt(var) if var > 0 else 0.0
    tn = b / se if se > 0 else 0.0
    now = float(a + b * t[-1])
    half = 0.5 * now / -b if b < 0 and abs(tn) >= DECAY_T and now > 0 else None
    return {"slope": round(b, 4), "t_nw": round(tn, 2), "start": round(a, 4), "now": round(now, 4),
            "half_life": round(half, 2) if half is not None else None, "dates": nd,
            "from": keys[0], "to": keys[-1], "clear": abs(tn) >= DECAY_T}


def cusum(x: np.ndarray, k: float) -> np.ndarray:
    """Page's (1954) one-sided lower CUSUM: S_t = min(0, S_{t-1} + x_t - k), S_0 = 0. x in date order. It drifts down
    only while x runs below k, and an alarm is S_t < -h (Philips, Yashchin & Stein 2003, for managers' excess
    returns). Works on a 1-d series or column-wise on a 2-d array (paths in columns)."""
    s = np.zeros(x.shape[1:]) if x.ndim > 1 else 0.0
    out = np.empty_like(x, dtype=float)
    for i in range(len(x)):
        s = np.minimum(0.0, s + x[i] - k)
        out[i] = s
    return out


def _cusum_h(x: np.ndarray, k: float, length: int, block: int, paths: int = CUSUM_PATHS, seed: int = 7,
             run: int | None = None) -> tuple[float, float | None]:
    """The alarm line h: resample the series' own per-date lifts in blocks of `block` consecutive dates (moving-block
    bootstrap, so the overlap between nearby dates is kept), `paths` paths of `length` dates each, all with the edge it
    actually had. h is set so about 63% of those steady paths alarm within `length` dates, i.e. the average time to a
    false alarm is about `length` dates (for a roughly geometric wait, P(no alarm by its mean) ~ 1/e). With `run`: also
    the share of those steady paths that alarm within their first `run` dates (how often a test this long would alarm
    on a steady edge by chance)."""
    rng = np.random.default_rng(seed)
    n = len(x)
    block = max(1, min(block, n))
    nb = -(-length // block)
    starts = rng.integers(0, n - block + 1, size=(nb, paths))
    idx = (starts[:, None, :] + np.arange(block)[None, :, None]).reshape(nb * block, paths)[:length]
    path = cusum(x[idx], k)
    h = float(-np.quantile(path.min(axis=0), 1 - math.exp(-1)))
    false = float((path[:run].min(axis=0) < -h).mean()) if run else None
    return h, false


def _cusum_backtest(lift: np.ndarray, dates: list[str], window: int = DAYS) -> dict | None:
    """The CUSUM run over the walk-forward test, in date order: when, if ever, would an alarm have said the edge looked
    gone? Reference k = half the edge the series had (its mean per-date lift); h from _cusum_h at CUSUM_ARL_YEARS of
    dates. Only for a positive edge (there is nothing to watch fade otherwise). Reporting only: an alarm is a flag for a
    person, never a switch."""
    keys, x = _per_date(lift, dates)
    nd = len(keys)
    edge = float(x.mean()) if nd else 0.0
    if nd < DECAY_MIN_DATES or edge <= 0:
        return None
    span = (date.fromisoformat(keys[-1]) - date.fromisoformat(keys[0])).days
    if span < 90:
        return None
    per_year = nd / (span / 365.25)
    k = edge / 2
    h, false = _cusum_h(x, k, max(nd, int(round(CUSUM_ARL_YEARS * per_year))), int(round(per_year * window / 365.25)),
                        run=nd)
    s = cusum(x, k)
    hit = np.nonzero(s < -h)[0]
    i_low = int(np.argmin(s))
    return {"k": round(k, 4), "h": round(h, 4), "s": round(float(s[-1]), 4), "low": round(float(s[i_low]), 4),
            "low_date": keys[i_low], "alarm_date": keys[int(hit[0])] if len(hit) else None,
            "alarm": bool(s[-1] < -h), "n_dates": nd, "arl_years": CUSUM_ARL_YEARS,
            "false_rate": round(false, 3) if false is not None else None}


PBO_BLOCKS = 8  # "would we have picked the winner?": CSCV blocks (C(8,4) = 70 in-sample / out-of-sample splits)
PBO_EXCLUDE = ("app (current #1)",)  # its stored score carries look-ahead; the no-look-ahead app row stands in for it


def _date_blocks(dates: list[str], k: int) -> dict:
    """Date -> block index for k chronological blocks of about equal call count (the _time_blocks rule: a date goes
    where its middle call falls, so a date never splits and outcomes never decide a cut)."""
    cnt: dict[str, int] = {}
    for d in dates:
        cnt[d] = cnt.get(d, 0) + 1
    n, seen, blk = len(dates), 0, {}
    for d in sorted(cnt):
        blk[d] = min(k - 1, int((seen + cnt[d] / 2) * k / n))
        seen += cnt[d]
    return blk


def pbo(res: dict, s: int = PBO_BLOCKS, only: tuple | list | None = None, exclude=PBO_EXCLUDE) -> dict:
    """Probability of backtest overfitting (Bailey, Borwein, Lopez de Prado & Zhu 2017, CSCV). res: {method: picks as
    _pick makes them (lift = p[0] - p[1], call date = p[4])}, all scored on the walk-forward test calls. The test calls
    are cut into s chronological blocks on dates; for each of the C(s, s/2) ways to call half the blocks "in-sample",
    the method with the best pooled lift there is the winner, and we see where it ranks on the other half.
    pbo = share of splits where the winner ranks at or below the out-of-sample median (logit <= 0, as in the paper);
    oos_lift_med = the winner's median out-of-sample lift; p_loss = share of splits where it trails the belief average
    out of sample; slope = OLS slope of the winner's out-of-sample on in-sample lift; winners = method -> splits won.
    Only methods with calls in every block take part (n_methods). Reporting only: _passes / fit_production and the
    luck bar never read this."""
    from itertools import combinations
    names = [k for k, v in (res or {}).items() if v and k not in exclude and (only is None or k in only)]
    rows = {k: [(float(p[0] - p[1]), str(p[4])[:10]) for p in res[k] if len(p) >= 5 and p[4]] for k in names}
    pool = sorted({d for r in rows.values() for _, d in r})
    if len(names) < 2 or len(pool) < 2 * s:
        return {}
    ref = max(rows, key=lambda k: len(rows[k]))  # the fullest method sets the blocks' call counts
    blk = _date_blocks([d for _, d in rows[ref]], s)
    # dates some method has but the reference lacks go to the block of the nearest earlier reference date
    ref_dates = sorted(blk)
    for d in pool:
        if d not in blk:
            i = max(0, int(np.searchsorted(ref_dates, d, side="right")) - 1)
            blk[d] = blk[ref_dates[i]]
    sums, cnts, keep = [], [], []
    for k in names:
        sm, ct = np.zeros(s), np.zeros(s)
        for x, d in rows[k]:
            sm[blk[d]] += x
            ct[blk[d]] += 1
        if (ct > 0).all():
            keep.append(k); sums.append(sm); cnts.append(ct)
    if len(keep) < 2:
        return {}
    S, C = np.array(sums), np.array(cnts)
    half = s // 2
    lam, oos_w, is_w, wins = [], [], [], {}
    for ins in combinations(range(s), half):
        m = np.zeros(s, dtype=bool); m[list(ins)] = True
        is_l = S[:, m].sum(1) / C[:, m].sum(1)
        oos_l = S[:, ~m].sum(1) / C[:, ~m].sum(1)
        w = int(np.argmax(is_l))
        below = float((oos_l < oos_l[w]).sum()); ties = float((oos_l == oos_l[w]).sum()) - 1
        omega = (below + 0.5 * ties + 1) / (len(keep) + 1)  # relative rank out of sample, in (0, 1)
        lam.append(math.log(omega / (1 - omega)))
        oos_w.append(float(oos_l[w])); is_w.append(float(is_l[w]))
        wins[keep[w]] = wins.get(keep[w], 0) + 1
    lam_a, oos_a, is_a = np.array(lam), np.array(oos_w), np.array(is_w)
    slope = None
    if is_a.std() > 0:
        slope = round(float(np.polyfit(is_a, oos_a, 1)[0]), 3)
    return {"pbo": round(float((lam_a <= 0).mean()), 3), "n_splits": len(lam), "n_methods": len(keep),
            "n_blocks": s, "oos_lift_med": round(float(np.median(oos_a)), 4),
            "p_loss": round(float((oos_a < 0).mean()), 3), "slope": slope,
            "winners": dict(sorted(wins.items(), key=lambda kv: -kv[1]))}


LEARNED = ("ridge (learned)", "gbm (learned)", "gbm (risk-adjusted)", "neural net (learned)",
           "neural net (risk-adjusted)", "gbm (+ shifted)", "gbm (risk-adjusted, + shifted)")


VS_APP_BASE = "app, no look-ahead"  # the app's #1 the head-to-head compares against (no look-ahead, see _pit_score)
VS_APP_MIN = 100  # disagreements needed before the Brain page quotes a head-to-head


def _vs_app(chosen: list[tuple], base: dict) -> dict:
    """"Is it new?" (Feng, Giglio & Xiu 2020: judge a new signal by what it adds to what's already in hand). chosen:
    [(belief key, index of this method's #1, belief)]; base: {belief key: index of the app's #1 without look-ahead}.
    same_as_app = share of calls where the two #1s are the same idea; on the n_diff calls where they differ,
    lift_diff = this #1's excess minus the app's #1's excess (same belief, so the belief's average cancels), with its
    plain t and overlap-honest t_nw. A rule that mostly agrees and has lift_diff near zero is the app restated.
    Reporting only: _passes / fit_production and the luck bar never read these."""
    rows = [(i, b, base[k]) for k, i, b in chosen if k in base]
    if not rows:
        return {}
    diff = [(float(b["cands"][i]["ex"] - b["cands"][j]["ex"]), str(b.get("date") or "")[:10])
            for i, b, j in rows if i != j]
    out = {"same_as_app": round(1 - len(diff) / len(rows), 4), "n_diff": len(diff)}
    if len(diff) >= 2:
        x = np.array([d for d, _ in diff])
        se = x.std(ddof=1) / math.sqrt(len(x))
        out.update({"lift_diff": round(float(x.mean()), 4), "lift_diff_t": round(float(x.mean() / se), 2) if se > 0 else 0.0})
        if all(d for _, d in diff):
            se_h = max(_se_overlap(x, [d for _, d in diff]), se)  # never below the plain error (see _metrics)
            out["lift_diff_t_nw"] = round(float(x.mean() / se_h), 2) if se_h > 0 else 0.0
    return out


def is_new(results: dict, k: int = 3) -> list[dict]:
    """The k strongest methods other than the app itself (by overlap-honest t, else plain t), each with how often it
    picks the app's #1 and how it does where it doesn't. Reporting only."""
    rows = [(n, m) for n, m in (results or {}).items()
            if n not in ("app (current #1)", VS_APP_BASE) and (m or {}).get("n") and m.get("same_as_app") is not None]
    t = lambda m: float(m.get("lift_t_nw") if m.get("lift_t_nw") is not None else m.get("lift_t") or 0)
    rows.sort(key=lambda r: -t(r[1]))
    keys = ("lift", "lift_t", "lift_t_nw", "same_as_app", "n_diff", "lift_diff", "lift_diff_t", "lift_diff_t_nw",
            "pos_blocks", "n_blocks", "last_block_lift")
    return [{"name": n, **{q: m.get(q) for q in keys}} for n, m in rows[:k]]


# "Does it add to the live rule?" (docs/feature_ideas.md 2026-12-29). Since ranker v2 went live a fixed rule, not the
# old app score, picks the #1 users see, so "is it new?" (_vs_app) answers the wrong question for today. Each other
# fixed rule is also set against the live rule: how often the two pick the same #1, the head-to-head where they differ,
# and an encompassing check (Harvey, Leybourne & Newbold 1998; Feng, Giglio & Xiu 2020): does a plain 50/50 blend of
# the two (each z-scored within the belief, no fitted weight) beat the live rule alone? Strictly reporting only:
# _passes, fit_production, rule_candidates, the luck bar and live_check never read these, and the blend is not a method
# in `results` (so it is not one more try for the luck bar). Hindsight comparisons of rules on practice calls, not of
# what users saw.
VS_LIVE_SHOW = 3  # rules quoted on the Brain page (biggest likely lead first, see vs_live)


def live_rule_name() -> str | None:
    """The fixed rule ranker v2 currently puts the #1 first with (its stored production pick), or None when the live
    ranker isn't an active fixed rule."""
    try:
        r = ranker()
    except Exception:
        return None
    m = str((r or {}).get("model") or "")
    if not r or not r.get("active") or r.get("kind") != "rule" or not m.startswith(RULE_PREFIX):
        return None
    name = m[len(RULE_PREFIX):]
    return name if fixed_rules().get(name) is not None else None


def _diff_stats(diff: list[tuple], key: str) -> dict:
    """diff: [(difference, call date)]. {key, key_t, key_t_nw, key_t_im} as _vs_app reports them, plus the block t."""
    out: dict = {}
    if len(diff) < 2:
        return out
    x = np.array([d for d, _ in diff], dtype=float)
    se = x.std(ddof=1) / math.sqrt(len(x))
    out[key] = round(float(x.mean()), 4)
    out[key + "_t"] = round(float(x.mean() / se), 2) if se > 0 else 0.0
    dts = [d for _, d in diff]
    if all(dts):
        se_h = max(_se_overlap(x, dts), se)  # never below the plain error (see _metrics)
        out[key + "_t_nw"] = round(float(x.mean() / se_h), 2) if se_h > 0 else 0.0
        bt = _block_t(x, dts)
        if bt and bt.get("lift_t_im") is not None:
            out[key + "_t_im"] = bt["lift_t_im"]
            out[key + "_im_q"] = bt["im_q"]
    return out


def _vs_live(chosen: list[tuple], base: dict, live_fn, fn) -> dict:
    """chosen: [(belief key, index of this rule's #1, belief)]; base: {belief key: index of the live rule's #1}.
    same_as_live / n_diff_live / lift_diff_live (+ t, t_nw, block t) as _vs_app does against the old app's #1;
    enc_live = the 50/50 blend's #1 excess minus the live rule's #1 excess, averaged over every call (0 where they pick
    the same), with the same t's; enc_same = share of calls where the blend keeps the live rule's #1."""
    rows = [(i, b, base[k]) for k, i, b in chosen if k in base]
    if not rows:
        return {}
    day = lambda b: str(b.get("date") or "")[:10]
    diff = [(float(b["cands"][i]["ex"] - b["cands"][j]["ex"]), day(b)) for i, b, j in rows if i != j]
    out = {"same_as_live": round(1 - len(diff) / len(rows), 4), "n_diff_live": len(diff)}
    out.update(_diff_stats(diff, "lift_diff_live"))
    enc, same = [], 0
    for _, b, j in rows:
        k = _top(b, composite_scores(b, [live_fn, fn]))
        same += k == j
        enc.append((float(b["cands"][k]["ex"] - b["cands"][j]["ex"]), day(b)))
    out["enc_same"] = round(same / len(rows), 4)
    out.update(_diff_stats(enc, "enc_live"))
    return out


# ---------------------------------------------------------------------------------------------------------------
# "Longs and shorts separately" (docs/feature_ideas.md, 2027-01-01). Every fixed rule is applied to both sides of a call
# (directional inputs flip sign on a bearish call) and every number above pools the two. Stambaugh, Yu & Yuan (2012) and
# Israel & Moskowitz (2013) find anomaly profits split unevenly between the long and short legs, differently per anomaly,
# so each method's #1s are also scored on bullish and bearish calls apart. Strictly reporting only: _passes,
# fit_production, the luck bar and live_check never read it, and a "long-only" version of a rule would be a new rule
# that has to be counted as a try if it is ever scored.

BY_DIR_MIN = 30     # a side with fewer #1s than this gets n only (its t would be mostly noise)
BY_DIR_TRUST = 500  # per-side reads under this many calls are flagged thin ("don't act on a single side")
BY_DIR_SHOW = 3     # luck.by_dir: the methods with the largest |dir_gap_t_nw|


def _side(picks: list[tuple], window: int = DAYS) -> tuple[dict, float]:
    """One side's lift of the #1 over the belief's average idea: n, lift, plain t, overlap-honest t (never below the
    plain error, as _metrics), the risk-matched lift and the separate-stretch t. Returns (row, overlap-honest se)."""
    n = len(picks)
    if n < BY_DIR_MIN:
        return {"n": n}, 0.0
    lift = np.array([p[0] - p[1] for p in picks], dtype=float)
    se_p = float(lift.std(ddof=1) / math.sqrt(n))
    dts = [str(p[4])[:10] for p in picks] if len(picks[0]) >= 5 and all(p[4] for p in picks) else None
    se = max(_se_overlap(lift, dts, window), se_p) if dts else se_p
    row = {"n": n, "lift": round(float(lift.mean()), 4), "lift_t": round(float(lift.mean() / se_p), 2) if se_p > 0 else 0.0,
           "lift_t_nw": round(float(lift.mean() / se), 2) if se > 0 else 0.0, "thin": n < BY_DIR_TRUST}
    if len(picks[0]) >= 4:
        row["lift_adj"] = round(float(np.mean([p[2] - p[3] for p in picks])), 4)
    if dts:
        im = _block_t(lift, dts, window)
        if im and im.get("lift_t_im") is not None:
            row.update({"lift_t_im": im["lift_t_im"], "im_q": im["im_q"]})
    return row, se


def by_direction(picks: list[tuple], bearish: list[bool], window: int = DAYS) -> dict | None:
    """A method's #1s split by the chosen idea's direction: {bull, bear, dir_gap, dir_gap_t_nw}. dir_gap = bullish lift
    minus bearish lift; its t uses the two sides' overlap-honest errors as independent (they are different calls, but
    share market days, so read it as a guide, not a test). None when the lists don't line up."""
    if not picks or len(picks) != len(bearish):
        return None
    bull = [p for p, s in zip(picks, bearish) if not s]
    bear = [p for p, s in zip(picks, bearish) if s]
    (rb, sb), (rs, ss) = _side(bull, window), _side(bear, window)
    out = {"bull": rb, "bear": rs}
    if "lift" in rb and "lift" in rs:
        gap = rb["lift"] - rs["lift"]
        se = math.sqrt(sb * sb + ss * ss)
        out.update({"dir_gap": round(gap, 4), "dir_gap_t_nw": round(gap / se, 2) if se > 0 else 0.0})
    return out


def by_dir_summary(results: dict, live: str | None = None, k: int = BY_DIR_SHOW) -> dict:
    """luck.by_dir: the live rule first (when it has a split), then the k methods whose long and short sides differ
    most (largest |dir_gap_t_nw|). Reporting only."""
    rows = {n: r["by_dir"] for n, r in (results or {}).items() if (r or {}).get("by_dir", {}).get("dir_gap") is not None}
    top = sorted(rows, key=lambda n: -abs(rows[n]["dir_gap_t_nw"]))[:k]
    slim = lambda d: {s: {q: d[s].get(q) for q in ("n", "lift", "lift_t_nw", "lift_t_im", "thin")} for s in ("bull", "bear")}
    row = lambda n: {"name": n, **slim(rows[n]), "dir_gap": rows[n]["dir_gap"], "dir_gap_t_nw": rows[n]["dir_gap_t_nw"]}
    return {"live": row(live) if live in rows else None, "top": [row(n) for n in top],
            "min_calls": BY_DIR_TRUST, "note": "reporting only; hindsight test calls; each side has about half the calls"}


def vs_live(results: dict, live: str | None, k: int = VS_LIVE_SHOW, shrink: dict | None = None) -> dict:
    """The Brain page's summary: the live rule's name and the k strongest other rules that were set against it.
    "Strongest" is the likely size of the lead once luck across the pack is allowed for (shrink_lifts' lift_eb, the
    same measure the page quotes for today's rule), so a rule with a big, steady lead isn't pushed out by one with a
    smaller lead and a slightly tighter t; rules shrink_lifts left out follow, by overlap-honest t (else plain t).
    Without a usable shrink it falls back to t alone (order "t"). Reporting only."""
    if not live:
        return {}
    rows = [(n, m) for n, m in (results or {}).items() if n != live and (m or {}).get("n") and m.get("same_as_live") is not None]
    t = lambda m: float(m.get("lift_t_nw") if m.get("lift_t_nw") is not None else m.get("lift_t") or 0)
    eb = {n: float(v["lift_eb"]) for n, v in ((shrink or {}).get("rules") or {}).items()
          if isinstance(v, dict) and v.get("lift_eb") is not None}
    order = "likely" if any(n in eb for n, _ in rows) else "t"
    rows.sort(key=lambda r: (r[0] not in eb, -eb.get(r[0], 0.0), -t(r[1]), r[0]))
    keys = ("lift", "lift_t", "lift_t_nw", "same_as_live", "n_diff_live", "lift_diff_live", "lift_diff_live_t",
            "lift_diff_live_t_nw", "lift_diff_live_t_im", "lift_diff_live_im_q", "enc_live", "enc_live_t",
            "enc_live_t_nw", "enc_live_t_im", "enc_same")
    lm = (results or {}).get(live) or {}
    return {"live": live, "live_lift": lm.get("lift"), "live_lift_t_nw": lm.get("lift_t_nw"),
            "live_lift_eb": eb.get(live), "rules": len(rows), "order": order,
            "rows": [{"name": n, **{q: m.get(q) for q in keys}, "lift_eb": eb.get(n)} for n, m in rows[:k]]}


COMPOSITE = "equal-weight composite (chosen in-fold)"
COMP_MIN_T = 2.0     # a rule joins a fold's composite only with training lift > 0 and plain training t >= this
COMP_MAX = 8          # at most this many rules per fold, strongest training t first
COMP_OVERLAP = 0.70   # a rule whose training #1 matches an already-kept rule's more often than this is a near copy


def composite_members(train: list[dict], rules: dict, min_t: float = COMP_MIN_T, k: int = COMP_MAX,
                      overlap: float = COMP_OVERLAP) -> list[tuple[str, float]]:
    """"Many weak signals, one vote" (DeMiguel, Garlappi & Uppal 2009; Claeskens et al. 2016): which fixed rules join
    one walk-forward fold's equal-weight composite. Judged on that fold's TRAINING calls only (the same 90-day embargo
    as every other method), with a cutoff fixed here before any run: training lift > 0, plain t >= min_t, at most k,
    strongest t first, skipping near copies (training #1 the same as a kept rule's on more than `overlap` of calls).
    Returns [(rule, training t)]. Reporting only: no gate, ranking or grading reads it."""
    if len(train) < 2:
        return []
    base = np.array([float(np.mean([c["ex"] for c in b["cands"]])) for b in train])
    rows = []
    for name, fn in rules.items():
        try:
            idx = np.array([_top(b, [fn(c["f"]) for c in b["cands"]]) for b in train])
        except Exception:
            continue
        lift = np.array([float(b["cands"][i]["ex"]) for b, i in zip(train, idx)]) - base
        se = lift.std(ddof=1) / math.sqrt(len(lift))
        t = float(lift.mean() / se) if se > 0 else 0.0
        if lift.mean() > 0 and t >= min_t:
            rows.append((t, name, idx))
    rows.sort(key=lambda r: (-r[0], r[1]))
    kept: list[tuple[float, str, np.ndarray]] = []
    for t, name, idx in rows:
        if any(float(np.mean(idx == q)) > overlap for _, _, q in kept):
            continue
        kept.append((t, name, idx))
        if len(kept) >= k:
            break
    return [(name, round(t, 2)) for t, name, _ in kept]


def composite_scores(b: dict, fns: list) -> np.ndarray:
    """The composite's score for each of a belief's ideas: every kept rule's scores z-scored within the belief (so a
    rule on a wide scale doesn't outvote one on a narrow scale), then a plain average. No fitted weights."""
    tot = np.zeros(len(b["cands"]))
    for fn in fns:
        s = np.array([float(fn(c["f"])) for c in b["cands"]])
        sd = s.std()
        if sd > 1e-9:
            tot += (s - s.mean()) / sd
    return tot / max(1, len(fns))


def composite_summary(results: dict, comp: dict, singles: list[str]) -> dict:
    """What the Brain page says about the composite: its own numbers next to the median and the best single rule
    (by overlap-honest t, else plain t) among `singles`, plus how often each rule was kept. Reporting only."""
    m = (results or {}).get(COMPOSITE) or {}
    if not m.get("n"):
        return {}
    t = lambda r: float(r.get("lift_t_nw") if r.get("lift_t_nw") is not None else r.get("lift_t") or 0)
    rows = [(n, results[n]) for n in singles if (results.get(n) or {}).get("n")]
    keys = ("n", "lift", "lift_t", "lift_t_nw", "pos_blocks", "n_blocks", "last_block_lift", "same_as_app", "n_diff",
            "lift_diff", "lift_diff_t", "lift_diff_t_nw")
    out = {"name": COMPOSITE, **{q: m.get(q) for q in keys}, **(comp or {})}
    if rows:
        ts = sorted(t(r) for _, r in rows)
        bn, br = max(rows, key=lambda x: t(x[1]))
        out.update({"singles": len(rows), "median_single_t": round(float(np.median(ts)), 2),
                    "beats_singles": sum(1 for v in ts if t(m) > v),
                    "best_single": {"name": bn, "lift": br.get("lift"), "lift_t": br.get("lift_t"),
                                    "lift_t_nw": br.get("lift_t_nw"), "pos_blocks": br.get("pos_blocks"),
                                    "n_blocks": br.get("n_blocks")}})
    return out


def mix_scores(app, model, w: float) -> np.ndarray:
    """The app's score with a model mixed in, exactly as the engine does it live: the model's scores are put on the
    app's scale for this belief (z-scored, clipped to +-2, times the app's spread, at least 0.08), then weighted."""
    a, m = np.asarray(app, dtype=float), np.asarray(model, dtype=float)
    if len(a) < 2:
        return a
    z = np.clip((m - m.mean()) / m.std(), -2.0, 2.0) if m.std() > 1e-9 else np.zeros_like(m)
    return (1 - w) * a + w * (a.mean() + z * max(float(a.std()), 0.08))


def _by_confidence(picks: list[tuple], spreads: list[float]) -> dict:
    """Split a candidate's walk-forward picks into thirds by confidence (how far the top idea's score stood out from
    the belief's average) and score each third. cuts are the two spread values between the thirds."""
    a = np.array(spreads)
    q1, q2 = (float(x) for x in np.quantile(a, [1 / 3, 2 / 3]))
    out = {"cuts": [round(q1, 6), round(q2, 6)]}
    for name, lo, hi in (("low", -np.inf, q1), ("mid", q1, q2), ("high", q2, np.inf)):
        out[name] = _metrics([p for p, x in zip(picks, a) if lo < x <= hi])
    return out


def confidence_label(spread: float, cuts) -> str:
    """'high' / 'medium' / 'low' for a live call, using the walk-forward cuts of the model that scored it."""
    if not cuts or len(cuts) != 2:
        return ""
    return "high" if spread > cuts[1] else "medium" if spread > cuts[0] else "low"


def confidence_backed(conf) -> bool:
    """Whether the confidence badge may be shown to users: only while the test it rests on backs its promise (the most
    confident third of #1 picks beat the belief's average idea by more than the least confident third). On 2026-11-15
    the no-look-ahead thirds read high +0.2 / mid +0.9 / low +0.5 pts, so a green "High confidence" told users the
    opposite of the evidence. The label is still recorded on the pick (features.rv2_conf) for the live forward test."""
    try:
        hi, lo = (conf or {}).get("high") or {}, (conf or {}).get("low") or {}
        return bool(hi.get("n")) and bool(lo.get("n")) and float(hi.get("lift") or 0) > float(lo.get("lift") or 0)
    except (TypeError, ValueError, AttributeError):
        return False


def _lead(b: dict) -> list[int]:
    """Which of a belief's ideas can be its #1. The engine sorts ideas in the belief's own direction first
    (engine._leads: on a bullish belief a short on a competitor can only follow the longs), so a ranker can only
    reorder within that group. Tests choose the #1 the same way, or a model gets credit (or blame) for a #1 users
    could never be shown. On 2026-11-11 data, 39% of graded 90-day practice beliefs mixed both directions, and in
    bullish ones the opposite-direction ideas averaged +2.85% vs -0.60% for the longs."""
    idx = [i for i, c in enumerate(b["cands"]) if c.get("lead", True)]
    return idx or list(range(len(b["cands"])))


def _top(b: dict, scores) -> int:
    """Index of the #1 idea for these scores, as the engine would show it (best score within the lead group)."""
    return max(_lead(b), key=lambda i: scores[i])


def _choose(b: dict, score: Callable[[dict], float]) -> tuple:
    return _pick(b, b["cands"][_top(b, [score(c["f"]) for c in b["cands"]])])


def _pick(b: dict, c: dict) -> tuple:
    # 6th: the belief's mean excess with every idea's outcome winsorized (run() sets b["wmean"]); None outside run()
    # 7th: the share of the belief's ideas that beat the S&P (the base rate beside the #1's beat rate; reporting only)
    return (c["ex"], float(np.mean([x["ex"] for x in b["cands"]])),
            c["exa"], float(np.mean([x["exa"] for x in b["cands"]])), b.get("date"), b.get("wmean"),
            float(np.mean([x["ex"] > 0 for x in b["cands"]])))


WINSOR_Q = 0.01  # the outlier check clips outcomes at the 1st / 99th percentile of the run's test-period ideas


def winsor_cuts(beliefs: list[dict], q: float = WINSOR_Q) -> tuple[float, float] | None:
    """Cut points for the outlier check (Adams, Hayunga, Mansi, Reeb & Verardi 2019): the q / 1-q quantiles of every
    candidate's 90-day excess in these beliefs, computed per run from outcomes already graded, so every rule is clipped
    at the same place and no rule's choice is looked ahead at. Reporting only."""
    xs = [float(c["ex"]) for b in beliefs for c in b["cands"]]
    if len(xs) < 50:
        return None
    lo, hi = (float(v) for v in np.quantile(np.array(xs), [q, 1 - q]))
    return (lo, hi) if hi > lo else None


def _fit_ridge(train: list[dict], keys: list[str], alpha: float = 5.0):
    x, y = _xy(train, keys, "rel")
    mu, sd = x.mean(0), x.std(0) + 1e-9
    xs = (x - mu) / sd
    w = np.linalg.solve(xs.T @ xs + alpha * np.eye(len(keys)), xs.T @ y)
    return lambda f: float(((np.array([f[k] for k in keys]) - mu) / sd) @ w), dict(zip(keys, np.round(w, 4).tolist()))


def _matrix(beliefs: list[dict], keys: list[str]) -> np.ndarray:
    """Ideas x keys, sliced straight from the compact rows (no per-value Python floats: this was a memory peak)."""
    cols = [FeatRow.IDX[k] for k in keys]
    rows = [c["f"].v[cols] for b in beliefs for c in b["cands"]]
    return np.vstack(rows) if rows else np.zeros((0, len(keys)))


class MLPRanker:
    """A small neural network for ranker v2: same inputs and within-belief label as the trees. Inputs are standardized
    on the training rows, the label is scaled to unit spread, and a few seeds are averaged (one net's result moves with
    its random start). Picklable, so the nightly refit can store it like the tree model."""
    SEEDS = (7, 8, 9, 10, 11)

    def __init__(self, x: np.ndarray, y: np.ndarray, hidden=(32,), alpha: float = 1.0):
        from sklearn.neural_network import MLPRegressor
        self.mu, self.sd = x.mean(0), x.std(0) + 1e-9
        xs = np.clip((x - self.mu) / self.sd, -5, 5)
        self.ys = float(y.std()) + 1e-9
        self.nets = [MLPRegressor(hidden_layer_sizes=hidden, alpha=alpha, learning_rate_init=1e-3, max_iter=200,
                                  early_stopping=True, n_iter_no_change=10, random_state=k).fit(xs, y / self.ys)
                     for k in self.SEEDS]

    def predict(self, x: np.ndarray) -> np.ndarray:
        xs = np.clip((np.asarray(x, dtype=float) - self.mu) / self.sd, -5, 5)
        return np.mean([n.predict(xs) for n in self.nets], axis=0)


def _xy(train: list[dict], keys: list[str], label: str):
    """Training inputs and labels: only ideas that have something to be ranked against inside their group (see load)."""
    mask = np.array([c.get("train", True) for b in train for c in b["cands"]], dtype=bool)
    x = _matrix(train, keys)[mask] if len(mask) else _matrix(train, keys)
    y = np.array([max(-0.5, min(0.5, c[label])) for b in train for c in b["cands"] if c.get("train", True)])
    return x, y


def _fit_mlp(train: list[dict], keys: list[str], label: str = "rel"):
    m = MLPRanker(*_xy(train, keys, label))
    return lambda f: float(m.predict(np.array([[f[k] for k in keys]]))[0])


# 2026-12-03 brain upgrade: the "neural net (screened inputs)" candidate (2026-11-23) was removed. It trailed the
# unscreened net on every refit checked (+0.68% vs +1.50% Dec 1, +0.66% vs +1.70% Dec 3), won 0 of 70 CSCV splits
# among learned models (the unscreened net won 59), and its per-group correlation screen dropped the two strongest
# single rules (z_rskew kept in 2 of 5 folds, z_amihud in 1). Its name stays in research:tries, so the luck bar still
# counts it. ScreenedModel stays below only so a stored ranker blob from that period still unpickles.


class ScreenedModel:
    """A model trained on a subset of the ranker's inputs that still takes the full input matrix (columns in `keys`
    order), so the engine, live_check and the ridge fallback keep one shared key list. Picklable."""

    def __init__(self, model, idx: list[int], kept: list[str]):
        self.model, self.idx, self.kept = model, list(idx), list(kept)

    def predict(self, x: np.ndarray) -> np.ndarray:
        return self.model.predict(np.asarray(x, dtype=float)[:, self.idx])


def _fit_gbm(train: list[dict], keys: list[str], label: str = "rel"):
    from sklearn.ensemble import HistGradientBoostingRegressor
    x, y = _xy(train, keys, label)
    m = HistGradientBoostingRegressor(max_depth=3, learning_rate=0.05, max_iter=150, min_samples_leaf=40,
                                      l2_regularization=1.0, random_state=7).fit(x, y)
    return lambda f: float(m.predict(np.array([[f[k] for k in keys]]))[0])


TRIES_KEY = "research:tries"  # every method name research has ever scored, so dropped rules still count
LUCK_ALPHA = 0.05


def _p_two_sided(t: float) -> float:
    return math.erfc(abs(float(t or 0.0)) / math.sqrt(2.0))


def _bar(m: int, alpha: float = LUCK_ALPHA) -> float:
    """Bonferroni two-sided critical t: with m methods tested, |t| must reach this before a 5% false alarm is likely
    for even one of them."""
    from statistics import NormalDist
    return float(NormalDist().inv_cdf(1.0 - alpha / (2.0 * max(1, m))))


def _holm(ts: dict, m: int, alpha: float = LUCK_ALPHA) -> set:
    """Holm step-down at `alpha` over m tests (m >= len(ts): untested past tries count too). A method clears only with
    a positive t. Assumes roughly independent tests; ours are correlated, so this errs on the strict side."""
    order = sorted(ts.items(), key=lambda kv: _p_two_sided(kv[1]))
    ok = set()
    for k, (name, t) in enumerate(order):
        if _p_two_sided(t) > alpha / max(1, m - k):
            break
        if t > 0:
            ok.add(name)
    return ok


def luck(results: dict, tries_ever: int | None = None) -> dict:
    """The luck bar (Harvey, Liu & Zhu 2016; Bailey & Lopez de Prado 2014): the more ways we try to pick the #1, the
    likelier one looks good by chance, so judge every method against how many were tried. Reporting only: the
    ranker v2 gate (_passes / fit_production) does not read this."""
    names = [k for k, v in (results or {}).items() if (v or {}).get("n")]
    m = max(len(names), int(tries_ever or 0))
    raw = {k: float(results[k].get("lift_t", 0) or 0) for k in names}
    adj = {k: float(results[k]["lift_adj_t"]) for k in names if results[k].get("lift_adj_t") is not None}
    clear, clear_adj = _holm(raw, m), _holm(adj, m)
    out = {"tests": len(names), "tries_ever": m, "alpha": LUCK_ALPHA, "bar": round(_bar(len(names)), 2),
           "bar_ever": round(_bar(m), 2), "clear": sorted(clear, key=lambda k: -raw[k]),
           "clear_adj": sorted(clear_adj, key=lambda k: -adj[k]),
           "app_clears": "app (current #1)" in clear, "app_clears_adj": "app (current #1)" in clear_adj}
    # the same bar on overlap-honest t's (_metrics lift_t_nw): a stricter lens, reporting only
    nw = {k: float(results[k]["lift_t_nw"]) for k in names if results[k].get("lift_t_nw") is not None}
    if nw:
        nwa = {k: float(results[k]["lift_adj_t_nw"]) for k in names if results[k].get("lift_adj_t_nw") is not None}
        c_nw, c_nwa = _holm(nw, m), _holm(nwa, m)
        app = results.get("app (current #1)") or {}
        out.update({"clear_nw": sorted(c_nw, key=lambda k: -nw[k]), "clear_adj_nw": sorted(c_nwa, key=lambda k: -nwa[k]),
                    "app_clears_nw": "app (current #1)" in c_nw, "app_clears_adj_nw": "app (current #1)" in c_nwa,
                    "app_t": app.get("lift_t"), "app_t_nw": app.get("lift_t_nw"),
                    "app_dates": app.get("dates"), "app_n_eff": app.get("n_eff"),
                    **{f"app_{k}": app[k] for k in ("im_q", "lift_t_im", "im_need", "im_lifts", "im_from", "im_to")
                       if app.get(k) is not None}})
    # the same bar on outlier-clipped lifts (_metrics lift_w_t): does an edge survive without its few huge calls?
    w = {k: float(results[k]["lift_w_t"]) for k in names if results[k].get("lift_w_t") is not None}
    if w:
        app = results.get("app (current #1)") or {}
        c_w = _holm(w, m)
        out.update({"clear_w": sorted(c_w, key=lambda k: -w[k]), "app_clears_w": "app (current #1)" in c_w,
                    "app_lift": app.get("lift"), "app_lift_w": app.get("lift_w"), "app_lift_w_t": app.get("lift_w_t"),
                    "app_lift_med": app.get("lift_med"), "app_top10_share": app.get("top10_share")})
    # does it hold in every stretch of time? a cleared result ahead in fewer than STEADY_MIN stretches may be an episode
    bl = {k: results[k] for k in names if results[k].get("pos_blocks") is not None}
    if bl:
        ok = lambda k: k in bl and bl[k]["pos_blocks"] >= min(STEADY_MIN, bl[k].get("n_blocks") or TIME_BLOCKS)
        pick = lambda r: {q: (r or {}).get(q) for q in ("blocks", "pos_blocks", "n_blocks", "last_block_lift", "block_spread",
                                                         "decay", "cusum")}
        out.update({"steady": [k for k in out["clear"] if ok(k)], "steady_min": STEADY_MIN,
                    "app_blocks": pick(results.get("app (current #1)")), "app_pit_blocks": pick(results.get(VS_APP_BASE))})
        if "clear_nw" in out:
            out["steady_nw"] = [k for k in out["clear_nw"] if ok(k)]
    return out


def _tries(names) -> int:
    """Add this run's method names to the running set of everything research has ever scored; return its size."""
    try:
        row = db.query_one("SELECT v FROM kv_cache WHERE k = ?", (TRIES_KEY,))
        seen = set(json.loads(row["v"]) if row and row.get("v") else [])
    except Exception:
        seen = set()
    seen |= set(names)
    try:
        db.execute("DELETE FROM kv_cache WHERE k = ?", (TRIES_KEY,))
        db.execute("INSERT INTO kv_cache (k, v, created_at) VALUES (?,?,?)",
                   (TRIES_KEY, json.dumps(sorted(seen)), datetime.now(timezone.utc).isoformat()))
    except Exception:
        pass
    return len(seen)


class _Reads:
    """Stands in for a candidate row and records which keys a rule reads (so each rule's inputs are never
    listed by hand and can't drift from its code)."""
    def __init__(self):
        self.keys: set[str] = set()

    def __getitem__(self, k: str) -> float:
        self.keys.add(k)
        return 0.0

    def get(self, k: str, default: float = 0.0) -> float:
        return self[k]


def rule_inputs(fn) -> list[str]:
    """The stored features a fixed rule reads ("z_seas" -> "seas"), limited to COV_KEYS."""
    r = _Reads()
    try:
        fn(r)
    except Exception:
        return []
    out = {k[2:] if k.startswith("z_") else k for k in r.keys}
    return sorted(k for k in out if k in COV_BIT)


def coverage(beliefs: list[dict]) -> dict:
    """Share of candidates that stored each feature, and the share of those that stored exactly 0. Counts only."""
    n, miss, zero = 0, dict.fromkeys(COV_KEYS, 0), dict.fromkeys(COV_KEYS, 0)
    for b in beliefs:
        for c in b["cands"]:
            n += 1
            m, z = int(c.get("miss", 0)), int(c.get("zero", 0))
            if m or z:
                for k, bit in COV_BIT.items():
                    if m & bit:
                        miss[k] += 1
                    elif z & bit:
                        zero[k] += 1
    if not n:
        return {"n": 0, "share": {}, "zero_share": {}}
    return {"n": n, "share": {k: round(1 - miss[k] / n, 4) for k in COV_KEYS},
            "zero_share": {k: round(zero[k] / max(1, n - miss[k]), 4) for k in COV_KEYS}}


def provisional(fixed: dict, cov: dict, ok: float = COVERAGE_OK) -> dict:
    """{rule: {feature: coverage}} for each fixed rule that reads a feature still under `ok` (still filling in)."""
    share = cov.get("share") or {}
    out = {}
    for name, fn in fixed.items():
        if fn is None:
            continue
        low = {k: share[k] for k in rule_inputs(fn) if k in share and share[k] < ok}
        if low:
            out[name] = low
    return out


def learn_keys(cov: dict, ok: float = COVERAGE_OK) -> list[str]:
    """The inputs the learned rankers (ridge, trees, neural net) may use: every z-scored feature (and interaction)
    whose stored values cover at least `ok` of the graded ideas. A feature the scout just added is filled in over days
    by `enrich`; until then most ideas carry a placeholder (NEUTRAL or 0), so the models fit the fill pattern, not the
    feature, and live calls (always fully filled) look unlike training. On 2026-11-17 `delay` was 12.6% filled, ridge
    gave z_delay a weight as large as z_vol60's, and on the same 4,391 beliefs with deterministic seeds the neural net
    (risk-adjusted) fell from +0.96% lift (t 3.14, live since that morning) to +0.62% (t 1.95) and switched off. The
    fixed rule for a new feature is still scored (marked provisional) while it fills; it joins the learned models once
    filled. Never adds inputs, only holds back unfilled ones."""
    share = (cov or {}).get("share") or {}
    low = {k for k, v in share.items() if v < ok}
    if not low:
        return list(ZKEYS)
    bad = {f"zx_{a}_{g}" for a, g in INTERACTIONS if a in low or g in low}
    return [k for k in ZKEYS if k not in bad and not (k.startswith("z_") and k[2:] in low)]


def fixed_rules() -> dict:
    """Every fixed way to pick a belief's #1 that research scores (name -> rule on a FeatRow; None = the app's own
    #1, stored or rebuilt). New idea-log rules go here. Used by run() and realtime_scores()."""
    return {
        "app (current #1)": None,
        # the same app ordering without look-ahead (see _pit_score); reported, not (yet) the gate's bar
        "app, no look-ahead": None,
        "momentum (z_mom60)": lambda f: f["z_mom60"],
        "rel strength (z_rs60)": lambda f: f["z_rs60"],
        "1y trend (z_mom250)": lambda f: f["z_mom250"],
        # idea log (docs/research_ideas.md), added 2026-11-02: Jegadeesh & Titman 12-1 momentum
        "12-1 momentum (z_mom_12_1)": lambda f: f["z_mom_12_1"],
        # idea log, added 2026-11-03: frog in the pan — 12-1 momentum that arrived steadily, not in jumps
        "smooth 12-1 momentum (frog in the pan)": lambda f: f["z_mom_12_1"] - f["z_fip_id"],
        # idea log, added 2026-11-04: residual momentum — 12-1 move beyond what the stock's SPY beta explains
        "residual 12-1 momentum (z_resid_mom)": lambda f: f["z_resid_mom"],
        # idea log, added 2026-11-05: betting against beta — low-beta stock for a long, high-beta for a short
        "betting against beta (-z_beta)": lambda f: -f["z_beta"],
        # idea log, added 2026-11-06: MAX effect — avoid lottery-like stocks for longs, short them for bearish calls
        "avoid lottery stocks (-z_max5)": lambda f: -f["z_max5"],
        # idea log, added 2026-11-09: Novy-Marx "echo" — momentum from 12 to 7 months ago, not the recent six
        "intermediate momentum (z_mom_12_7)": lambda f: f["z_mom_12_7"],
        # idea log, added 2026-11-10: moving average distance — 21-day average far above the 200-day (below, for shorts)
        "moving average distance (z_mad)": lambda f: f["z_mad"],
        # idea log, added 2026-11-11: Amihud illiquidity premium — the less liquid stock for a long, the most liquid
        # for a short (illiquid stocks have earned more, so the liquid one is the weaker side of a bearish call)
        "illiquidity premium (z_amihud)": lambda f: f["z_amihud"],
        # idea log, added 2026-11-12: continuing overreaction — heavy volume on up months for a long (down, for a short)
        "continuing overreaction (z_co)": lambda f: f["z_co"],
        # idea log, added 2026-11-13: return seasonality — the stock that did best in the same ~3 months of past years
        # (worst, for a short)
        "same season, past years (z_seas)": lambda f: f["z_seas"],
        # idea log, added 2026-11-14: downside risk premium — the stock that falls hardest on bad market days beyond
        # its plain beta for a long (the least exposed, for a short)
        "downside beta premium (z_dbeta)": lambda f: f["z_dbeta"],
        # idea log, added 2026-11-14: short-term reversal (Jegadeesh 1990) — last month's loser for a long (last month's
        # winner, for a short); uses the stored 20-session return, so nothing to backfill
        "short-term reversal (-z_mom20)": lambda f: -f["z_mom20"],
        # idea log, added 2026-11-14: idiosyncratic volatility puzzle (Ang et al. 2006) — the stock with the calmest
        # last month beyond what the market explains for a long (the wildest, for a short)
        "low idiosyncratic vol (-z_ivol)": lambda f: -f["z_ivol"],
        # idea log, added 2026-11-15: long-term reversal (De Bondt & Thaler 1985) — the stock that fell most from ~3 years
        # to ~1 year ago for a long (the one that rose most, for a short); the latest year is skipped
        "long-term reversal (-z_ltr)": lambda f: -f["z_ltr"],
        # idea log, added 2026-11-16: price delay premium (Hou & Moskowitz 2005) — the stock whose price follows the
        # market weeks late for a long (the one that reacts at once, for a short)
        "price delay premium (z_delay)": lambda f: f["z_delay"],
        # idea log, added 2026-11-17: realized skewness (Amaya, Christoffersen, Jacobs & Vasquez 2015) — the stock with
        # the most left-skewed recent daily returns for a long (the most right-skewed, lottery-like one, for a short)
        "avoid right-skewed stocks (-z_rskew)": lambda f: -f["z_rskew"],
        # idea log, added 2026-11-18: coskewness (Harvey & Siddique 2000) — the stock that does worst when the market
        # swings hardest (most negative coskewness, which investors pay to avoid) for a long (most positive, for a short)
        "negative coskewness premium (-z_coskew)": lambda f: -f["z_coskew"],
        # idea log, added 2026-11-21: variability of trading activity (Chordia, Subrahmanyam & Anshuman 2001) — the stock
        # whose dollar volume has been steadiest for a long (the one whose trading swings the most, for a short)
        "steady trading activity (-z_cvvol)": lambda f: -f["z_cvvol"],
        # idea log, added 2026-11-21 (late): timing of the 52-week high (Bhootra & Hur 2013) — the stock that set its 52-week
        # high most recently for a long (the one whose high is the most distant, for a short)
        "recent 52-week high (-z_hi_age)": lambda f: -f["z_hi_age"],
        # idea log, added 2026-11-21 (night): level of trading activity (Brennan, Chordia & Subrahmanyam 1998) — the
        # stock with the least dollar volume for a long (the most heavily traded one, for a short)
        "low dollar volume (-z_ldvol)": lambda f: -f["z_ldvol"],
        # idea log, added 2026-11-22: volatility of volatility (Baltussen, van Bekkum & van der Grient 2018) — the stock
        # whose own risk has been steadiest month to month for a long (the one whose volatility swings most, for a short)
        "steady volatility (-z_vov)": lambda f: -f["z_vov"],
        # idea log, added 2026-11-23: risk-adjusted momentum (MSCI Momentum Indexes) — the stock with the best 6- and
        # 12-month return (skipping the latest month) per unit of 3-year weekly volatility for a long (the worst, for a short)
        "risk-adjusted momentum (z_rmom)": lambda f: f["z_rmom"],
        # idea log, added 2026-12-03: exponential-regression momentum (Clenow, "Stocks on the Move") — the stock with the
        # steepest, cleanest 90-session log-price trend (annualized slope x R^2) for a long (the weakest, for a short)
        "exponential-regression momentum (z_eslope)": lambda f: f["z_eslope"],
        # idea log, added 2026-12-04: post-earnings drift via the earnings announcement return (Chan, Jegadeesh &
        # Lakonishok 1996; Brandt et al. 2008) — the stock whose latest report day (proxied by its biggest volume spike
        # of the last ~quarter) got the best 3-day reaction vs SPY for a long (the worst, for a short)
        "earnings announcement drift (z_ear)": lambda f: f["z_ear"],
        # idea log, added 2026-12-05: return acceleration (Ardila-Alvarez, Forro & Sornette 2021) — the stock whose
        # last ~6 months' return most exceeds the ~6 months before (trend speeding up) for a long (the most slowing, for a short)
        "return acceleration (z_acc)": lambda f: f["z_acc"],
        # idea log, added 2026-12-06: betting against correlation (Asness, Frazzini, Gormsen & Pedersen 2020) — the
        # stock least correlated with the S&P 500 (3-day returns, ~5 years) for a long (the most correlated, for a short)
        "betting against correlation (-z_corr)": lambda f: -f["z_corr"],
        # idea log, added 2026-12-07: salience theory (Cosemans & Frehen 2021) — avoid the stock whose standout days of
        # the last month (returns furthest from the S&P's) were up days, for a long (short it, for a bearish call)
        "avoid salient upside (-z_st)": lambda f: -f["z_st"],
        # idea log, added 2026-12-10: short-term momentum (Medhat & Schmeling 2022) — last month's winner if it traded
        # unusually heavily, last month's loser if it traded unusually lightly, for a long (mirror image, for a short):
        # z_mom20 is directional, z_atv (abnormal turnover) is not, so the product flips with the call
        "short-term momentum (z_mom20 x z_atv)": lambda f: f["z_mom20"] * f["z_atv"],
        # idea log, added 2026-12-11: left-tail momentum (Atilgan, Bali, Demirtas & Gunaydin 2020) — avoid the stock with the
        # biggest left-tail losses over the past year (5% expected shortfall of daily returns), for a long (short it, for a short)
        "avoid left-tail risk (-z_ltail)": lambda f: -f["z_ltail"],
        # idea log, added 2026-12-12: capital gains overhang (Grinblatt & Han 2005) — the stock whose holders sit on the
        # biggest unrealised gain (price far above the turnover-weighted price they paid), for a long (the biggest
        # unrealised loss, for a short): the disposition effect holds such stocks back, and they drift as it unwinds
        "capital gains overhang (z_cgo)": lambda f: f["z_cgo"],
        # idea log, added 2026-12-13: new issues puzzle (Ritter 1991; Loughran & Ritter 1995) — avoid the stock listed
        # most recently (under 2.5 years of trading) for a long (short it, for a short). Most beliefs hold no recent
        # listing, so every idea ties at z = 0; ties go to a pseudo-random draw (digits of the log price, ~1e-6 weight)
        # rather than to the first row, which could be the stored #1 and its look-ahead
        "avoid recent listings (z_list_age)": lambda f: f["z_list_age"] + 1e-6 * ((f["log_price"] * 1e4) % 1.0),
        # idea log, added 2026-12-14: information uncertainty (Zhang 2006) — 12-1 momentum counted for more in the
        # belief's more volatile stocks (where news sinks in slowest) and for less in its calmer ones: weight 1 + tanh(z_vol60),
        # between 0 and 2, so it never flips the momentum sign. z_mom_12_1 is directional and z_vol60 is not, so for a
        # bearish call it shorts the volatile losers (the paper's effect is mostly there)
        "uncertainty-weighted momentum (z_mom_12_1 x z_vol60)": lambda f: f["z_mom_12_1"] * (1.0 + math.tanh(f["z_vol60"])),
        # idea log, added 2026-12-18: early-stage momentum (Lee & Swaminathan 2000, the "momentum life cycle") — the past-year
        # winner whose trading has NOT picked up, for a long (the past-year loser whose trading has picked up most, for a
        # short). Both inputs are directional, so a bearish call flips both: exactly the paper's early-stage trade
        "early-stage momentum (z_mom_12_1 - z_dvol)": lambda f: f["z_mom_12_1"] - f["z_dvol"],
        # idea log, added 2026-12-22: nominal price illusion (Birru & Wang 2016) — investors overrate the upside of
        # low-priced shares, so the cheapest ones are overpriced and lag. The higher-priced stock for a long, the
        # cheapest one for a short (most of the paper's premium is the cheap stocks' underperformance). log_price is
        # not directional, so the sign flips on the call's direction here; that makes the rule non-linear
        # (rule_weights None): it can be studied but not compete to order the live #1 as written
        "avoid low-priced stocks (z_log_price)": lambda f: (1.0 - 2.0 * f["bearish"]) * f["z_log_price"],
        # idea log, added 2026-12-25: aggregate volatility risk (Ang, Hodrick, Xing & Zhang 2006) — stocks that rise when
        # market volatility jumps are a hedge investors overpay for, so they earn less. The stock with the lowest 1-month
        # beta to VIXY (beside SPY) for a long; vxb is directional, so a bearish call shorts the highest one
        "aggregate volatility risk (-z_vxb)": lambda f: -f["z_vxb"],
        # idea log, added 2026-12-29: short-term residual reversal (Blitz, Huij, Lansdorp & Verbeek 2013) — last month's
        # return shock beyond what the market explains tends to reverse. The stock whose residual month was weakest for a
        # long; srev is directional, so a bearish call shorts the residual winner
        "short-term residual reversal (-z_srev)": lambda f: -f["z_srev"],
        # idea log, added 2027-01-01: dividend yield (Litzenberger & Ramaswamy 1979; Conover, Jensen & Simpson 2016) —
        # dividend payers, and higher yielders among them, have tended to earn more. The highest trailing yield for a
        # long; dyld is directional, so a bearish call shorts the stock that pays the least
        "dividend yield (z_dyld)": lambda f: f["z_dyld"],
        "near highs (z_dist_high)": lambda f: f["z_dist_high"],
        "high vol (z_vol60)": lambda f: f["z_vol60"],
        "low vol (-z_vol60)": lambda f: -f["z_vol60"],
        "mom+rs blend": lambda f: f["z_mom60"] + f["z_rs60"] + 0.5 * f["z_mom20"],
        "accepted above value (vp)": lambda f: f["z_vp_above_value"] + 0.5 * f["z_vp_vah_dist"],
        "near most-traded price (vp)": lambda f: -abs(f["z_vp_poc_dist"]),
        "heavy recent volume (rvol)": lambda f: f["z_rvol"],
        "MuLine agrees with the call": lambda f: f["z_mu_up"] + 0.5 * f["z_mu_slope"],
        "fresh MuLine trend, not choppy": lambda f: f["z_mu_up"] * (1 - f["mu_age"]) - 0.5 * f["z_mu_flips"],
        "regime-aware styles": lambda f: f["z_mom60"] * (f["reg_trend"] + 0.5 * f["reg_calm"]) - f["z_vol60"] * f["reg_crisis"]
                                         + 0.5 * f["z_mom250"] * f["reg_trend"],
    }


def run(folds: int = 5, data: list[dict] | None = None, live_rule: str | None = None) -> dict:
    """live_rule: the fixed rule the other rules are also set against ("does it add to the live rule?"); None reads
    ranker v2's stored pick (live_rule_name), "" skips it."""
    data = load(include_aug=True) if data is None else data
    aug = [b for b in data if b.get("aug")]
    data = [b for b in data if not b.get("aug")]  # every test, rule and baseline is on real calls only
    dates = sorted({b["date"] for b in data})
    if len(data) < 150:
        return {"error": f"only {len(data)} graded beliefs"}
    fixed = fixed_rules()
    # only features filled in on (nearly) every test-period idea, the same coverage run() reports; see learn_keys
    zkeys = learn_keys(coverage([b for b in data if b["date"] >= dates[int(len(dates) * 0.4)]]))
    res = {k: [] for k in list(fixed) + ["ridge (learned)", "gbm (learned)", "gbm (risk-adjusted)",
                                          "neural net (learned)", "neural net (risk-adjusted)"]
               + (["gbm (+ shifted)", "gbm (risk-adjusted, + shifted)"] if aug else [])}
    # "many weak signals, one vote" (reporting only): the fixed rules a fold's composite may choose from. Not the app's
    # rows (the stored one has look-ahead), not the learned models, not a rule whose input is still filling in.
    _prov = provisional(fixed, coverage([b for b in data if b["date"] >= dates[int(len(dates) * 0.4)]]))
    comp_rules = {k: fn for k, fn in fixed.items() if fn is not None and k not in _prov}
    res[COMPOSITE] = []
    comp_kept: dict[str, int] = {}
    comp_folds = comp_fallback = 0
    # test blocks: the last 60% of dates split into `folds`; train on everything 90+ days before each block
    start = int(len(dates) * 0.4)
    blocks = np.array_split(np.array(dates[start:]), folds)
    weights = None
    # outlier check: clip at the pooled test-period ideas' 1st / 99th percentile; each test belief's clipped mean
    # rides along in _pick. Reporting only (the gate reads the plain lift and t).
    cuts = winsor_cuts([b for b in data if b["date"] >= dates[start]])
    for b in data:
        b.pop("wmean", None)
        if cuts and b["date"] >= dates[start]:
            b["wmean"] = float(np.mean(np.clip([c["ex"] for c in b["cands"]], cuts[0], cuts[1])))
    spreads: dict[str, list[float]] = {}
    off: dict[str, list[bool]] = {}  # test beliefs where the model's favourite idea was in the other direction
    # "is it new?" (reporting only): each method's #1 per test belief, and the app's no-look-ahead #1 to compare with
    chose: dict[str, list[tuple]] = {}
    base: dict[int, int] = {}
    dirs: dict[str, list[bool]] = {}  # "longs and shorts separately": was each #1 a bearish idea? (reporting only)

    def put(name: str, b: dict, c: dict) -> None:
        res.setdefault(name, []).append(_pick(b, c))
        dirs.setdefault(name, []).append(bool(c["f"].get("bearish", 0.0) > 0.5))

    def learned(name: str, fn, test: list[dict]) -> None:
        """Pick each test belief's top idea and remember how far it stood out (top score minus the belief's mean):
        the model's confidence, used to show how the most confident calls did."""
        for b in test:
            sc = [fn(c["f"]) for c in b["cands"]]
            i = _top(b, sc)  # within the belief's own direction, as the engine shows it
            off.setdefault(name, []).append(int(np.argmax(sc)) != i)
            put(name, b, b["cands"][i])
            chose.setdefault(name, []).append((id(b), i, b))
            spreads.setdefault(name, []).append(float(sc[i] - np.mean(sc)))
            # what would go live: the model mixed into the app's score as it stood on the call's date. The stored score
            # of practice calls carries look-ahead (2026-11-09: ~2/3 of the app's lift); mixing into it let a mix
            # inherit that edge and clear the gate offline (2026-11-14 brain upgrade).
            mx = mix_scores([c.get("pit_app", c.get("app", 0.0)) for c in b["cands"]], sc, MIX_WEIGHT)
            j = _top(b, mx)
            put(name + MIX, b, b["cands"][j])
            chose.setdefault(name + MIX, []).append((id(b), j, b))
            spreads.setdefault(name + MIX, []).append(float(mx[j] - mx.mean()))

    for blk in blocks:
        lo, hi = blk[0], blk[-1]
        cutoff = (date.fromisoformat(lo) - timedelta(days=DAYS)).isoformat()
        train = [b for b in data if b["date"] < cutoff]
        test = [b for b in data if lo <= b["date"] <= hi]
        if len(train) < 80 or not test:
            continue
        for name, fn in fixed.items():
            if fn is None and name == "app, no look-ahead":
                for b in test:
                    j = _top(b, [c.get("pit", 0.0) for c in b["cands"]])
                    put(name, b, b["cands"][j])
                    base[id(b)] = j
                    # confidence on the same point-in-time score the live engine computes (Claude + track record so
                    # far): how far the #1 stood out. The stored score's thirds carry look-ahead (2026-11-09).
                    pa = [c.get("pit_app", c.get("app", 0.0)) for c in b["cands"]]
                    spreads.setdefault(name, []).append(float(pa[j] - np.mean(pa)))
            elif fn is None:
                for b in test:
                    ti = next((q for q, c in enumerate(b["cands"]) if c["top"]), 0)
                    top = b["cands"][ti]
                    put(name, b, top)
                    chose.setdefault(name, []).append((id(b), ti, b))
                    spreads.setdefault(name, []).append(top.get("app", 0.0) - float(np.mean([c.get("app", 0.0) for c in b["cands"]])))
            else:
                for b in test:
                    i = _top(b, [fn(c["f"]) for c in b["cands"]])
                    put(name, b, b["cands"][i])
                    chose.setdefault(name, []).append((id(b), i, b))
        # the composite: rules chosen on this fold's training calls only, then an equal-weight vote on its test calls;
        # with nothing qualifying it falls back to the app's no-look-ahead #1
        mem = composite_members(train, comp_rules)
        comp_folds += 1
        comp_fallback += 0 if mem else 1
        for name, _ in mem:
            comp_kept[name] = comp_kept.get(name, 0) + 1
        fns = [comp_rules[name] for name, _ in mem]
        for b in test:
            sc = composite_scores(b, fns) if fns else [c.get("pit", 0.0) for c in b["cands"]]
            i = _top(b, sc)
            put(COMPOSITE, b, b["cands"][i])
            chose.setdefault(COMPOSITE, []).append((id(b), i, b))
        ridge, weights = _fit_ridge(train, zkeys)
        learned("ridge (learned)", ridge, test)
        try:
            gbm = _fit_gbm(train, zkeys)
            learned("gbm (learned)", gbm, test)
            gbma = _fit_gbm(train, zkeys, label="rela")  # learns from risk-matched outcomes, not raw ones
            learned("gbm (risk-adjusted)", gbma, test)
        except Exception:
            pass
        if aug:  # same trees, trained with time-shifted practice calls added (both dates before the cutoff)
            extra = [b for b in aug if b["date"] < cutoff and b["src_date"] < cutoff]
            try:
                g2 = _fit_gbm(train + extra, zkeys)
                learned("gbm (+ shifted)", g2, test)
                g2a = _fit_gbm(train + extra, zkeys, label="rela")
                learned("gbm (risk-adjusted, + shifted)", g2a, test)
            except Exception:
                pass
        try:  # the neural network competes on exactly the same inputs, labels and walk-forward test
            mlp = _fit_mlp(train, zkeys)
            learned("neural net (learned)", mlp, test)
            mlpa = _fit_mlp(train, zkeys, label="rela")
            learned("neural net (risk-adjusted)", mlpa, test)
        except Exception:
            pass
    out = {"at": datetime.now(timezone.utc).isoformat(), "code": code_sig(), "beliefs": len(data), "days": DAYS,
           "shifted_beliefs": len(aug), "confidence": {k: _by_confidence(res[k], v) for k, v in spreads.items() if len(v) == len(res[k]) >= 90},
           "test_from": dates[start], "results": {k: _metrics(v, cuts) for k, v in res.items()},
           "winsor": {"q": WINSOR_Q, "lo": round(cuts[0], 4), "hi": round(cuts[1], 4)} if cuts else None,
           "ridge_weights_last": weights, "lead_only": True, "learn_keys": zkeys,
           "learn_held_back": [k for k in ZKEYS if k not in zkeys],
           "mixed_direction": round(float(np.mean([len(_lead(b)) < len(b["cands"]) for b in data[start:]])), 4),
           "off_lead": {k: round(float(np.mean(v)), 4) for k, v in off.items() if v},
           "beta_coverage": round(float(np.mean([c["has_beta"] for b in data for c in b["cands"]])), 3),
           "random_beat": round(float(np.mean([np.mean([c["ex"] > 0 for c in b["cands"]]) for b in data[start:]])), 4)}
    for name, r in out["results"].items():  # longs and shorts separately (reporting only)
        if r.get("n") and len(dirs.get(name, [])) == len(res[name]):
            bd = by_direction(res[name], dirs[name])
            if bd:
                r["by_dir"] = bd
    del dirs
    for name, rows in chose.items():  # "is it new?": agreement with the app's #1 and the head-to-head where they differ
        if name != VS_APP_BASE and name in out["results"]:
            out["results"][name].update(_vs_app(rows, base))
    # "does it add to the live rule?" (reporting only): every other fixed rule against the rule ranker v2 uses now
    live_rule = live_rule_name() if live_rule is None else (live_rule or None)
    if live_rule and fixed.get(live_rule) is not None and chose.get(live_rule):
        lbase = {k: i for k, i, _ in chose[live_rule]}
        for name, fn in fixed.items():
            if fn is None or name == live_rule or name in _prov or not chose.get(name):
                continue
            if (out["results"].get(name) or {}).get("n"):
                out["results"][name].update(_vs_live(chose[name], lbase, fixed[live_rule], fn))
        out["live_rule"] = live_rule
    out["composite"] = {"members": dict(sorted(comp_kept.items(), key=lambda kv: (-kv[1], kv[0]))), "folds": comp_folds,
                        "fallback_folds": comp_fallback, "min_t": COMP_MIN_T, "max": COMP_MAX, "overlap": COMP_OVERLAP}
    if (out["results"].get(COMPOSITE) or {}).get("n"):
        out["results"][COMPOSITE]["composite_members"] = out["composite"]["members"]
    out["luck"] = luck(out["results"], _tries([k for k, v in out["results"].items() if v.get("n")]))
    out["luck"]["composite"] = composite_summary(out["results"], out["composite"],
                                                 [k for k in fixed if fixed[k] is not None])
    out["luck"]["is_new"] = is_new(out["results"])
    out["luck"]["by_dir"] = by_dir_summary(out["results"], out.get("live_rule"))
    try:  # "would we have picked the winner?" across every way tested, and among the ranker v2 candidates (reporting only)
        out["luck"]["pbo"] = pbo(res)
        out["luck"]["pbo_learned"] = pbo(res, only=[k for k in res if k in LEARNED or (k.endswith(MIX) and k[:-len(MIX)] in LEARNED)])
    except Exception as e:
        out["luck"]["pbo"] = {"error": str(e)[:200]}
    if out["winsor"]:
        out["luck"]["winsor"] = out["winsor"]
    # feature coverage on the test-period calls (the ones every result is scored on); reporting only
    cov = coverage([b for b in data if b["date"] >= dates[start]])
    out["coverage"] = cov
    out["provisional"] = provisional(fixed, cov)
    out["low_coverage"] = {k: v for k, v in (cov.get("share") or {}).items() if v < COVERAGE_OK}
    try:  # "how much of that lead is likely real?" (reporting only; see shrink_lifts)
        out["luck"]["shrink"] = shrink_lifts(out["results"], skip=out["provisional"])
    except Exception as e:
        out["luck"]["shrink"] = {"error": str(e)[:200]}
    # "does anything add to today's rule?": ranked by likely size, so it reads the shrink just above
    out["luck"]["vs_live"] = vs_live(out["results"], out.get("live_rule"), shrink=out["luck"].get("shrink"))
    db.execute("DELETE FROM kv_cache WHERE k = ?", (KEY,))
    db.execute("INSERT INTO kv_cache (k, v, created_at) VALUES (?,?,?)", (KEY, json.dumps(out), out["at"]))
    return out


# ---------------------------------------------------------------------------------------------------------------
# "How much of that lead is likely real?" (docs/feature_ideas.md, 2026-12-10). The best rows of the leaderboard are
# the ones luck helped most (the winner's curse). The luck bar says WHETHER a rule passes; this says how big its lead
# probably is: a normal-normal empirical Bayes estimate (Efron & Morris 1975; Chen & Zimmermann 2020 and Jensen, Kelly
# & Pedersen 2023 do the same across published factors) that pulls each fixed rule's lift toward the average rule by
# how noisy it is compared with how much rules truly differ. Strictly reporting only: _passes, fit_production, the luck
# bar and every gate keep reading the raw lift and t.

SHRINK_MIN_T = 0.05   # a rule with |t| below this has no usable standard error (lift / t blows up)
SHRINK_MIN_RULES = 8  # fewer rules than this: the spread across rules can't be estimated


def shrink_lifts(results: dict, skip: dict | list | None = None) -> dict:
    """Empirical Bayes shrinkage of each fixed rule's lift toward the mean rule. Uses the fixed rules plus "app, no
    look-ahead": not "app (current #1)" (its stored score carries look-ahead), not learned models, mixes or the
    composite (fitted on the same calls: they'd count the same luck twice), not rules in `skip` (inputs still filling).
    se_i = |lift_i / lift_t_nw_i| (overlap-honest; plain t when absent), mu = mean lift, tau^2 = max(0, var(lift) -
    mean(se^2)) (method of moments), keep_i = tau^2 / (tau^2 + se_i^2), lift_eb_i = mu + keep_i (lift_i - mu).
    Returns {mu, tau, n_rules, rules: {name: {lift, se, keep, lift_eb}}, left_out} or {n_rules, error, left_out} when
    too few rules. left_out counts the scored ways not shrunk: {stored, fitted, filling, no_se}.
    Caveat: rules are correlated (near-copies, mirror pairs like high vol / low vol), which this treats as independent."""
    skip = set(skip or ())
    fixed = {k for k, fn in fixed_rules().items() if fn is not None} | {VS_APP_BASE}
    rows = {}
    for name in sorted(fixed - skip):
        m = results.get(name) or {}
        lift = m.get("lift")
        t = m.get("lift_t_nw") if m.get("lift_t_nw") is not None else m.get("lift_t")
        if lift is None or t is None or not m.get("n") or abs(float(t)) < SHRINK_MIN_T:
            continue
        rows[name] = (float(lift), abs(float(lift) / float(t)))
    # what the luck bar counts but this leaves out, so the page can say why "43 fixed rules" isn't "the 62 ways we
    # tested" (tries_ever - tests = retired ways is added by the page): the stored #1 (look-ahead), anything fitted on
    # these calls (learned models, mixes, the composite), rules whose input is still filling in, rules with no usable se
    scored = {k for k, v in (results or {}).items() if (v or {}).get("n")}
    every = set(fixed_rules())
    left_out = {"stored": len(scored & (every - fixed)), "fitted": len(scored - every),
                "filling": len(scored & (fixed & skip)), "no_se": len(scored & (fixed - skip)) - len(rows)}
    if len(rows) < SHRINK_MIN_RULES:
        return {"n_rules": len(rows), "error": "too few rules", "left_out": left_out}
    lifts = np.array([v[0] for v in rows.values()])
    se2 = np.array([v[1] ** 2 for v in rows.values()])
    mu = float(lifts.mean())
    tau2 = max(0.0, float(lifts.var(ddof=1)) - float(se2.mean()))
    out = {}
    for name, (lift, se) in rows.items():
        keep = tau2 / (tau2 + se * se) if tau2 + se * se > 0 else 0.0
        out[name] = {"lift": round(lift, 4), "se": round(se, 4), "keep": round(keep, 3),
                     "lift_eb": round(mu + keep * (lift - mu), 4)}
    return {"mu": round(mu, 4), "tau": round(tau2 ** 0.5, 4), "n_rules": len(rows), "rules": out, "left_out": left_out}


# ---------------------------------------------------------------------------------------------------------------
# "Does it hold up in real time?" (docs/feature_ideas.md, 2026-12-03). Every number above comes from practice calls,
# written with hindsight on companies that still trade today. Calls made in real time have neither bias, so each
# fixed rule is also scored on them, at every checkpoint they have been graded at. Fixed formulas only: nothing is
# fitted on these calls (learned models stay with live_check). Reporting only: _passes, fit_production, the luck bar
# and live_check never read it.

REALTIME_KEY = "research:realtime"
REALTIME_DAYS = (7, 30, 90)
REALTIME_MIN_N = 200        # beliefs graded at a checkpoint before any rule is scored there
REALTIME_MIN_DATES = 5      # ... made on at least this many call dates
REALTIME_VERDICT_DATES = 20  # call dates before a rule gets a verdict; below it every rule reads "too early"
REALTIME_VERDICT_T = 2.0
REALTIME_VERDICT_MIN_DAYS = 30  # a 7-day result is a preview only: the rules were built for months, not a week
GRADE_SLACK = 5             # days past a checkpoint before an ungraded pick counts as missing (the grader runs daily)


def _rt_row(m: dict) -> dict:
    r = {k: m.get(k) for k in ("n", "dates", "lift", "lift_t", "lift_t_nw", "beat", "lift_adj", "overlap_floor",
                               "im_q", "lift_t_im", "im_p", "im_need")}
    r = {k: v for k, v in r.items() if v is not None or k in ("n", "dates", "lift", "lift_t", "lift_t_nw", "beat", "lift_adj")}
    # the more cautious of the plain and the overlap-honest t: with few call dates the clustered error is itself
    # unreliable (and can come out smaller than the plain one), so neither alone is the one to read
    ts = [float(v) for v in (r.get("lift_t"), r.get("lift_t_nw")) if v is not None]
    r["t"] = min(ts, key=abs) if ts else 0.0
    return r


TR_MIN_N = 30  # calls with every idea's total-return grade before a rule's "same yardstick" line is shown


def _tr_lift(chosen: list[tuple], window: int) -> dict:
    """"Same yardstick" (docs/feature_ideas.md 2026-12-06): one rule's real-time #1s graded both ways on the SAME calls
    (those where every idea has its total-return grade): price change only (the official real-time grade) and with
    dividends counted for the stock and the S&P, as practice calls are graded. chosen: [(belief, chosen cand)].
    Reporting only."""
    tr, px, dts = [], [], []
    for b, c in chosen:
        cs = b["cands"]
        if c.get("ex_tr") is None or any(x.get("ex_tr") is None for x in cs):
            continue
        tr.append((c["ex_tr"], float(np.mean([x["ex_tr"] for x in cs]))))
        px.append((c["ex"], float(np.mean([x["ex"] for x in cs]))))
        dts.append(b["date"])
    out: dict = {"n": len(tr)}
    if len(tr) < TR_MIN_N:
        return out
    lt = np.array([a - m for a, m in tr])
    lp = np.array([a - m for a, m in px])
    se = lt.std(ddof=1) / math.sqrt(len(lt)) if len(lt) > 1 else 0.0
    se_nw = _se_overlap(lt, dts, window)
    ts = [float(lt.mean() / x) for x in (se, se_nw) if x and x > 0]
    out.update({"lift_tr": round(float(lt.mean()), 4), "lift_px": round(float(lp.mean()), 4),
                "beat_tr": round(float(np.mean([a > 0 for a, _ in tr])), 4),
                "beat_px": round(float(np.mean([a > 0 for a, _ in px])), 4),
                "t_tr": round(min(ts, key=abs), 2) if ts else 0.0,
                # the gap per call: stock's dividend yield minus SPY's over the hold (for the #1 itself)
                "gap": round(float(np.mean([a for a, _ in tr]) - np.mean([a for a, _ in px])), 4)})
    return out


def realtime_scores(practice: dict | None = None, days_list=REALTIME_DAYS, data: dict | None = None,
                    min_n: int = REALTIME_MIN_N, min_dates: int = REALTIME_MIN_DATES,
                    verdict_dates: int = REALTIME_VERDICT_DATES) -> dict:
    """Score every fixed rule on real-time calls (source <> 'seed_backfill') graded at each checkpoint in days_list.
    practice: research run()'s results (scored at DAYS on practice calls), to say whether each rule's sign held and, at
    DAYS, how much of its practice lift is left (shrink). data: {days: beliefs} instead of loading (tests).
    Each rule is scored only on calls where every idea stored its inputs (else verdict 'inputs_missing'); t is the
    more cautious of the plain and overlap-honest t (window = the checkpoint's days).
    Per checkpoint: n beliefs, call dates, status 'too_few' (under min_n / min_dates: nothing scored) | 'too_early'
    (scored, under verdict_dates call dates or a checkpoint under REALTIME_VERDICT_MIN_DAYS: preview only) | 'ok'; rules {name: n, dates, lift, lift_t, lift_t_nw, beat,
    sign_holds, shrink, t, filled, verdict holds | reversed | unclear | too_early | inputs_missing}."""
    practice = practice or {}
    fixed = {k: fn for k, fn in fixed_rules().items() if k != "app, no look-ahead"}  # live #1s carry no peek
    out: dict = {"by_days": {}, "min_n": min_n, "min_dates": min_dates, "verdict_dates": verdict_dates,
                 "verdict_t": REALTIME_VERDICT_T, "practice_days": DAYS}
    for d in days_list:
        live = (data or {}).get(d) if data is not None else load(days=d, live_only=True)
        live = [b for b in (live or []) if not b.get("aug")]
        nd = len({b["date"] for b in live})
        row: dict = {"n": len(live), "dates": nd, "from": live[0]["date"] if live else None,
                     "to": live[-1]["date"] if live else None}
        if len(live) < min_n or nd < min_dates:
            row["status"] = "too_few"
            out["by_days"][str(d)] = row
            del live
            continue
        early = nd < verdict_dates or d < REALTIME_VERDICT_MIN_DAYS
        row["status"] = "too_early" if early else "ok"
        # calls whose every idea already has its total-return grade (older ones fill in via grader.backfill_tr)
        row["tr_calls"] = sum(1 for b in live if all(c.get("ex_tr") is not None for c in b["cands"]))
        rules = {}
        for name, fn in fixed.items():
            if fn is None:  # the #1 the app actually showed (point-in-time when it was made)
                # Only calls whose shown #1 is among the graded up/down ideas. When the #1 was a ↕ (big move either
                # way) idea, graded on size of move, load() drops it, and taking cands[0] instead scored an idea that
                # wasn't the #1 shown (prod 2026-12-03: 4 of 499 calls at 30 days, 25 of 3,553 at 7). This is the same
                # set the Brain page's live forward test (brain._forward) uses, so the two numbers agree.
                chosen = [(b, c) for b in live for c in b["cands"] if c["top"]]  # one #1 per call
                picks = [_pick(b, c) for b, c in chosen]
                use = len(picks)
                if not picks:
                    rules[name] = {"n": 0, "verdict": "inputs_missing"}
                    continue
            else:
                # only calls where every idea stored the rule's inputs: with an input missing all ideas tie on a
                # placeholder and the "rule's #1" is just whichever idea comes first (usually the app's own #1)
                mask = sum(COV_BIT[k] for k in rule_inputs(fn))
                ok = [b for b in live if not any(int(c.get("miss", 0)) & mask for c in b["cands"])]
                use = len(ok)
                if use < min_n or len({b["date"] for b in ok}) < min_dates:
                    p = practice.get(name) or {}
                    rules[name] = {"n": use, "verdict": "inputs_missing", "filled": round(use / len(live), 3),
                                   **({"practice_lift": p["lift"], "practice_t": p.get("lift_t")}
                                      if p.get("lift") is not None else {})}
                    continue
                chosen = [(b, b["cands"][_top(b, [fn(c["f"]) for c in b["cands"]])]) for b in ok]
                picks = [_pick(b, c) for b, c in chosen]
                del ok
            r = _rt_row(_metrics(picks, window=d))
            r["tr"] = _tr_lift(chosen, d)
            del chosen
            p = practice.get(name) or {}
            if fn is None and (practice.get("app, no look-ahead") or {}).get("lift") is not None:
                # A live #1 never peeks, so its practice yardstick is the #1 rebuilt without the peek (the stored one
                # read +1.5 pts t 4.5 beside the scorecard's honest +0.5 t 1.7, prod 2026-12-03)
                p, r["practice_basis"] = practice["app, no look-ahead"], "no look-ahead"
            pl, rl = p.get("lift"), r.get("lift")
            if pl is not None and rl is not None and abs(pl) > 0.002:
                r["practice_lift"], r["practice_t"] = pl, p.get("lift_t")
                r["sign_holds"] = (rl > 0) == (pl > 0)
                if d == DAYS and pl > 0:
                    r["shrink"] = round(rl / pl, 2)
            t = r["t"]
            r["verdict"] = ("too_early" if early else "holds" if t >= REALTIME_VERDICT_T and (rl or 0) > 0
                            else "reversed" if t <= -REALTIME_VERDICT_T else "unclear")
            if fn is None:
                r["not_dir"] = len(live) - use  # calls whose #1 shown was a ↕ idea (or wasn't graded): left out
            elif use < len(live):
                r["filled"] = round(use / len(live), 3)  # share of the calls that stored this rule's inputs
            rules[name] = r
        row["rules"] = rules
        try:  # reporting only: what the live ranker changed for users, on the calls it ordered
            row["ranker_vs_app"] = ranker_vs_app(live, d)
        except Exception as e:
            row["ranker_vs_app"] = {"error": f"{type(e).__name__}"}
        out["by_days"][str(d)] = row
        del live
    return out


# 2026-12-17 brain upgrade: "app (current #1)" on real-time calls is the #1 users were shown. Since the rule went
# live (Dec 7) that #1 is the ranker's own pick on every new call, so that row slowly turns into the live rule scored
# against itself, and nothing on real-time calls said whether the ranker beat the #1 the app would have shown without
# it. live_check answers that only at 30 days and only from ~Jan 14. The engine stores the app's own score ("app0") on
# ranker-ordered calls since Dec 15, so the #1 the app would have shown can be rebuilt exactly (its score, inside the
# lead group, as live_check does) and compared with the #1 shown on the SAME call, at every checkpoint. Reporting
# only: no gate, pick or grade reads it.
RVA_MIN_N = 30  # ranker-ordered calls with app0 before a gap is reported


def ranker_vs_app(live: list[dict], window: int) -> dict:
    """On real-time calls ranker v2 ordered that stored app0: the #1 shown minus the #1 the app's own score would have
    shown (same call, same checkpoint). n calls, same (share where both picked the same idea), dates, gap (mean, in
    directional excess), t (the more cautious of plain and overlap-honest), and on the calls where they differ: n_diff,
    gap_diff, ahead (share where the shown #1 did better). Calls the ranker ordered before app0 existed are counted in
    no_app0 and left out; calls whose shown #1 isn't an up/down idea (load() drops ↕ ideas) are left out too."""
    ranked = [b for b in live if b.get("rv2")]
    out: dict = {"ranker_ordered": len(ranked), "no_app0": sum(1 for b in ranked if not b.get("app0"))}
    gaps, dts, same = [], [], 0
    for b in ranked:
        if not b.get("app0"):
            continue
        shown = next((c for c in b["cands"] if c["top"]), None)
        if shown is None:
            continue
        own = b["cands"][_top(b, [c.get("app", 0.0) for c in b["cands"]])]
        same += own is shown
        gaps.append(float(shown["ex"]) - float(own["ex"]))
        dts.append(b["date"])
    n = len(gaps)
    out.update({"n": n, "dates": len(set(dts)), "same": round(same / n, 3) if n else None})
    if n < RVA_MIN_N:
        return out
    g = np.array(gaps)
    se = float(g.std(ddof=1)) / math.sqrt(n)
    se_nw = _se_overlap(g, dts, window)
    ts = [float(g.mean()) / x for x in (se, se_nw) if x and x > 0]
    diff = g[np.abs(g) > 0]
    out.update({"gap": round(float(g.mean()), 4), "t": round(min(ts, key=abs), 2) if ts else 0.0,
                "first": min(dts), "last": max(dts), "n_diff": int(len(diff)),
                "gap_diff": round(float(diff.mean()), 4) if len(diff) else None,
                "ahead": round(float(np.mean(diff > 0)), 3) if len(diff) else None})
    return out


def survivorship(today: date | None = None) -> dict:
    """Practice picks due a DAYS grade vs graded ones, and real-time picks due a grade at each checkpoint that never
    got one (a ticker that stopped trading leaves no price to grade). Practice candidates were chosen from companies
    still trading in 2026, so none of them can vanish: a zero there is the survivorship bias, not good luck."""
    today = today or datetime.now(timezone.utc).date()
    out: dict = {"days": DAYS, "slack": GRADE_SLACK}

    def due_vs_graded(src_sql: str, d: int) -> tuple[int, int, int]:
        rows = db.query(
            """SELECT b.as_of_date AS dt, COUNT(*) AS n, COUNT(o.pick_id) AS g, COUNT(o.stopped_on) AS s
               FROM picks p JOIN beliefs b ON b.id = p.belief_id
               LEFT JOIN outcomes o ON o.pick_id = p.id AND o.checkpoint_days = ?
               WHERE """ + src_sql + " GROUP BY b.as_of_date", (d,))
        cut = today - timedelta(days=d + GRADE_SLACK)
        due = graded = stopped = 0
        for r in rows:
            try:
                dt = date.fromisoformat(str(r["dt"])[:10])
            except ValueError:
                continue
            if dt <= cut:
                due += int(r["n"] or 0)
                graded += int(r["g"] or 0)
                stopped += int(r["s"] or 0)
        return due, graded, stopped

    due, graded, stopped = due_vs_graded("b.source = 'seed_backfill'", DAYS)
    out["practice"] = {"due": due, "graded": graded, "missing": due - graded, "stopped": stopped}
    out["realtime"] = {}
    for d in REALTIME_DAYS:
        due, graded, stopped = due_vs_graded("b.source <> 'seed_backfill'", d)
        if due:  # stopped: graded at the last close of a company that stopped trading (grader, market.stopped_trading)
            out["realtime"][str(d)] = {"due": due, "graded": graded, "missing": due - graded, "stopped": stopped}
    return out


def realtime_store() -> dict:
    """Run realtime_scores against the latest research results and store it (with survivorship) under REALTIME_KEY.
    Kept apart from run() so the practice set is freed before the real-time sets load (memory)."""
    row = db.query_one("SELECT v FROM kv_cache WHERE k = ?", (KEY,))
    rr = json.loads(row["v"]) if row and row.get("v") else {}
    out = realtime_scores(rr.get("results") or {})
    out["at"] = datetime.now(timezone.utc).isoformat()
    out["practice_at"] = rr.get("at")
    out["practice_clear"] = (rr.get("luck") or {}).get("clear") or []
    out["practice_clear_nw"] = (rr.get("luck") or {}).get("clear_nw") or []
    try:
        out["survivorship"] = survivorship()
    except Exception as e:
        out["survivorship"] = {"error": f"{type(e).__name__}"}
    db.execute("DELETE FROM kv_cache WHERE k = ?", (REALTIME_KEY,))
    db.execute("INSERT INTO kv_cache (k, v, created_at) VALUES (?,?,?)", (REALTIME_KEY, json.dumps(out), out["at"]))
    return out


def realtime_latest() -> dict | None:
    row = db.query_one("SELECT v FROM kv_cache WHERE k = ?", (REALTIME_KEY,))
    return json.loads(row["v"]) if row and row.get("v") else None


# ---------------------------------------------------------------------------------------------------------------
# "Same inputs live as in testing" (docs/feature_ideas.md 2026-12-07; training/serving skew, Breck et al. 2017).
# Practice calls get their inputs from market.features(ticker, as_of) with as_of = a finished day's close. A real-time
# call gets them at the moment it is made (engine: as_of = market.today()), and while the market is open Alpaca's daily
# bars include the unfinished day, so mom20, max5, rskew, rvol, ... read a part-day bar as if it were a close (prod,
# Dec 1-7: the same ticker on the same entry date stored different mom20 on 310 of 902 ticker-days with 2+ calls).
# Once a day this re-computes the inputs of a sample of recent real-time calls the way a practice call gets them, from
# the last close that was final when the call was made, and stores how often and how far they differ, and whether the
# live ranker's #1 would change. Reporting only: no pick, gate, grade or live input is changed.
SKEW_KEY = "research:skew"
SKEW_DAYS = 14        # real-time calls made in the last this many days
SKEW_CALLS = 60       # calls sampled per run (all their ideas: a few hundred picks, one bar history per ticker)
SKEW_MAX_PICKS = 400
SKEW_SD = 0.01        # an input "differs" when it is off by more than 1% of its spread across the sampled ideas
_NOT_MARKET = ("is_etf", "same_dir", "claude_rank_frac", "log_horizon", "conviction")  # from the call, not prices
MARKET_KEYS = tuple(k for k in FEATS if k not in _NOT_MARKET) + REG_KEYS


def _ny(created_at: str) -> datetime:
    from . import market
    t = datetime.fromisoformat(str(created_at).replace("Z", "+00:00"))
    if t.tzinfo is None:
        t = t.replace(tzinfo=timezone.utc)
    return t.astimezone(market.NY) if market.NY else t - timedelta(hours=5)


def last_final_close(created_at: str) -> date:
    """The date whose close was final when a real-time call was made: that day from 4pm New York on, else the day
    before (market.features then reads the last session on or before it, so weekends and holidays fall back on their
    own). Early-close days (1pm) count from 4pm too, which can only overstate the gap for calls made 1-4pm on them."""
    t = _ny(created_at)
    return t.date() if (t.hour, t.minute) >= (16, 0) else t.date() - timedelta(days=1)


def in_session(created_at: str) -> bool:
    """Made on a weekday between 9:30am and 4pm New York (holidays aren't known here; on them nothing differs)."""
    t = _ny(created_at)
    return t.weekday() < 5 and (9, 30) <= (t.hour, t.minute) < (16, 0)


def _market_num(ticker: str, direction: str, as_of: date) -> dict:
    """A pick's price-based inputs exactly as engine stores them (via nn.make_features), from closes up to as_of."""
    from . import market, nn
    m = market.features(ticker, as_of)
    rec = nn.make_features(belief_text="", themes=[], core_direction="bullish", horizon_days=90, conviction="medium",
                           cand={"ticker": ticker, "direction": direction or "bullish"}, market=m, rank=0, n_cands=1,
                           is_etf=False, backfill=False)["num"]
    return {k: float(rec[k]) for k in MARKET_KEYS if k in rec}


def serving_skew(calls: int = SKEW_CALLS, days: int = SKEW_DAYS, today: date | None = None,
                 max_picks: int = SKEW_MAX_PICKS) -> dict:
    """Compare the inputs real-time calls stored with the same inputs re-computed the way practice calls get them
    (closes up to last_final_close: never anything after the call was made). Returns the report (see SKEW_KEY)."""
    from . import market
    today = today or market.today()
    since = (today - timedelta(days=days)).isoformat()
    bs = db.query("SELECT id, created_at, direction FROM beliefs WHERE as_of_date >= ? AND source <> 'seed_backfill' "
                  "ORDER BY random() LIMIT ?", (since, int(calls)))
    out = {"at": datetime.now(timezone.utc).isoformat(), "days": days, "calls": 0, "picks": 0}
    if not bs:
        return out
    meta = {b["id"]: b for b in bs}
    ph = ",".join("?" * len(meta))
    rows = db.query(f"SELECT id, belief_id, ticker, direction, entry_date, features FROM picks WHERE belief_id IN ({ph}) "
                    "ORDER BY belief_id, id", tuple(meta))[:max_picks]
    per_call: dict[str, list] = {}
    for r in rows:
        b = meta[r["belief_id"]]
        num = _with_derived((db.loads(r["features"], {}) or {}).get("num") or {})
        if not num:
            continue
        ref = last_final_close(b["created_at"])
        try:
            rec = _market_num(r["ticker"], r["direction"], ref)
        except Exception:  # no history / data outage: leave the pick out rather than guess
            continue
        per_call.setdefault(r["belief_id"], []).append(
            {"id": r["id"], "dir": r["direction"], "num": num, "rec": rec, "ref": ref, "ticker": r["ticker"],
             "entry": str(r["entry_date"])[:10], "session": in_session(b["created_at"])})
    picks = [p for ps in per_call.values() for p in ps]
    if not picks:
        return out
    sd = {}
    for k in MARKET_KEYS:
        v = np.array([p["rec"][k] for p in picks if k in p["rec"]])
        sd[k] = float(v.std()) if len(v) > 1 and v.std() > 1e-9 else 1.0
    feats: dict[str, dict] = {}
    later = 0
    for p in picks:
        p["diff"] = []
        alt = None  # inputs filled in later (research.enrich) use the day before entry; only checked when one differs
        for k in MARKET_KEYS:
            if k not in p["num"] or k not in p["rec"]:
                continue
            gap = abs(float(p["num"][k] or 0.0) - p["rec"][k]) / sd[k]
            f = feats.setdefault(k, {"n": 0, "gaps": [], "differ": 0, "differ_session": 0, "n_session": 0})
            if gap > SKEW_SD:
                d_enrich = _enrich_as_of({"entry_date": p["entry"], "source": "live", "as_of_date": p["entry"]})
                if d_enrich != p["ref"]:
                    if alt is None:
                        try:
                            alt = _market_num(p["ticker"], p["dir"], d_enrich)
                        except Exception:
                            alt = {}
                    if k in alt and abs(float(p["num"][k] or 0.0) - alt[k]) / sd[k] <= SKEW_SD:
                        later += 1  # stored by the later fill, as of the day before entry: a date mix, not a bad value
                        continue
            f["n"] += 1
            f["gaps"].append(gap)
            f["n_session"] += int(p["session"])
            if gap > SKEW_SD:
                f["differ"] += 1
                f["differ_session"] += int(p["session"])
                p["diff"].append(k)
    for k, f in feats.items():
        g = np.array(f.pop("gaps")) if f["gaps"] else np.zeros(1)
        f.update(share=round(f["differ"] / f["n"], 4) if f["n"] else 0.0,
                 med_sd=round(float(np.median(g)), 4), p90_sd=round(float(np.percentile(g, 90)), 4))

    def part(ps):
        return {"picks": len(ps), "differ": sum(1 for p in ps if p["diff"]),
                "share": round(sum(1 for p in ps if p["diff"]) / len(ps), 4) if ps else None}

    worst = sorted((k for k in feats if feats[k]["differ"]), key=lambda k: (-feats[k]["share"], -feats[k]["p90_sd"]))
    out.update(calls=len(per_call), picks=len(picks), all=part(picks),
               session=part([p for p in picks if p["session"]]), outside=part([p for p in picks if not p["session"]]),
               session_calls=sum(1 for ps in per_call.values() if ps[0]["session"]),
               features=feats, worst=worst[:3], filled_later=later,
               examples=[p["id"] for p in picks if p["diff"]][:5])
    # Would the live ranker's #1 change? Only when it orders the #1 on its own (as engine does: WEIGHT 1, not a mix).
    try:
        rk = ranker() or {}
    except Exception:
        rk = {}
    if rk.get("active") and not rk.get("mix"):
        same = n = same_s = n_s = 0
        for bid, ps in per_call.items():
            if len(ps) < 2:
                continue
            core = meta[bid].get("direction")
            lead = [i for i, p in enumerate(ps) if core not in ("bullish", "bearish") or p["dir"] == core] or list(range(len(ps)))
            dirs = [p["dir"] for p in ps]
            a = score_candidates([p["num"] for p in ps], dirs)
            b = score_candidates([{**p["num"], **p["rec"]} for p in ps], dirs)
            if not a or not b:
                continue
            hit = max(lead, key=lambda i: a[i]) == max(lead, key=lambda i: b[i])
            n += 1
            same += int(hit)
            if ps[0]["session"]:
                n_s += 1
                same_s += int(hit)
        out["top1"] = {"model": str(rk.get("model") or ""), "n": n, "same": same,
                       "share": round(same / n, 4) if n else None, "session_n": n_s, "session_same": same_s}
    return out


def skew_store() -> dict:
    out = serving_skew()
    db.execute("DELETE FROM kv_cache WHERE k = ?", (SKEW_KEY,))
    db.execute("INSERT INTO kv_cache (k, v, created_at) VALUES (?,?,?)", (SKEW_KEY, json.dumps(out), out["at"]))
    return out


def skew_latest() -> dict | None:
    row = db.query_one("SELECT v FROM kv_cache WHERE k = ?", (SKEW_KEY,))
    return json.loads(row["v"]) if row and row.get("v") else None


# The source files whose code decides what run() reports. A stored run made by the same code is still current until
# the nightly grading job's "ranker" phase replaces it, so a web restart doesn't need to redo it.
_CODE_FILES = ("research.py", "nn.py", "augment.py", "learning.py")
STARTUP_FRESH_S = 20 * 3600
# The web service redoes the full research run only when the stored one is missing, failed or older than this (a safety
# net for a nightly job that stopped running; a 3-day weekend is ~72 h). Dec 14 02:19 UTC a re-run after a research.py
# change was killed at the 512Mi limit, so changed research code now waits for the nightly grading job (own 512Mi).
STARTUP_STALE_S = 96 * 3600


def code_sig() -> str:
    import hashlib
    h = hashlib.sha1()
    here = os.path.dirname(os.path.abspath(__file__))
    for f in _CODE_FILES:
        try:
            with open(os.path.join(here, f), "rb") as fh:
                h.update(fh.read())
        except OSError:
            h.update(f.encode())
    return h.hexdigest()[:12]


def _age_s(v: dict | None) -> float | None:
    try:
        return (datetime.now(timezone.utc) - datetime.fromisoformat(v["at"])).total_seconds()
    except (KeyError, TypeError, ValueError):
        return None


def startup_plan(stored: dict | None, rt: dict | None, sig: str | None = None) -> dict:
    """What the web service redoes after a (re)start. The full research run loads every graded call: on the 512Mi web
    service it took memory from ~265 MB to ~530 MB and the CPU to its limit for ~10 minutes (live Dec 13: an
    out-of-memory restart 8 minutes after a deploy), and Python keeps most of that memory afterwards. Most deploys
    don't touch research code, and the nightly grading job reruns research anyway, so a restart redoes it only when
    the stored run is missing, failed or older than STARTUP_STALE_S. Changed research code (stored `code` != sig) no
    longer triggers it: on Dec 14 that re-run was killed at the 512Mi limit (it grows with every graded call), so new
    research code shows after the next weekday-night grading job. `stale_code` says so in the start-up log.
    The real-time scores are redone when research is, or theirs are missing, older than STARTUP_FRESH_S or older
    than the research run."""
    sig = sig or code_sig()
    age = _age_s(stored)
    research = not (stored and not stored.get("error") and age is not None and age < STARTUP_STALE_S)
    rt_age = _age_s(rt)
    realtime = research or not (rt and rt_age is not None and rt_age < STARTUP_FRESH_S and age is not None
                                and rt_age <= age)
    stale_code = bool(stored) and not research and stored.get("code") != sig
    return {"research": research, "realtime": realtime, "stale_code": stale_code}


def _kv(key: str) -> dict | None:
    try:
        row = db.query_one("SELECT v FROM kv_cache WHERE k = ?", (key,))
        return json.loads(row["v"]) if row and row.get("v") else None
    except Exception:
        return None


def run_background() -> None:
    """Run a few minutes after the web service starts, only what is out of date (see startup_plan)."""
    import threading
    import time

    def go():
        time.sleep(150)
        plan = startup_plan(_kv(KEY), _kv(REALTIME_KEY))
        print(f"[research] web start: research run {'yes' if plan['research'] else 'skipped (stored run current)'}, "
              f"real-time scores {'yes' if plan['realtime'] else 'skipped'}"
              + ("; research code changed, the nightly grading job will re-run it" if plan.get("stale_code") else ""), flush=True)
        if plan["research"]:
            try:
                fit_production(run())
            except Exception as e:
                db.execute("DELETE FROM kv_cache WHERE k = ?", (KEY,))
                db.execute("INSERT INTO kv_cache (k, v, created_at) VALUES (?,?,?)",
                           (KEY, json.dumps({"error": f"{type(e).__name__}: {e}"}), datetime.now(timezone.utc).isoformat()))
        if plan["realtime"]:
            try:  # every fixed rule on real-time calls too (reporting only; after run() so its data is freed)
                realtime_store()
            except Exception:
                pass
        try:  # the MuLine vs ALMA vs 20-day average race on real histories, refreshed at most once a day
            from . import trendlab
            last = trendlab.latest()
            if not last or (datetime.now(timezone.utc) - datetime.fromisoformat(last["at"])).total_seconds() > 86400:
                trendlab.run_and_store()
        except Exception:
            pass
        try:  # base rates for "How sure" (at most once a day; the grading job refreshes it too)
            from . import baserate
            baserate.refresh_if_stale()
        except Exception:
            pass
        try:  # which prices are we grading on? (at most once a day; the grading job refreshes it too)
            from . import feedcheck
            fc = feedcheck.latest()
            if not fc or "grades_capped" not in fc or (
                    datetime.now(timezone.utc) - datetime.fromisoformat(fc["at"])).total_seconds() > 72000:
                feedcheck.store()
        except Exception:
            pass

    threading.Thread(target=go, name="research", daemon=True).start()


# ---------------------------------------------------------------------------------------------------------------
# Production ranker ("ranker v2"): the ridge model above, refit on every graded call, used to help choose the #1 pick
# ONLY while its walk-forward test (calls it never saw, 90-day embargo) shows a real edge over the app's old ranking.

RANKER_KEY = "ranker:v2"
ZKEYS = ["z_" + k for k in FEATS if k not in ("log_horizon", "conviction")] + ["bearish"] + list(XKEYS)
MIN_LIFT, MIN_T = 0.005, 1.5
# A model that passed the gate ALONE goes live alone: it orders the ideas inside the lead group exactly as in its
# walk-forward test. It used to go live at 0.5, a half-and-half blend with the app's score that no test ever measured
# (on 2026-11-16, the first day mlp_adj was active, the shown #1 was not the tested model's #1 in 17 of 62 real-time
# beliefs; the measured 25% blends kept under half the model's edge). A mix candidate runs at MIX_WEIGHT, as tested.
WEIGHT = 1.0
# Murad's decision (2026-11-09, option B): also test each model the way it would go live, mixed into the app's own
# score at MIX_WEIGHT, against the app alone; a mix must clear the same gate AND hold up on real-time calls.
MIX_WEIGHT = float(os.getenv("MP_RANKER_MIX_WEIGHT", "0.25"))
LIVE_DAYS = int(os.getenv("MP_RANKER_LIVE_DAYS", "30"))
LIVE_MIN_CALLS = int(os.getenv("MP_RANKER_LIVE_MIN", "300"))
MIX = " + app (25%)"


GBM_KEY = "ranker:v2:gbm"


MIN_T_ADJ = 1.0       # once betas are in: the edge must also survive scoring against a risk-matched S&P
RISK_COVERAGE = 0.8   # share of graded picks that need a stored beta before that extra check applies


RAW_BEAT_SLACK = 0.01  # with the risk check on: raw beat rate may trail the old way by at most 1 point


def _passes(m: dict, app: dict, risk: bool = False) -> bool:
    """The edge must be real on calls the model never saw. Before betas are stored: lift >= MIN_LIFT, t >= MIN_T and a
    beat rate at least the old way's. With the risk check on, "beat the S&P" is compared on a risk-matched basis
    (a raw beat rate rewards simply holding riskier stocks in a rising market), the risk-matched edge over the other
    ideas must be positive with t >= MIN_T_ADJ, and the raw beat rate may not trail the old way by more than 1 point.
    (Amended 2026-11-06 after the first risk-matched results; see docs/brain_upgrades.md.)"""
    ok = m.get("lift", 0) >= MIN_LIFT and m.get("lift_t", 0) >= MIN_T
    if not risk:
        return bool(ok and m.get("beat", 0) >= app.get("beat", 1))
    return bool(ok and m.get("lift_adj", 0) > 0 and m.get("lift_adj_t", 0) >= MIN_T_ADJ
                and m.get("beat_adj", 0) >= app.get("beat_adj", 1)
                and m.get("beat", 0) >= app.get("beat", 1) - RAW_BEAT_SLACK)


# "Settled yet?" (feature_ideas 2026-12-14, built Dec 14): live_check is re-run every night and acted on at whatever
# look crosses the line, so a plain interval around the real-time lead stops meaning what it says (Johari, Pekelis &
# Walsh 2022). A confidence sequence stays valid however often it is looked at: the asymptotic one of Waudby-Smith,
# Arbour, Sinha, Kennedy & Ramdas (arXiv 2103.06476, Gaussian-mixture boundary; the two-sided normal-mixture bound of
# Robbins). Every choice below is fixed here, before any live number was seen: alpha, the planned size it is tuned
# for, the unit (a call date's mean paired gap; and one value per LIVE_DAYS stretch, since 30-day windows on nearby
# dates share market moves) and the minimum units (with fewer than 5 the estimated spread is too shaky: a zero-gap
# simulation crossed 0 at some look in 15% of runs from 2 units, ~5% from 5). "Settled" is read on stretches only.
# Reporting only: never read by _passes, fit_production, live_check's `ok` or live_veto.
CS_ALPHA = 0.05
CS_PLAN = 100      # units the boundary is tightest around (rho chosen for it, Waudby-Smith et al. eq. for rho*)
CS_MIN_UNITS = 5


def conf_seq(x, alpha: float = CS_ALPHA, plan: int = CS_PLAN) -> dict:
    """A range for the mean of x that holds at every look (asymptotic confidence sequence), not just one. x in time
    order; uses all of it. Returns {t, mean, lo, hi, settled}; lo/hi None under CS_MIN_UNITS units."""
    v = np.array([float(a) for a in x if a is not None and math.isfinite(float(a))])
    t = len(v)
    out = {"t": t, "mean": round(float(v.mean()), 5) if t else None, "lo": None, "hi": None, "settled": False}
    if t < CS_MIN_UNITS:
        return out
    la = -2 * math.log(alpha)
    rho2 = (la + math.log(la + 1)) / plan
    sd = float(v.std(ddof=1))
    half = sd * math.sqrt(2 * (t * rho2 + 1) / (t * t * rho2) * math.log(math.sqrt(t * rho2 + 1) / alpha))
    lo, hi = float(v.mean()) - half, float(v.mean()) + half
    return {**out, "lo": round(lo, 5), "hi": round(hi, 5), "settled": bool(lo > 0 or hi < 0)}


def gap_cs(pairs: list[tuple], days: int | None = None) -> dict | None:
    """pairs: [(call date 'YYYY-MM-DD', gap)] with gap = the tested #1's excess minus the app's #1's on the same call.
    Per call date: the mean gap that day, in date order (by_date). Per stretch: calls grouped into back-to-back windows
    of `days` from the first call date, one mean each (by_stretch). `settled` = 'ahead' / 'behind' once the stretch
    range clears 0 on at least CS_MIN_UNITS stretches, else None. Reporting only (see the note above)."""
    days = days or LIVE_DAYS
    pairs = [(str(d)[:10], float(g)) for d, g in pairs if d and g is not None and math.isfinite(float(g))]
    if not pairs:
        return None
    by_d: dict[str, list[float]] = {}
    for d, g in pairs:
        by_d.setdefault(d, []).append(g)
    dates = sorted(by_d)
    d0 = datetime.fromisoformat(dates[0])
    by_s: dict[int, list[float]] = {}
    for d, g in pairs:
        by_s.setdefault((datetime.fromisoformat(d) - d0).days // days, []).append(g)
    cd = conf_seq([float(np.mean(by_d[d])) for d in dates])
    cs = conf_seq([float(np.mean(by_s[k])) for k in sorted(by_s)])
    settled = ("ahead" if cs["lo"] > 0 else "behind") if cs["settled"] else None
    return {"gap": round(float(np.mean([g for _, g in pairs])), 5), "calls": len(pairs), "dates": len(dates),
            "first": dates[0], "last": dates[-1], "stretches": len(by_s), "stretch_days": days,
            "by_date": cd, "by_stretch": cs, "settled": settled, "alpha": CS_ALPHA, "min_units": CS_MIN_UNITS}


def live_check(model, mu, sd, w, days: int | None = None, min_calls: int | None = None,
               keys: list[str] | None = None, alone: bool = False, need: list[str] | None = None) -> dict:
    """Would the mix (alone=True: the model on its own, as a lone ranker goes live) have done at least as well as the
    app's own #1 on calls made in real time (never practice, so no hindsight; all after every training outcome)? Needs
    min_calls such calls graded at `days`. model None = ridge. Calls that ranker v2 itself ordered are left out: their
    stored #1 is a ranker's pick, not the app's, so comparing against it would compare the model with itself."""
    days, min_calls = days or LIVE_DAYS, min_calls or LIVE_MIN_CALLS
    try:
        live = load(days=days, live_only=True)
    except Exception as e:
        return {"ok": False, "n": 0, "reason": f"{type(e).__name__}"}
    graded = len(live)  # every real-time call graded at `days`, before the two cuts below (shown on the Brain page)
    ranked = sum(1 for b in live if b.get("rv2"))
    # 2026-12-15 brain upgrade: a ranker-ordered call stays in when every idea stored the app's own score ("app0",
    # engine since Dec 15): the app's #1 there is then rebuilt exactly (its score, within the lead group) instead of
    # read from final_rank. Without it the real-time proof stops growing the day a ranker goes live, and a live
    # ranker could never be vetoed by its own calls. Same rule (`ok`), same bar; only the pool keeps filling.
    ranked_kept = sum(1 for b in live if b.get("rv2") and b.get("app0"))
    live = [b for b in live if not b.get("rv2") or b.get("app0")]
    missing = 0
    if need:  # only calls where every idea stored these inputs (a placeholder 0 ties every idea: no real test)
        mask = sum(COV_BIT[k] for k in need if k in COV_BIT)
        kept = [b for b in live if not any(int(c.get("miss", 0)) & mask for c in b["cands"])]
        missing, live = len(live) - len(kept), kept
    mix_p, app_p = [], []
    for b in live:
        xb = _matrix([b], keys or ZKEYS)
        sc = model.predict(xb) if model is not None else ((xb - np.asarray(mu)) / np.asarray(sd)) @ np.asarray(w)
        app = [c.get("app", 0.0) for c in b["cands"]]
        mix_p.append(_pick(b, b["cands"][_top(b, sc if alone else mix_scores(app, sc, MIX_WEIGHT))]))
        shown = None if b.get("rv2") else next((c for c in b["cands"] if c["top"]), None)
        app_p.append(_pick(b, shown or b["cands"][_top(b, app)]))
    mm, am = _metrics(mix_p), _metrics(app_p)
    n = mm.get("n", 0)
    ok = n >= min_calls and mm.get("avg", 0) >= am.get("avg", 0)
    try:  # reporting only: `ok` above is unchanged
        gcs = gap_cs([(m_[4], m_[0] - a_[0]) for m_, a_ in zip(mix_p, app_p)], days)
    except Exception:
        gcs = None
    return {"ok": bool(ok), "n": n, "days": days, "needed": min_calls, "mix": mm, "app": am, "alone": alone,
            "gap_cs": gcs,
            "ranker_ordered": ranked, "ranker_ordered_kept": ranked_kept, "graded": graded, "missing_inputs": missing,
            "checked_at": datetime.now(timezone.utc).isoformat(), **({"need": list(need)} if need else {})}


# 2026-12-05 brain upgrade: a fixed research rule may compete to order the live #1, under a stricter bar than the
# learned models. On prod that night "avoid right-skewed stocks (-z_rskew)" led every candidate on the same walk-forward
# test (+1.45%, t 4.96; risk-matched +1.51%, t 5.43, beat_adj 55.0% vs the stored #1's 54.2%) and on real-time 7-day
# calls (+0.47% vs the app's +0.30%), while the net that went live cleared beat_adj only by a tie. A rule has no fitted
# parameters, but it was chosen after many tries, so besides _passes it must (a) clear the luck bar on raw AND
# risk-matched t and be steady (luck clear / clear_adj / steady), (b) read no input still filling in, and (c) show
# real-time proof: at least LIVE_MIN_CALLS real-time calls at LIVE_DAYS that stored its inputs, on which it did at least
# as well as the app's own #1 (a learned lone model only has to avoid a veto). It goes live as a linear score.
RULE_PREFIX = "rule:"


def rule_weights(fn) -> dict | None:
    """A fixed rule as a linear score over ranker inputs ({z key: weight}), or None if it isn't one (reads a key the
    live ranker can't build, or isn't linear: checked on random inputs)."""
    r = _Reads()
    try:
        fn(r)
    except Exception:
        return None
    keys = sorted(r.keys)
    if not keys or any(k not in ZKEYS for k in keys):
        return None
    zero = dict.fromkeys(keys, 0.0)
    try:
        base = float(fn(zero))
        w = {k: float(fn({**zero, k: 1.0})) - base for k in keys}
        rng = np.random.default_rng(0)
        for _ in range(3):
            v = {k: float(x) for k, x in zip(keys, rng.normal(size=len(keys)))}
            if abs(float(fn(v)) - base - sum(w[k] * v[k] for k in keys)) > 1e-9:
                return None
    except Exception:
        return None
    w = {k: x for k, x in w.items() if abs(x) > 1e-12}
    return w or None


def rule_candidates(full: dict) -> dict:
    """{name: weights} for each fixed rule allowed to compete in fit_production (see the note above)."""
    lk = full.get("luck") or {}
    ok = set(lk.get("clear") or []) & set(lk.get("clear_adj") or []) & set(lk.get("steady") or [])
    filling = set(full.get("provisional") or {})
    low = set(full.get("low_coverage") or {})
    res = full.get("results") or {}
    out = {}
    for name, fn in fixed_rules().items():
        if fn is None or name not in ok or name in filling or not (res.get(name) or {}).get("n"):
            continue
        if any(k in low for k in rule_inputs(fn)):
            continue
        w = rule_weights(fn)
        if w:
            out[name] = w
    return out


def live_veto(live: dict | None) -> bool:
    """A model that passed alone goes live without waiting for real-time proof (practice calls are all there is at first),
    but once enough real-time calls are graded it must not be doing worse than the app's own #1 on them."""
    return bool(live) and live.get("n", 0) >= live.get("needed", LIVE_MIN_CALLS) and not live.get("ok")


def fit_production(results: dict | None = None) -> dict:
    """Refit the production ranker on every graded call. Candidates, all judged on the same walk-forward test (calls
    they never saw): ridge, gradient-boosted trees and a small neural network (each trees/net also on risk-matched
    outcomes). The one with the bigger out-of-sample edge goes live, but only if it clears the gate; otherwise nothing
    changes the ranking."""
    data = load(include_aug=True)
    real = [b for b in data if not b.get("aug")]
    if len(real) < 150:
        return {"active": False, "reason": "not enough graded calls"}
    full = results or run(data=data)  # reuse the same data: loading it twice ran the nightly job out of memory
    aug, data = [b for b in data if b.get("aug")], real
    res = full["results"]
    risk = float(full.get("beta_coverage", 0) or 0) >= RISK_COVERAGE
    app = res.get("app (current #1)", {})
    cands = {"ridge": (res.get("ridge (learned)", {}), "rel"), "gbm": (res.get("gbm (learned)", {}), "rel"),
             "gbm_adj": (res.get("gbm (risk-adjusted)", {}), "rela"),
             "mlp": (res.get("neural net (learned)", {}), "rel"), "mlp_adj": (res.get("neural net (risk-adjusted)", {}), "rela")}
    if aug and "gbm (+ shifted)" in res:
        cands.update({"gbm_aug": (res["gbm (+ shifted)"], "rel"), "gbm_adj_aug": (res["gbm (risk-adjusted, + shifted)"], "rela")})
    names = {"ridge": "ridge (learned)", "gbm": "gbm (learned)", "gbm_adj": "gbm (risk-adjusted)",
             "mlp": "neural net (learned)", "mlp_adj": "neural net (risk-adjusted)",
             "gbm_aug": "gbm (+ shifted)",
             "gbm_adj_aug": "gbm (risk-adjusted, + shifted)"}
    for k in list(cands):  # each model also as it would go live: mixed into the app's score
        if names[k] + MIX in res:
            cands[k + "_mix"] = (res[names[k] + MIX], cands[k][1])
            names[k + "_mix"] = names[k] + MIX
    rules = {}
    for rname, rw_ in rule_candidates(full).items():  # fixed rules that cleared the stricter bar (rule_candidates)
        rules[RULE_PREFIX + rname] = (rname, rw_)
        cands[RULE_PREFIX + rname] = (res[rname], "rel")
        names[RULE_PREFIX + rname] = rname
    # the same inputs the walk-forward test scored (features still filling in are held back; see learn_keys)
    keys = [k for k in (full.get("learn_keys") or learn_keys(coverage(data[len(data) * 2 // 5:]))) if k in ZKEYS] or list(ZKEYS)
    x, y = _xy(data, keys, "rel")
    mu, sd = x.mean(0), x.std(0) + 1e-9
    xs = (x - mu) / sd
    w = np.linalg.solve(xs.T @ xs + 5.0 * np.eye(len(keys)), xs.T @ y)
    edge = "lift_adj" if risk else "lift"
    passing = sorted((k for k, (m, _) in cands.items() if _passes(m, app, risk)),
                     key=lambda k: cands[k][0].get(edge, 0), reverse=True)

    def fit(key: str):
        """The production model for a candidate (trees / net / ridge weights), fit on every graded call."""
        base = key[:-4] if key.endswith("_mix") else key
        kind_ = "ridge" if base == "ridge" else "mlp" if base.startswith("mlp") else "gbm"
        if kind_ == "ridge":
            return kind_, None
        from sklearn.ensemble import HistGradientBoostingRegressor
        fit_on = data + aug if base.endswith("_aug") else data
        xx, yy = _xy(fit_on, keys, cands[key][1])
        return kind_, (MLPRanker(xx, yy) if kind_ == "mlp" else HistGradientBoostingRegressor(
            max_depth=3, learning_rate=0.05, max_iter=150, min_samples_leaf=40, l2_regularization=1.0,
            random_state=7).fit(xx, yy))

    # the candidate with the biggest out-of-sample edge (risk-matched once betas are in) among those clearing the gate;
    # a mix must also hold up on real-time calls (live_check) before it can go live
    best, kind, model, live, lin = "ridge", "ridge", None, None, None
    for k in passing:
        if k in rules:  # a fixed rule: linear, nothing to fit; needs real-time proof on calls that stored its inputs
            rname, rw_ = rules[k]
            rk = list(rw_)
            try:
                lv = {**live_check(None, np.zeros(len(rk)), np.ones(len(rk)), np.array([rw_[q] for q in rk]), keys=rk,
                                   alone=True, need=rule_inputs(fixed_rules()[rname])), "candidate": k}
            except Exception:
                lv = {"ok": False, "n": 0, "candidate": k}
            live = lv
            if not lv.get("ok"):
                continue
            best, kind, model, lin = k, "rule", None, rk
            break
        try:
            kd, m = fit(k)
        except Exception:
            continue
        if k.endswith("_mix"):
            live = live_check(m, mu, sd, w, keys=keys)
            if not live.get("ok"):
                continue
        else:  # a lone model: vetoed once enough real-time calls show it doing worse than the app's #1 (live_veto)
            try:
                lv = {**live_check(m, mu, sd, w, keys=keys, alone=True), "candidate": k}
            except Exception:
                lv = None
            if live_veto(lv):
                live = lv
                continue
            live = lv
        best, kind, model = k, kd, m
        break
    oos, label = cands[best]
    if model is not None:
        try:
            import base64
            import pickle
            blob = base64.b64encode(pickle.dumps(model)).decode()
            db.execute("DELETE FROM kv_cache WHERE k = ?", (GBM_KEY,))
            db.execute("INSERT INTO kv_cache (k, v, created_at) VALUES (?,?,?)", (GBM_KEY, blob, datetime.now(timezone.utc).isoformat()))
        except Exception:
            best, kind, (oos, label) = "ridge", "ridge", cands["ridge"]
    active = best in passing and _passes(oos, app, risk)
    if live is None:  # show how the strongest mix is doing on real-time calls, even while it can't go live
        mixes = sorted((k for k in cands if k.endswith("_mix")), key=lambda k: cands[k][0].get(edge, 0), reverse=True)
        if mixes:
            try:
                live = {**live_check(fit(mixes[0])[1], mu, sd, w, keys=keys), "candidate": mixes[0]}
            except Exception:
                live = None
    # confidence cuts for whatever orders the live #1: this model if it is active, otherwise the app's own score —
    # judged without look-ahead, with cuts that split recent real-time calls into thirds (see _app_confidence)
    blocks = full.get("confidence") or {}
    conf = blocks.get(names.get(best, "")) if active else _app_confidence(blocks)
    if lin is not None:  # the rule goes live as the linear score it was tested as (score_candidates' ridge path)
        rw_ = rules[best][1]
        keys, mu, sd, w = lin, np.zeros(len(lin)), np.ones(len(lin)), np.array([rw_[q] for q in lin])
    out = {"at": datetime.now(timezone.utc).isoformat(), "kind": kind, "model": best, "keys": keys, "mu": mu.tolist(),
           "sd": sd.tolist(), "w": w.tolist(), "oos": oos, "old": app,
           "old_pit": res.get("app, no look-ahead"), "active": active, "trained_on": len(data), "shifted": len(aug), "confidence": conf,
           "weight": MIX_WEIGHT if best.endswith("_mix") else WEIGHT, "mix": best.endswith("_mix"), "live": live,
           "risk_check": risk, "beta_coverage": full.get("beta_coverage"),
           "candidates": {k: m for k, (m, _) in cands.items()}}
    if isinstance(model, ScreenedModel):
        out["screened_keys"] = model.kept
    db.execute("DELETE FROM kv_cache WHERE k = ?", (RANKER_KEY,))
    db.execute("INSERT INTO kv_cache (k, v, created_at) VALUES (?,?,?)", (RANKER_KEY, json.dumps(out), out["at"]))
    _cache["v"], _cache["at"] = out, datetime.now(timezone.utc).timestamp()
    _gbm["at"] = None
    return out


CONF_LIVE_DAYS = 7     # real-time calls whose spread sets the live confidence cuts while the ranker is off. Short on
#                        purpose: on prod the median live spread stepped from ~0.12 to ~0.20 on Nov 9 and stayed there
CONF_LIVE_MIN = 150    # fewer than this: keep the walk-forward cuts


def _live_spreads(days: int = CONF_LIVE_DAYS) -> list[float]:
    """How far each recent real-time call's #1 stood out on the app's score (final_score of the #1 minus the belief's
    average idea), the same spread engine.process_belief labels. Aggregated in SQL: one number per belief."""
    since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    rows = db.query(
        """SELECT MAX(CASE WHEN p.final_rank = 0 THEN p.final_score END) - AVG(p.final_score) AS sp
           FROM picks p JOIN beliefs b ON b.id = p.belief_id
           WHERE b.source <> 'seed_backfill' AND b.created_at >= ?
           GROUP BY p.belief_id HAVING COUNT(*) >= 2""", (since,))
    return [float(r["sp"]) for r in rows if r.get("sp") is not None]


def _app_confidence(blocks: dict) -> dict | None:
    """Confidence thirds for the live #1 while the ranker is off (the app's own score orders it).

    Before 2026-11-15 these were the thirds of the app's STORED score on practice calls, which carries look-ahead
    (track records that include later outcomes): its "high" third showed +2.5 pts. Now the thirds and their results
    come from the app's score as it stood on each call's date ("app, no look-ahead"). And the cuts: on prod, 56% of
    live #1 picks were labelled "high" and 15% "low" (Nov 8-15, 955 calls), because live spreads run wider than the
    practice ones the cuts came from. So when enough real-time calls exist (last CONF_LIVE_DAYS), the cuts split those
    calls into thirds;
    "high" then means the top third of how far a #1 stands out, as it did in the test. Labels only: no ordering."""
    conf = blocks.get("app, no look-ahead") or blocks.get("app (current #1)")
    if not conf:
        return conf
    conf = {**conf, "basis": "app, no look-ahead" if "app, no look-ahead" in blocks else "app (current #1)"}
    try:
        sp = _live_spreads()
    except Exception:
        sp = []
    if len(sp) >= CONF_LIVE_MIN:
        q1, q2 = (float(x) for x in np.quantile(np.array(sp), [1 / 3, 2 / 3]))
        conf.update({"cuts_test": conf.get("cuts"), "cuts": [round(q1, 6), round(q2, 6)], "cuts_from": "live",
                     "cuts_n": len(sp)})
    return conf


_gbm = {"at": None, "m": None}


def _gbm_model(at: str):
    if _gbm["at"] != at:
        import base64
        import pickle
        row = db.query_one("SELECT v FROM kv_cache WHERE k = ?", (GBM_KEY,))
        _gbm["m"] = pickle.loads(base64.b64decode(row["v"])) if row else None
        _gbm["at"] = at
    return _gbm["m"]


_cache = {"v": None, "at": 0.0}


def ranker() -> dict | None:
    import time
    if _cache["v"] is None or time.time() - _cache["at"] > 600:
        row = db.query_one("SELECT v FROM kv_cache WHERE k = ?", (RANKER_KEY,))
        _cache["v"], _cache["at"] = (db.loads(row["v"], None) if row else None), time.time()
    return _cache["v"]


def score_candidates(nums: list[dict], directions: list[str]) -> list[float] | None:
    """Ranker v2 scores for one belief's candidates (None when the ranker isn't active)."""
    r = ranker()
    if not r or not r.get("active") or len(nums) < 2:
        return None
    keep = [i for i, d in enumerate(directions) if directional(d)]
    if len(keep) < 2:
        return None
    if len(keep) < len(nums):  # score the directional ideas among themselves; others get their average (no reorder)
        sub = score_candidates([nums[i] for i in keep], [directions[i] for i in keep])
        if sub is None:
            return None
        out = [float(np.mean(sub))] * len(nums)
        for i, v in zip(keep, sub):
            out[i] = v
        return out
    rows = []
    for num, d in zip(nums, directions):
        num = _with_derived(num or {})
        sign = -1.0 if str(d).lower() == "bearish" else 1.0
        f = {k: float(num.get(k, 1.0 if k == "beta" else 0.0) or 0.0) * (sign if k in DIRECTIONAL else 1.0)
             for k in FEATS}
        f["bearish"] = 1.0 if sign < 0 else 0.0
        for k in REG_KEYS:
            f[k] = float(num.get(k, 0.0) or 0.0)
        rows.append(f)
    for k in FEATS:
        vals = np.array([f[k] for f in rows]); m, s_ = vals.mean(), vals.std()
        for f, z in zip(rows, (vals - m) / (s_ if s_ > 1e-9 else 1.0)):
            f["z_" + k] = float(z)
    for f in rows:
        for a, g in INTERACTIONS:
            f[f"zx_{a}_{g}"] = f.get("z_" + a, 0.0) * f.get(g, 0.0)
    if r.get("kind") in ("gbm", "mlp"):  # the stored model (trees or neural net), same inputs either way
        try:
            m = _gbm_model(r["at"])
            if m is not None:
                return [float(v) for v in m.predict(np.array([[f.get(k, 0.0) for k in r["keys"]] for f in rows]))]
        except Exception:
            pass  # fall back to the ridge weights fitted alongside it
    mu, sd, w = np.array(r["mu"]), np.array(r["sd"]), np.array(r["w"])
    return [float(((np.array([f.get(k, 0.0) for k in r["keys"]]) - mu) / sd) @ w) for f in rows]
