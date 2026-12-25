"""Run the API locally with NO network keys: fake Claude + synthetic prices for real tickers.

For walking signed-in screens (chat picks, options card, portfolio, My beliefs) on a laptop or in CI without
Anthropic/Alpaca keys. Prices are synthetic (deterministic random walks anchored near each stock's real level);
never point this at a real database.

    unset DATABASE_URL; MP_SQLITE_PATH=/tmp/mp_dev.db PYTHONPATH=./ python scripts/dev_offline_server.py
    cd frontend && VITE_API_BASE=http://127.0.0.1:8000 npx vite --port 5173
"""
import json
import math
import os
import random
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

if os.getenv("DATABASE_URL"):
    raise SystemExit("Refusing to run: DATABASE_URL is set. This server is for a throwaway SQLite only.")

from backend.v4 import interpreter, market  # noqa: E402

# Ticker -> (name, rough price level, yearly drift)
UNIVERSE = {
    "DAL": ("Delta Air Lines, Inc. Common Stock", 58.0, 0.10), "UAL": ("United Airlines Holdings, Inc.", 95.0, 0.12),
    "BKNG": ("Booking Holdings Inc. Common Stock", 5100.0, 0.15), "EXPE": ("Expedia Group, Inc.", 175.0, 0.08),
    "MAR": ("Marriott International", 260.0, 0.09), "ABNB": ("Airbnb, Inc.", 135.0, 0.02),
    "JETS": ("U.S. Global Jets ETF", 24.0, 0.05), "NVDA": ("NVIDIA Corporation Common Stock", 185.0, 0.35),
    "AMD": ("Advanced Micro Devices, Inc.", 240.0, 0.2), "AVGO": ("Broadcom Inc.", 340.0, 0.3),
    "SMH": ("VanEck Semiconductor ETF", 320.0, 0.25), "CMG": ("Chipotle Mexican Grill, Inc.", 38.0, -0.05),
    "DRI": ("Darden Restaurants, Inc.", 185.0, 0.0), "EAT": ("Brinker International, Inc.", 140.0, 0.1),
    "SPY": ("SPDR S&P 500 ETF Trust", 680.0, 0.1),
}
# Rough betas to SPY used to build the synthetic prices (SPY is the market itself).
BETAS = {"NVDA": 2.0, "AMD": 1.9, "AVGO": 1.6, "SMH": 1.5, "DAL": 1.3, "UAL": 1.5, "BKNG": 1.1, "EXPE": 1.2,
         "MAR": 1.0, "ABNB": 1.2, "JETS": 1.2, "CMG": 0.9, "DRI": 0.7, "EAT": 1.0}
TOPICS = {
    "travel": ["DAL", "BKNG", "UAL", "EXPE", "MAR", "JETS"],
    "chip": ["NVDA", "AMD", "AVGO", "SMH"], "ai": ["NVDA", "AVGO", "AMD", "SMH"],
    "restaurant": ["CMG", "DRI", "EAT"],
}


def _series(sym: str):
    name, level, drift = UNIVERSE[sym]
    rnd = random.Random(sym)
    end = market.today()
    d = end - timedelta(days=365 * 5)
    days = [d + timedelta(days=i) for i in range((end - d).days + 1)]
    days = [x for x in days if market._is_session(x)]  # no bar on weekends or NYSE holidays, like the real feed
    # Each stock = its beta x SPY's daily shock + its own noise, so betas measured from these prices look real
    # (Portfolio's risk-allowed view, Moving now's "vs S&P at beta"). SPY itself is the market shock.
    mkt = random.Random("SPY-market")
    beta = BETAS.get(sym, 1.0)
    path, p = [], 1.0
    for _ in days:
        m = mkt.gauss(0, 0.010)
        own = 0.0 if sym == "SPY" else rnd.gauss(0, 0.015)
        p *= math.exp(drift / 252 + (m if sym == "SPY" else beta * m) + own)
        path.append(p)
    scale = level / path[-1]
    return [x.isoformat() for x in days], [round(v * scale, 2) for v in path]


_cache = {}


def daily_closes(sym):
    sym = sym.upper()
    if sym not in UNIVERSE:
        raise market.MarketDataError(f"no data for {sym} (offline dev universe)")
    if sym not in _cache:
        _cache[sym] = _series(sym)
    return _cache[sym]


market.daily_closes = daily_closes
market.daily_volumes = lambda s: [1_000_000.0] * len(daily_closes(s)[0])
market.latest_price = lambda s: daily_closes(s)[1][-1]
market.asset_info = lambda s: ({"symbol": s.upper(), "name": UNIVERSE[s.upper()][0], "tradable": True, "fractionable": True,
                                "is_etf": market._looks_like_etf(UNIVERSE[s.upper()][0])} if s.upper() in UNIVERSE else None)
