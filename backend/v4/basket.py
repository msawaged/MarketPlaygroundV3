"""
Asset basket builder (v4, Claude).

Turns a plain-language goal ("70% stocks, 30% bonds for moderate growth",
"something safe for a house down payment in 3 years") into 2-6 ETFs/stocks
with allocations that add up to 100%. Tickers are checked against Alpaca when
market data is available. Same response shape the existing Basket Builder page reads.
"""
from __future__ import annotations

import json
import math
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from typing import Any, Optional

from . import interpreter, market

SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["basket", "goal", "risk_profile", "historical_note"],
    "properties": {
        "basket": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["ticker", "type", "allocation_pct", "rationale"],
                "properties": {
                    "ticker": {"type": "string"},
                    "type": {"type": "string", "enum": ["stock", "etf", "bond etf", "commodity etf", "cash-like"]},
                    "allocation_pct": {"type": "number"},
                    "rationale": {"type": "string"},
                },
            },
        },
        "goal": {"type": "string"},
        "risk_profile": {"type": "string", "enum": ["conservative", "moderate", "aggressive"]},
        "historical_note": {"type": "string"},
    },
}

SYSTEM = """You build simple, diversified investment baskets for MarketPlayground users from a plain-language goal.

Rules:
- 2 to 6 holdings, US-listed and liquid; prefer broad, low-cost ETFs, and individual stocks only when the goal names them.
- Allocations are whole-number percentages that add up to 100. Respect any split the user states (e.g. 70/30).
- type: stock, etf, bond etf, commodity etf, or cash-like (e.g. short-term Treasury ETFs).
- rationale: one short sentence per holding, in plain words.
- goal: restate the goal in under 12 words.
- risk_profile: from the user's wording and time horizon.
- historical_note: one sentence, in plain words, on what mostly drives this mix's ups and downs (e.g. "moves mostly with US stocks; the bonds soften the drops"). No numbers, percentages, dates or returns: the app shows the mix's measured history from real prices beside it. No promised or predicted returns.
- No crypto unless the user asks for it."""


def _fallback(goal: str) -> dict:
    return {
        "basket": [
            {"ticker": "VTI", "type": "etf", "allocation": "60%", "rationale": "Broad US stock market exposure."},
            {"ticker": "BND", "type": "bond etf", "allocation": "40%", "rationale": "Diversified US investment-grade bonds."},
        ],
        "goal": goal or "Balanced growth",
        "estimated_return": "A plain 60/40 starter mix, not built for a goal. Past behavior does not guarantee future results.",
        "risk_profile": "moderate",
        "engine": "fallback",
    }


