"""
MarketPlayground's own neural network.

What it learns: for a (belief, candidate ticker) pair, how much that ticker
will beat SPY in the direction the belief called for over the next
MP_LABEL_DAYS (default 30) days. It trains on every graded pick from every
user plus seeded beliefs.

How it is kept honest:
- Features are frozen at the moment the pick is made (stored with the pick),
  so training never sees information from after the entry date.
- Walk-forward test: train only on picks whose grade was known before the
  test period starts; test on the later picks.
- A new version is only ACTIVE if, on that unseen later period, its top pick
  per belief beats both "average candidate" and Claude's own top pick.
  Otherwise it is saved in SHADOW mode: it scores picks for monitoring but
  does not change what users see.
- Backfilled (historical seed) rows never expose Claude's score/rank as a
  feature, because Claude may know how those years played out.

Start: scikit-learn MLP (runs on Render starter). The feature pipeline is
plain arrays, so it can move to PyTorch and a bigger network later.
"""
from __future__ import annotations

import io
import math
import os
import pickle
import threading
import time
import uuid
from datetime import date, datetime, timezone
from typing import Optional

import numpy as np

from . import db

# 90 days: in the offline check this got promoted only on real signal, while 30-day labels were
# too noisy to ever clear the bar. (Track record in learning.py stays at 30 days: it reacts faster.)
LABEL_DAYS = int(os.getenv("MP_NN_LABEL_DAYS", "90"))
TARGET = os.getenv("MP_NN_TARGET", "selection").lower()  # selection = vs the simple choice; market = vs SPY (old)
MIN_TRAIN = int(os.getenv("MP_NN_MIN_TRAIN", "300"))
MIN_TEST = int(os.getenv("MP_NN_MIN_TEST", "80"))
# within = learn each pick's label minus its belief's average (what ranking needs; research.py's ranker v2
# does the same). raw = the old label. In production ~35% of the 90-day sel_edge variance was between
# beliefs (whole belief beat or lagged its fund), which the network could only fit by memorizing belief text.
LABEL_MODE = os.getenv("MP_NN_LABEL_MODE", "within").lower()
MAX_WEIGHT = float(os.getenv("MP_NN_MAX_WEIGHT", "0.6"))
# numeric = only the MODEL_NUMERIC numbers (what ranker v2's trees use). all = also the hashed belief text and
# ticker/theme categories (the old inputs). On production data (2026-11-04, same walk-forward split) the hashed
# ticker column alone flipped top-pick lift from about +0.5% to -0.8% and Spearman from +0.01 to -0.06: ticker
# history memorized before the cutoff does not carry over, and belief text is constant inside a belief.
INPUTS = os.getenv("MP_NN_INPUTS", "numeric").lower()
TEXT_DIM = 2 ** 12
CAT_DIM = 2 ** 11

NUMERIC = [
    "cand_dir", "core_dir", "same_dir", "log_horizon", "conviction",
    "mom20", "mom60", "mom250", "vol20", "vol60", "rs60", "dist_high", "log_price",
    "has_claude", "claude_score", "claude_rank_frac", "n_cands", "is_etf", "backfill",
]

# Stored with every pick for analysis, but NOT fed to the network: training data is mostly
# backfill (where Claude's score is hidden) while live picks have it, so feeding it would
# make live inputs look unlike anything the network trained on. Claude's view is blended
# in separately, with a weight the walk-forward test earns (see train()).
MODEL_NUMERIC = [k for k in NUMERIC if k not in ("has_claude", "claude_score", "claude_rank_frac", "backfill")]

_load_lock = threading.Lock()
_loaded: dict = {"at": 0.0, "row": None, "model": None}


# ---------------- features ----------------