market.option_iv = lambda *a, **k: None
# MP_DEV_IV=1 lists a synthetic implied vol per strike (a gentle put skew around each stock's 60-day vol), so idea cards
# and practice options price per strike and Portfolio marks read "today's implied vols"; MP_DEV_IV_SHIFT (e.g. 0.04)
# moves every strike's vol by that much, to walk a change in volatility on an open trade (restart with a new shift).
if os.getenv("MP_DEV_IV") == "1":
    def _dev_iv_row(u, kind, k, e):
        u = u.upper()
        if u not in UNIVERSE:
            return None
        spot = daily_closes(u)[1][-1]
        base = 0.18 + 0.12 * BETAS.get(u, 1.0) / 2.0
        return (e, float(k), round(max(0.06, base - 0.25 * (k / spot - 1.0) + float(os.getenv("MP_DEV_IV_SHIFT", "0"))), 4))
    market.option_iv_row = _dev_iv_row
    market.option_iv = lambda u, kind, k, e: (_dev_iv_row(u, kind, k, e) or (None, None, None))[2]
market.headlines = lambda limit=6: []
# MP_DEV_MARKET_OPEN=1 pretends the market is open (to walk fills and sells on a weekend or at night).
market.clock = (lambda: {**market._fallback_clock(), "is_open": True}) if os.getenv("MP_DEV_MARKET_OPEN") == "1" \
    else (lambda: market._fallback_clock())


def session_close_on(sym, d):
    """Offline stand-in for the expiration-day close (so expired practice options settle instead of waiting forever)."""
    if d >= market.today():
        return None
    days, closes = daily_closes(sym)
    got = [(x, c) for x, c in zip(days, closes) if x <= d.isoformat()]
    return got[-1] if got else None


market.session_close_on = session_close_on


def session_open_after(sym, after):
    """Offline stand-in for the next session's open (fills queued practice orders; the synthetic series has no opens,
    so the open is the prior day's close). Backdate an order's created_at to fill it on an earlier day."""
    days, closes = daily_closes(sym)
    now = datetime.now(timezone.utc)
    for i, d in enumerate(days):
        t = market._session_open_dt(d)
        if after <= t <= now:
            return d, closes[i - 1] if i else closes[i]
    return None


market.session_open_after = session_open_after


def _bs(spot, k, years, vol, kind, r=0.038):
    if years <= 0:
        return max(0.0, (spot - k) if kind == "call" else (k - spot))
    nd = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))  # noqa: E731
    d1 = (math.log(spot / k) + (r + vol * vol / 2) * years) / (vol * math.sqrt(years))
    d2 = d1 - vol * math.sqrt(years)
    c = spot * nd(d1) - k * math.exp(-r * years) * nd(d2)
    return c if kind == "call" else c - spot + k * math.exp(-r * years)


# NYSE full-day holidays through 2027 (Juneteenth 2027 falls on a Saturday, so Fri Jun 18 is off and June's
# monthly options expire Thu Jun 17, as the card says).
_HOLIDAYS = {date(2026, 12, 25), date(2027, 1, 1), date(2027, 1, 18), date(2027, 2, 15), date(2027, 3, 26),
             date(2027, 5, 31), date(2027, 6, 18), date(2027, 7, 5), date(2027, 9, 6), date(2027, 11, 25),
             date(2027, 12, 24)}


def _listed_day(sym, d):
    if d.weekday() > 4 or d in _HOLIDAYS:
        return False
    if sym in ("SPY", "QQQ"):
        return True
    return d.weekday() in (0, 2, 4) or (d.weekday() == 3 and d + timedelta(days=1) in _HOLIDAYS)


def option_chain_near(sym, strike, expiration, days=21, band=0.15):
    """Offline stand-in: expirations like the live feed (SPY/QQQ every weekday, other stocks Mon/Wed/Fri, the
    Thursday before a Friday holiday), Black-Scholes quotes at a flat 35% vol, 1-cent-wide markets
    on either side of a 2% spread. Lets Close Call and the options card be walked without a quote feed."""
    sym = sym.upper()
    if sym not in UNIVERSE:
        return []
    spot, t0 = market.latest_price(sym), market.today()
    step = 1.0 if spot < 25 else 2.5 if spot < 200 else 5.0 if spot < 500 else 10.0
    lo, hi = max(t0 + timedelta(days=1), expiration - timedelta(days=days)), expiration + timedelta(days=days)
    out, d = [], lo
    while d <= hi:
        if _listed_day(sym, d):
            years = (d - t0).days / 365.0
            k = math.ceil(strike * (1 - band) / step) * step
            while k <= strike * (1 + band):
                for kind in ("call", "put"):
                    mid = max(0.01, _bs(spot, k, years, 0.35, kind))
                    occ = f"{sym}{d:%y%m%d}{'C' if kind == 'call' else 'P'}{int(round(k * 1000)):08d}"
                    out.append({"symbol": occ, "type": kind, "strike": k, "expiration": d,
                                "bid": round(mid * 0.99, 2), "ask": round(mid * 1.01 + 0.01, 2), "iv": 0.35})
                k += step
        d += timedelta(days=1)
    return out


def option_quote(occ):
    o = market.parse_occ(occ)
    if not o:
        return None
    row = next((r for r in option_chain_near(o["underlying"], o["strike"], o["expiration"], days=0, band=0.0001)
                if r["symbol"] == occ.upper()), None)
    return row and {"bid": row["bid"], "ask": row["ask"], "mid": round((row["bid"] + row["ask"]) / 2, 4), "t": None}