def generate(goal: str, user_id: Optional[str] = None, client: Any = None) -> dict:
    goal = (goal or "").strip()[:500]
    if not goal:
        return _fallback("")
    client = client or interpreter._client()
    resp = client.messages.create(
        model=os.getenv("MP_BASKET_MODEL", interpreter.DEFAULT_MODEL),
        max_tokens=1500,
        system=[{"type": "text", "text": SYSTEM, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": f"Goal: {goal}"}],
        extra_body={"output_config": {"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}}},
    )
    text = next((b.text for b in resp.content if getattr(b, "type", "") == "text"), "")
    data = json.loads(text)

    items = []
    for it in data.get("basket", [])[:6]:
        t = (it.get("ticker") or "").upper().strip()
        if not t:
            continue
        try:
            if market.asset_info(t) is None:
                continue  # not a tradable US listing
        except market.MarketDataError:
            pass  # market data unavailable: keep Claude's pick rather than fail
        items.append({**it, "ticker": t, "allocation_pct": max(0.0, float(it.get("allocation_pct") or 0))})
    if not items:
        # A generic 60/40 would ignore the goal; let the route say no basket could be built instead.
        raise ValueError("no valid holdings for this goal")

    # normalize to whole percents summing to 100
    total = sum(i["allocation_pct"] for i in items) or 1.0
    pcts = [round(i["allocation_pct"] * 100 / total) for i in items]
    pcts[pcts.index(max(pcts))] += 100 - sum(pcts)
    basket = [{"ticker": i["ticker"], "type": i["type"], "allocation": f"{p}%", "rationale": i["rationale"]}
              for i, p in zip(items, pcts) if p > 0]
    try:
        hist = mix_history([(b["ticker"], int(b["allocation"].rstrip("%"))) for b in basket])
    except Exception as e:  # history is extra: never lose the basket over it
        print(f"[basket] history failed: {e}", flush=True)
        hist = None
    return {
        "basket": basket,
        "history": hist,
        "goal": data.get("goal") or goal,
        "estimated_return": f"{data.get('historical_note', '').strip()} Past behavior does not guarantee future results.".strip(),
        "risk_profile": data.get("risk_profile", "moderate"),
        "engine": "v4",
    }


# ---- What this exact mix did: measured from real prices, not described by the model ----

BENCH = "SPY"
MIN_SESSIONS = 252  # under a year of shared prices says too little about ups and downs


def _closes(t: str) -> Optional[tuple[list[str], list[float]]]:
    try:
        d, c = market.daily_closes(t)
    except market.MarketDataError:
        return None
    return (d, c) if d and len(d) == len(c) else None


def _stats(dates: list[str], vals: list[float]) -> dict:
    """Yearly growth rate, total change, yearly swing (stdev of daily changes x sqrt 252) and the worst
    peak-to-trough drop of one value series."""
    years = (date.fromisoformat(dates[-1]) - date.fromisoformat(dates[0])).days / 365.25
    total = vals[-1] / vals[0] - 1
    rets = [vals[i] / vals[i - 1] - 1 for i in range(1, len(vals))]
    m = sum(rets) / len(rets)
    vol = math.sqrt(sum((r - m) ** 2 for r in rets) / (len(rets) - 1)) * math.sqrt(252)
    peak_i, worst, w_peak, w_low = 0, 0.0, 0, 0
    for i, v in enumerate(vals):
        if v >= vals[peak_i]:  # the last day at the high, so the drop is dated from where the slide began
            peak_i = i
        dd = v / vals[peak_i] - 1
        if dd < worst:
            worst, w_peak, w_low = dd, peak_i, i
    back = next((dates[i] for i in range(w_low + 1, len(vals)) if vals[i] >= vals[w_peak]), None) if worst < 0 else None
    return {
        "per_year_pct": round(((1 + total) ** (1 / years) - 1) * 100, 1) if years > 0 else None,
        "total_pct": round(total * 100, 1),
        "swing_pct": round(vol * 100, 1),
        "worst_drop_pct": round(worst * 100, 1),
        "worst_from": dates[w_peak] if worst < 0 else None,
        "worst_to": dates[w_low] if worst < 0 else None,
        "back_by": back,  # first close back at the old high, None when it hasn't got back yet
    }


def mix_history(weights: list[tuple[str, float]], bench: str = BENCH) -> Optional[dict]:
    """How this exact mix would have done over the shared price history (up to market.HISTORY_YEARS), beside the
    S&P 500 (SPY) over the same days. Daily closes adjusted for splits and dividends (dividends reinvested),
    rebalanced to the target weights on the first session of each month, no fees or taxes. On days a holding has
    no bar (thin IEX trading) its last close carries forward. None when prices can't be read for every holding;
    {"too_short": ticker, ...} when the shared history is under a year. Past behaviour only, never a forecast."""
    tw = sum(w for _, w in weights)
    if not weights or tw <= 0:
        return None
    w = [(t.upper(), x / tw) for t, x in weights if x > 0]
    tickers = list(dict.fromkeys([t for t, _ in w] + [bench]))
    with ThreadPoolExecutor(max_workers=min(4, len(tickers))) as ex:
        got = dict(zip(tickers, ex.map(_closes, tickers)))
    if any(v is None for v in got.values()):
        return None
    cal = got[bench][0]
    first = {t: got[t][0][0] for t, _ in w}
    start_t = max(first, key=lambda t: first[t])
    start = first[start_t]
    cal = [d for d in cal if d >= start]
    if len(cal) < MIN_SESSIONS:
        return {"too_short": start_t, "since": start, "sessions": len(cal)}

    def on_cal(t: str) -> list[float]:
        ds, cs = got[t]
        by = dict(zip(ds, cs))
        out, last = [], None
        for d in cal:
            last = by.get(d, last)
            out.append(last)
        return out

    px = {t: on_cal(t) for t, _ in w}
    if any(p[0] is None for p in px.values()):
        return None
    spy = on_cal(bench)
    vals, value, units = [], 1.0, {}
    for i, d in enumerate(cal):
        if i == 0 or d[:7] != cal[i - 1][:7]:  # first session of a month (and day one): back to target weights
            if i:
                value = sum(u * px[t][i] for t, u in units.items())
            units = {t: value * x / px[t][i] for t, x in w}
        value = sum(u * px[t][i] for t, u in units.items())
        vals.append(value)
    spy_vals = [p / spy[0] for p in spy]
    step = max(1, len(cal) // 260)  # about weekly over five years: enough for a phone chart
    idx = list(range(0, len(cal), step))
    if idx[-1] != len(cal) - 1:
        idx.append(len(cal) - 1)
    first_bench = got[bench][0][0]
    return {
        "start": cal[0],
        "end": cal[-1],
        "years": round((date.fromisoformat(cal[-1]) - date.fromisoformat(cal[0])).days / 365.25, 1),
        # the holding whose prices start latest, when it (not our data window) set the start date
        "limited_by": start_t if start > first_bench else None,
        "bench": bench,
        "mix": _stats(cal, vals),
        "sp500": _stats(cal, spy_vals),
        "points": [[cal[i], round(vals[i] * 10000), round(spy_vals[i] * 10000)] for i in idx],
        "rebalance": "monthly",
    }