def make_features(
    *,
    belief_text: str,
    themes: list[str],
    core_direction: str,
    horizon_days: int,
    conviction: str,
    cand: dict,
    market: dict,
    rank: int,
    n_cands: int,
    is_etf: bool,
    backfill: bool,
) -> dict:
    """Plain-JSON feature record stored with each pick (frozen at entry time)."""
    dsign = {"bullish": 1.0, "bearish": -1.0, "volatile": 0.0}
    cdir = dsign.get(cand.get("direction", "bullish"), 1.0)
    core = dsign.get(core_direction, 0.0)
    has_claude = 0.0 if backfill else 1.0
    num = {
        "cand_dir": cdir,
        "core_dir": core,
        "same_dir": 1.0 if cdir == core else 0.0,
        "log_horizon": math.log(max(horizon_days, 1)) / math.log(730),
        "conviction": {"low": 0.0, "medium": 0.5, "high": 1.0}.get(conviction, 0.5),
        "mom20": market.get("mom20", 0.0),
        "mom60": market.get("mom60", 0.0),
        "mom250": market.get("mom250", 0.0),
        # 12-1 momentum (research + ranker v2 only; not part of MODEL_NUMERIC)
        "mom_12_1": market.get("mom_12_1", 0.0),
        # frog-in-the-pan information discreteness (research + ranker v2 only; not part of MODEL_NUMERIC)
        "fip_id": market.get("fip_id", 0.0),
        # residual (beta-adjusted) 12-1 momentum (research + ranker v2 only; not part of MODEL_NUMERIC)
        "resid_mom": market.get("resid_mom", 0.0),
        "beta": market.get("beta", 1.0),
        # lottery-ness: mean of the 5 biggest daily returns in the last month (research + ranker v2 only)
        "max5": market.get("max5", 0.0),
        # intermediate (12-7 month) momentum, Novy-Marx's "echo" (research + ranker v2 only; not MODEL_NUMERIC)
        "mom_12_7": market.get("mom_12_7", 0.0),
        # moving average distance, 21-day / 200-day average close - 1 (research + ranker v2 only; not MODEL_NUMERIC)
        "mad": market.get("mad", 0.0),
        # Amihud illiquidity, log(1 + 1e8 * mean |return| per dollar traded) (research + ranker v2 only; not MODEL_NUMERIC)
        "amihud": market.get("amihud", 0.0),
        # continuing overreaction, weighted signed volume over 12 months (research + ranker v2 only; not MODEL_NUMERIC)
        "co": market.get("co", 0.0),
        # return seasonality, same ~3 months in past years (research + ranker v2 only; not MODEL_NUMERIC)
        "seas": market.get("seas", 0.0),
        # relative downside beta, beta on below-average market days minus beta (research + ranker v2 only; not MODEL_NUMERIC)
        "dbeta": market.get("dbeta", 0.0),
        # idiosyncratic volatility, 1-month residual vol vs SPY (research + ranker v2 only; not MODEL_NUMERIC)
        "ivol": market.get("ivol", 0.30),
        # long-term reversal, return from ~3 years to ~1 year ago (research + ranker v2 only; not MODEL_NUMERIC)
        "ltr": market.get("ltr", 0.0),
        # price delay, how late weekly returns follow SPY (research + ranker v2 only; not MODEL_NUMERIC)
        "delay": market.get("delay", 0.20),
        # realized skewness, daily log returns over ~3 months (research + ranker v2 only; not MODEL_NUMERIC)
        "rskew": market.get("rskew", 0.0),
        "coskew": market.get("coskew", 0.0),
        # variability of daily dollar volume over ~1 year (research + ranker v2 only; not MODEL_NUMERIC)
        "cvvol": market.get("cvvol", 0.0),
        # timing of the 52-week high, 0 = today, 1 = a year ago (research + ranker v2 only; not MODEL_NUMERIC)
        "hi_age": market.get("hi_age", 0.5),
        # log mean daily dollar volume over ~1 year (research + ranker v2 only; not MODEL_NUMERIC)
        "ldvol": market.get("ldvol", 15.0),
        # volatility of volatility, CV of 12 monthly realized vols (research + ranker v2 only; not MODEL_NUMERIC)
        "vov": market.get("vov", 0.35),
        # risk-adjusted momentum, MSCI-style 6m and 12m (skip 1m) over 3y weekly vol (research + ranker v2 only; not MODEL_NUMERIC)
        "rmom": market.get("rmom", 0.0),
        # exponential-regression momentum (Clenow): 90-session annualized log-slope x R^2 (research + ranker v2 only; not MODEL_NUMERIC)
        "eslope": market.get("eslope", 0.0),
        # earnings announcement return proxy: 3-day excess return around the biggest volume spike of the last quarter (research + ranker v2 only; not MODEL_NUMERIC)
        "ear": market.get("ear", 0.0),
        # return acceleration: last ~6 months' return minus the 6 months before (research + ranker v2 only; not MODEL_NUMERIC)
        "acc": market.get("acc", 0.0),
        # betting against correlation: correlation of 3-day log returns with SPY over ~5 years (research + ranker v2 only; not MODEL_NUMERIC)
        "corr": market.get("corr", 0.5),
        # salience theory value: salience-weighted minus plain mean daily return, last ~month vs SPY (research + ranker v2 only; not MODEL_NUMERIC)
        "st": market.get("st", 0.0),
        # abnormal turnover: log of last month's mean daily volume over the ~11 months before (research + ranker v2 only; not MODEL_NUMERIC)
        "atv": market.get("atv", 0.0),
        # left-tail risk: 5% expected shortfall of daily returns over ~a year, as a positive loss (research + ranker v2 only; not MODEL_NUMERIC)
        "ltail": market.get("ltail", 0.045),
        # capital gains overhang: price vs the turnover-weighted price holders paid, ~3 years (research + ranker v2 only; not MODEL_NUMERIC)
        "cgo": market.get("cgo", 0.0),
        # years listed (new issues puzzle), first bar to the pick's date, capped at 2.5 (research + ranker v2 only; not MODEL_NUMERIC)
        "list_age": market.get("list_age", 2.5),
        # change in trading activity: log of the last ~6 months' mean volume over the year ~2-3 years back (research + ranker v2 only; not MODEL_NUMERIC)
        "dvol": market.get("dvol", 0.0),
        # aggregate volatility risk: 1-month beta to VIXY (dVIX stand-in) beside SPY (research + ranker v2 only; not MODEL_NUMERIC)
        "vxb": market.get("vxb", 0.0),
        # short-term residual reversal: last month's return beyond what SPY explains, per unit of residual noise (research + ranker v2 only; not MODEL_NUMERIC)
        "srev": market.get("srev", 0.0),
        # trailing 12-month dividend yield, 0 for a non-payer (research + ranker v2 only; not MODEL_NUMERIC)
        "dyld": market.get("dyld", 0.0),
        "vol20": market.get("vol20", 0.35),
        "vol60": market.get("vol60", 0.35),
        "rs60": market.get("rs60", 0.0),
        "dist_high": market.get("dist_high", 0.0),
        "log_price": market.get("log_price", 3.0) / 8.0,
        "has_claude": has_claude,
        "claude_score": has_claude * float(cand.get("score", 0.5)),
        "claude_rank_frac": has_claude * (1.0 - rank / max(n_cands, 1)),
        "n_cands": n_cands / 12.0,
        "is_etf": 1.0 if is_etf else 0.0,
        "backfill": 1.0 if backfill else 0.0,
        # volume profile (stored for research and ranker v2; not part of MODEL_NUMERIC)
        **{k: float(market.get(k, d)) for k, d in (("vp_poc_dist", 0.0), ("vp_vah_dist", 0.0), ("vp_val_dist", 0.0),
                                                    ("vp_above_value", 0.0), ("vp_below_value", 0.0), ("rvol", 1.0),
                                                    ("reg_trend", 0.0), ("reg_crisis", 0.0), ("reg_calm", 0.0),
                                                    ("mu_dist", 0.0), ("mu_slope", 0.0), ("mu_up", 0.0),
                                                    ("mu_age", 0.0), ("mu_flips", 0.0))},
    }
    ticker = cand["ticker"]
    cats = [f"tk={ticker}", f"exp={cand.get('exposure', '')}", f"cdir={cand.get('direction', '')}",
            f"core={core_direction}", f"conv={conviction}"]
    cats += [f"th={t}" for t in themes] + [f"th:tk={t}|{ticker}" for t in themes]
    text = f"{belief_text} {' '.join(themes)} {cand.get('rationale', '')}"
    return {"num": num, "cats": cats, "text": text}