# Quarterly cash dividends ($ a share) for a few names, ex-dates every 91 days back from about a month ago.
DIVIDENDS = {"DAL": 0.15, "DRI": 1.50, "AVGO": 0.65, "NVDA": 0.01, "MAR": 0.67, "SPY": 1.75}


def cash_dividends(sym):
    rate = DIVIDENDS.get(sym.upper())
    if not rate:
        return []
    last = market.today() - timedelta(days=30)
    return [{"ex_date": last - timedelta(days=91 * i), "rate": rate, "special": False} for i in range(4, -1, -1)]


def stock_splits(sym):
    """None by default. MP_DEV_SPLITS="AVGO:2,DAL:0.5" gives each a split 10 days ago (the synthetic prices don't move
    for it, so only the share count and cost per share change on screen). Needs ALPACA_API_KEY set to anything for the
    practice account to look splits (and dividends) up. Add MP_DEV_SPLIT_PRICES=1 to put the live price on the new scale,
    MP_DEV_SPLIT_AHEAD_DAYS=1 to date the split tomorrow instead (orders waiting for the open show how it changes them)."""
    for part in os.getenv("MP_DEV_SPLITS", "").split(","):
        tk, _, r = part.partition(":")
        if tk.strip().upper() == sym.upper() and r:
            ahead = int(os.getenv("MP_DEV_SPLIT_AHEAD_DAYS", "-10"))   # 1 = tomorrow: walk orders waiting for the open
            return [{"ex_date": market.today() + timedelta(days=ahead), "ratio": float(r)}]
    return []


market.stock_splits = stock_splits


def _dev_split_ratio(sym):
    """With MP_DEV_SPLIT_PRICES=1, the live price of a stock in MP_DEV_SPLITS is on the post-split scale (divided by
    the ratio), like a real live price after the ex-date, so practice positions opened before it can be checked."""
    if os.getenv("MP_DEV_SPLIT_PRICES") != "1":
        return 1.0
    got = stock_splits(sym)
    return float(got[0]["ratio"]) if got else 1.0


market.latest_price = lambda s: round(daily_closes(s)[1][-1] / _dev_split_ratio(s), 2)
market.option_chain_near = option_chain_near
market.option_quote = option_quote
market.cash_dividends = cash_dividends


class FakeClaude:
    def __init__(self):
        self.messages = self

    def create(self, **kw):
        import re
        m = re.search(r"Belief: ([^\n\\]*)", json.dumps(kw.get("messages", "")))
        msg = (m.group(1) if m else "").lower()  # just the user's belief
        if "historical_note" in json.dumps(kw.get("extra_body", {})):  # Basket builder
            out = {"basket": [{"ticker": "SPY", "type": "etf", "allocation_pct": 50, "rationale": "Broad US stocks."},
                              {"ticker": "SMH", "type": "etf", "allocation_pct": 30, "rationale": "Chip makers."},
                              {"ticker": "NVDA", "type": "stock", "allocation_pct": 20, "rationale": "AI chips."}],
                   "goal": "Growth with a tilt to chips", "risk_profile": "aggressive",
                   "historical_note": "Moves mostly with chip stocks."}
        elif "beliefs" in json.dumps(kw.get("extra_body", {})):
            out = {"beliefs": ["people will travel more next summer"]}
        else:
            key = next((k for k in TOPICS if k in msg), "travel")
            bear = any(w in msg for w in ("less", "fall", "drop", "crash", "cut back", "weak"))
            d = "bearish" if bear else "bullish"
            if any(w in msg for w in ("big move", "either way", "volatil")):
                d = "volatile"
            elif any(w in msg for w in ("sideways", "flat", "range")):
                d = "neutral"
            out = {
                "is_market_belief": True, "note": "", "summary": f"Demand linked to {key} {'weakens' if bear else 'grows'}." if d in ("bullish", "bearish") else f"{key} stocks {'make a big move either way' if d == 'volatile' else 'stay in a range'}.",
                "direction": d, "horizon_days": 120, "conviction": "medium", "themes": [key, "consumer spending"],
                "causal_chain": f"{key} demand {'falls' if bear else 'rises'} -> these companies' sales move with it.",
                "candidates": [{"ticker": t, "name": UNIVERSE[t][0], "exposure": "direct" if i < 2 else "beneficiary",
                                "direction": d, "rationale": f"Sales tied closely to {key}.", "score": 0.9 - i * 0.08}
                               for i, t in enumerate(TOPICS[key])],
            }
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=json.dumps(out))],
                               usage=SimpleNamespace(input_tokens=1, output_tokens=1, cache_read_input_tokens=0,
                                                     cache_creation_input_tokens=0), stop_reason="end_turn")


interpreter._client = lambda: FakeClaude()

if __name__ == "__main__":
    import uvicorn
    from backend.app import app
    uvicorn.run(app, host="127.0.0.1", port=int(os.getenv("PORT", "8000")))