def _vectorizers():
    from sklearn.feature_extraction import FeatureHasher
    from sklearn.feature_extraction.text import HashingVectorizer

    tv = HashingVectorizer(n_features=TEXT_DIM, alternate_sign=False, ngram_range=(1, 2),
                           stop_words="english", norm="l2")
    ch = FeatureHasher(n_features=CAT_DIM, input_type="string", alternate_sign=False)
    return tv, ch


def on_claude_scale(preds, claude_parts) -> list[float]:
    """Put network predictions on the same spread as one belief's Claude scores.

    The network predicts small excess returns (often within a few %), so a fixed
    mapping makes every candidate look alike and the network can never change the
    order. Standardize within the belief, then use Claude's spread (at least 0.08)."""
    p = np.asarray(preds, dtype=float)
    c = np.asarray(claude_parts, dtype=float)
    if len(p) < 2 or p.std() < 1e-9:
        return list(c)
    z = np.clip((p - p.mean()) / p.std(), -2.0, 2.0)
    return list(c.mean() + z * max(float(c.std()), 0.08))


def _clip(v: float) -> float:
    if v is None or (isinstance(v, float) and (math.isnan(v) or math.isinf(v))):
        return 0.0
    return max(-3.0, min(3.0, float(v)))


def vectorize(records: list[dict], inputs: Optional[str] = None):
    """Model inputs. A stored version must be scored with the inputs it was trained on (see model_inputs)."""
    from scipy.sparse import csr_matrix, hstack

    xn = csr_matrix(np.array([[_clip(r["num"].get(k, 0.0)) for k in MODEL_NUMERIC] for r in records], dtype=np.float32)
                    .reshape(len(records), len(MODEL_NUMERIC)))
    if (inputs or INPUTS) == "numeric":
        return xn
    tv, ch = _vectorizers()
    xt = tv.transform([r["text"] for r in records])
    xc = ch.transform([r["cats"] for r in records])
    return hstack([xt, xc, xn]).tocsr()


def model_inputs(row: Optional[dict]) -> str:
    """Which inputs a stored version was trained on. Versions saved before this setting existed used 'all'."""
    return ((row or {}).get("metrics") or {}).get("inputs", "all")


# ---------------- training ----------------

def _training_rows() -> list[dict]:
    rows = db.query(
        """SELECT p.id, p.belief_id, p.features, p.claude_score, p.entry_date,
                  o.eval_date, o.dir_excess, o.sel_edge, b.source
           FROM picks p
           JOIN outcomes o ON o.pick_id = p.id AND o.checkpoint_days = ?
           JOIN beliefs b ON b.id = p.belief_id
           WHERE p.features IS NOT NULL
           ORDER BY p.id""",  # fixed order: the same data must train the same network (no nightly lottery)
        (LABEL_DAYS,),
    )
    out = []
    for r in rows:
        f = db.loads(r["features"])
        if not f:
            continue
        r["features"] = f
        # What the network learns: did this pick express the belief better than the simple choice
        # (sector fund / basket of same-direction ideas)? Whether the belief itself came true is the
        # user's call and is removed from the label. MP_NN_TARGET=market restores the old vs-SPY label.
        if TARGET == "market":
            y = r["dir_excess"]
        else:
            y = r.get("sel_edge")
            if y is None:
                continue  # a lone idea has nothing to be compared with
        r["label"] = max(-0.5, min(0.5, float(y)))
        out.append(r)
    return out


def within_belief(belief_ids: list[str], labels: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(labels minus their belief's mean, mask of rows whose belief has 2+ rows).

    Only the order of ideas inside one belief matters for picking, so the belief-level part of the
    label is noise to the network. A belief with a single row has nothing to compare against."""
    groups: dict[str, list[int]] = {}
    for i, b in enumerate(belief_ids):
        groups.setdefault(b, []).append(i)
    out = np.array(labels, dtype=np.float32).copy()
    keep = np.zeros(len(out), dtype=bool)
    for idx in groups.values():
        a = np.array(idx)
        out[a] -= out[a].mean()
        keep[a] = len(a) >= 2
    return out, keep


def _spearman(a: np.ndarray, b: np.ndarray) -> float:
    if len(a) < 3:
        return 0.0
    ra = a.argsort().argsort().astype(float)
    rb = b.argsort().argsort().astype(float)
    if ra.std() == 0 or rb.std() == 0:
        return 0.0
    return float(np.corrcoef(ra, rb)[0, 1])


def _top_pick_lift(belief_ids: list[str], scores: np.ndarray, labels: np.ndarray) -> tuple[float, int]:
    """Mean over beliefs of (label of top-scored pick − mean label of that belief's picks)."""
    groups: dict[str, list[int]] = {}
    for i, b in enumerate(belief_ids):
        groups.setdefault(b, []).append(i)
    lifts = []
    for idx in groups.values():
        if len(idx) < 2:
            continue
        idx_arr = np.array(idx)
        top = idx_arr[np.argmax(scores[idx_arr])]
        lifts.append(labels[top] - labels[idx_arr].mean())
    return (float(np.mean(lifts)) if lifts else 0.0), len(lifts)


class Ensemble:
    """Average of a few small networks trained with different seeds (steadier than one)."""

    def __init__(self, models):
        self.models = models

    def predict(self, x):
        return np.mean([m.predict(x) for m in self.models], axis=0)


def _fit_ensemble(x, y, n: int, seed: int):
    from sklearn.neural_network import MLPRegressor

    models = []
    for k in range(n):
        # Small and strongly regularized: returns are noisy. In the offline check
        # (ml_check.py) this matched the hidden truth better than (64, 32) / alpha 1e-3.
        m = MLPRegressor(hidden_layer_sizes=HIDDEN, activation="relu", alpha=ALPHA,
                         learning_rate_init=1e-3, max_iter=300, early_stopping=x.shape[0] >= 50,
                         n_iter_no_change=15, random_state=seed + k)
        m.fit(x, y)
        models.append(m)
    return Ensemble(models)


def _lift_detail(belief_ids, scores, labels) -> tuple[float, float, int]:
    """(mean lift, t-stat, n beliefs) for 'top-scored pick vs average pick' per belief."""
    groups: dict[str, list[int]] = {}
    for i, b in enumerate(belief_ids):
        groups.setdefault(b, []).append(i)
    lifts = []
    for idx in groups.values():
        if len(idx) < 2:
            continue
        a = np.array(idx)
        lifts.append(labels[a[np.argmax(scores[a])]] - labels[a].mean())
    if not lifts:
        return 0.0, 0.0, 0
    arr = np.array(lifts)
    se = arr.std(ddof=1) / math.sqrt(len(arr)) if len(arr) > 1 else float("inf")
    return float(arr.mean()), float(arr.mean() / se) if se > 0 else 0.0, len(arr)


ENSEMBLE = int(os.getenv("MP_NN_ENSEMBLE", "3"))
HIDDEN = tuple(int(x) for x in os.getenv("MP_NN_HIDDEN", "32").split(","))
ALPHA = float(os.getenv("MP_NN_ALPHA", "0.1"))
MIN_T = float(os.getenv("MP_NN_MIN_T", "2.0"))
# Promotion also needs enough DIFFERENT beliefs in the test period. With ~35, a network trained on
# pure noise got promoted in the offline check (best of 4 blend weights at t>=2 is easy to hit by luck).
MIN_TEST_BELIEFS = int(os.getenv("MP_NN_MIN_TEST_BELIEFS", "50"))
KEEP_VERSIONS = int(os.getenv("MP_NN_KEEP_VERSIONS", "8"))


def train(force: bool = False, seed: int = 7) -> dict:
    """Train a new version, evaluate walk-forward, save as active/shadow/rejected."""
    from sklearn.linear_model import Ridge

    rows = _training_rows()
    if len(rows) < MIN_TRAIN + MIN_TEST and not force:
        return {"status": "skipped", "reason": f"need {MIN_TRAIN + MIN_TEST} graded picks, have {len(rows)}"}
    if len(rows) < 20:
        return {"status": "skipped", "reason": f"only {len(rows)} graded picks"}

    entry_dates = sorted(r["entry_date"] for r in rows)
    cutoff = entry_dates[int(len(entry_dates) * 0.8)]
    train_rows = [r for r in rows if r["eval_date"] < cutoff]   # outcome known before the test period
    test_rows = [r for r in rows if r["entry_date"] >= cutoff]
    if len(train_rows) < 10 or len(test_rows) < 5:
        return {"status": "skipped", "reason": "not enough rows on both sides of the walk-forward split"}

    ytr = np.array([r["label"] for r in train_rows], dtype=np.float32)
    if LABEL_MODE == "within":
        ytr, keep = within_belief([r["belief_id"] for r in train_rows], ytr)
        train_rows = [r for r, k in zip(train_rows, keep) if k]
        ytr = ytr[keep]
        if len(train_rows) < 10:
            return {"status": "skipped", "reason": "not enough beliefs with 2+ graded picks before the test period"}
    xtr = vectorize([r["features"] for r in train_rows])
    xte = vectorize([r["features"] for r in test_rows])
    yte = np.array([r["label"] for r in test_rows], dtype=np.float32)

    model = _fit_ensemble(xtr, ytr, ENSEMBLE, seed)
    pred = model.predict(xte)
    lin_pred = Ridge(alpha=1.0).fit(xtr, ytr).predict(xte)

    base_mse = float(np.mean((yte - ytr.mean()) ** 2))
    mse = float(np.mean((yte - pred) ** 2))
    bids = [r["belief_id"] for r in test_rows]
    nn_lift, nn_t, n_groups = _lift_detail(bids, pred, yte)
    lin_lift, _, _ = _lift_detail(bids, lin_pred, yte)
    claude_scores = np.array([float(r["claude_score"] or 0.0) for r in test_rows])
    rho = _spearman(pred, yte)

    # Claude baseline. Prefer live beliefs; with too few, use all test beliefs (for backfill
    # rows Claude may know how history played out, which only makes the bar HIGHER).
    live = np.array([r["source"] != "seed_backfill" for r in test_rows])
    use = live if len({b for b, l in zip(bids, live) if l}) >= 30 else np.ones(len(test_rows), bool)
    ub = [b for b, u in zip(bids, use) if u]
    uc, up, uy = claude_scores[use], pred[use], yte[use]
    claude_lift, _, n_claude = _lift_detail(ub, uc, uy)

    # How much should the network move Claude's ordering? Try a few weights on unseen beliefs.
    groups: dict[str, list[int]] = {}
    for i, b in enumerate(ub):
        groups.setdefault(b, []).append(i)
    blended_nn = np.zeros(len(ub))
    for idx in groups.values():
        a = np.array(idx)
        blended_nn[a] = on_claude_scale(up[a], uc[a])
    trials = {}
    for w in (0.2, 0.35, 0.5, 0.65):
        mix = (1 - w) * uc + w * blended_nn
        lift, _, _ = _lift_detail(ub, mix, uy)
        diffs = []
        for idx in groups.values():
            a = np.array(idx)
            if len(a) < 2:
                continue
            diffs.append(uy[a[np.argmax(mix[a])]] - uy[a[np.argmax(uc[a])]])
        d = np.array(diffs) if diffs else np.zeros(1)
        se = d.std(ddof=1) / math.sqrt(len(d)) if len(d) > 1 and d.std() > 0 else float("inf")
        trials[w] = {"lift": float(lift), "gain_vs_claude": float(d.mean()), "t": float(d.mean() / se)}
    best_w = max(trials, key=lambda w: trials[w]["gain_vs_claude"])
    best = trials[best_w]

    enough = (len(train_rows) >= MIN_TRAIN and len(test_rows) >= MIN_TEST
              and len(groups) >= MIN_TEST_BELIEFS)
    beats = rho > 0.03 and nn_lift > 0 and best["gain_vs_claude"] > 0 and best["t"] >= MIN_T
    status = "active" if (enough and beats) else "shadow" if rho > -0.05 else "rejected"
    if status == "active":
        reason = "improved Claude's picks on later beliefs it had never seen"
    elif not enough:
        reason = "needs more graded picks before it can be trusted"
    elif nn_lift > 0 and best["gain_vs_claude"] > 0:
        reason = "looks promising but the edge isn't clear of luck yet"
    elif nn_lift > 0:
        reason = "learned something, but not more than Claude already knows"
    else:
        reason = "did not beat the baselines yet"
    metrics = {
        "label_days": LABEL_DAYS, "label_mode": LABEL_MODE, "inputs": INPUTS, "cutoff": cutoff, "ensemble": ENSEMBLE,
        "mse": mse, "baseline_mse": base_mse, "spearman": rho,
        "top_pick_lift": nn_lift, "top_pick_lift_t": nn_t,
        "linear_top_pick_lift": lin_lift, "linear_spearman": _spearman(lin_pred, yte),
        "claude_top_pick_lift": claude_lift, "claude_beliefs_in_test": n_claude,
        "claude_baseline": "live" if use is live else "all",
        "blend_weight": best_w if status == "active" else 0.0,
        "blend_gain_vs_claude": best["gain_vs_claude"], "blend_gain_t": best["t"],
        "blend_trials": {str(k): v for k, v in trials.items()},
        "beliefs_in_test": n_groups,
        "train_backfill_share": float(np.mean([r["source"] == "seed_backfill" for r in train_rows])),
        "reason": reason,
    }

    # Refit on all rows for the stored version (the evaluation above decides status).
    yall = np.array([r["label"] for r in rows], dtype=np.float32)
    fit_rows = rows
    if LABEL_MODE == "within":
        yall, keep = within_belief([r["belief_id"] for r in rows], yall)
        fit_rows = [r for r, k in zip(rows, keep) if k]
        yall = yall[keep]
    final = _fit_ensemble(vectorize([r["features"] for r in fit_rows]), yall, ENSEMBLE, seed)

    buf = io.BytesIO()
    pickle.dump(final, buf)
    mid = f"nn-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6]}"
    if status == "active":
        db.execute("UPDATE nn_models SET status = 'retired' WHERE status = 'active'")
    db.execute(
        "INSERT INTO nn_models (id, created_at, status, n_train, n_test, metrics, blob) VALUES (?,?,?,?,?,?,?)",
        (mid, datetime.now(timezone.utc).isoformat(), status, len(train_rows), len(test_rows),
         db.dumps(metrics), buf.getvalue()),
    )
    _prune()
    with _load_lock:
        _loaded["at"] = 0.0
    return {"status": status, "id": mid, "n_train": len(train_rows), "n_test": len(test_rows), **metrics}


def _prune() -> None:
    """Keep the active model plus the newest few versions' weights; older ones keep metrics only."""
    rows = db.query("SELECT id, status FROM nn_models WHERE length(blob) > 0 ORDER BY created_at DESC")
    keep = 0
    for r in rows:
        if r["status"] == "active":
            continue
        keep += 1
        if keep > KEEP_VERSIONS:
            db.execute("UPDATE nn_models SET blob = ? WHERE id = ?", (b"", r["id"]))


def history(limit: int = 20) -> list[dict]:
    rows = db.query(
        "SELECT id, created_at, status, n_train, n_test, metrics FROM nn_models ORDER BY created_at DESC LIMIT ?",
        (limit,),
    )
    for r in rows:
        r["metrics"] = db.loads(r["metrics"], {})
    return rows


# ---------------- inference ----------------

def _current() -> tuple[Optional[dict], object]:
    with _load_lock:
        if time.time() - _loaded["at"] < 600:
            return _loaded["row"], _loaded["model"]
        row = db.query_one(
            """SELECT id, status, n_train, n_test, metrics, blob FROM nn_models
               WHERE status IN ('active','shadow') AND length(blob) > 0
               ORDER BY CASE status WHEN 'active' THEN 0 ELSE 1 END, created_at DESC LIMIT 1"""
        )
        model = None
        if row:
            blob = row.pop("blob")
            model = pickle.loads(bytes(blob))
            row["metrics"] = db.loads(row["metrics"], {})
        _loaded.update(at=time.time(), row=row, model=model)
        return row, model


def status() -> dict:
    row, _ = _current()
    if not row:
        return {"status": "none", "weight": 0.0}
    return {**row, "weight": blend_weight(row)}


def blend_weight(row: Optional[dict]) -> float:
    if not row or row.get("status") != "active":
        return 0.0
    m = row.get("metrics") or {}
    if "blend_weight" in m:  # earned on the walk-forward test
        return float(min(MAX_WEIGHT, m["blend_weight"]))
    return min(MAX_WEIGHT, row.get("n_train", 0) / 3000.0 + 0.1)


def predict(records: list[dict]) -> tuple[Optional[list[float]], float, Optional[str]]:
    """(predictions or None, blend weight, model id)."""
    row, model = _current()
    if model is None or not records:
        return None, 0.0, None
    preds = model.predict(vectorize(records, model_inputs(row)))
    return [float(p) for p in preds], blend_weight(row), row["id"]
