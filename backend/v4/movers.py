"""
"Moving now": today's market headlines, each turned into a plain-English hunch and the companies it moves.

One Claude call turns the latest batch of headlines into hunches. The result is shared by everyone and stored
in kv_cache, so it costs a few dozen calls a day no matter how many people open the page. Without Claude
(no key, error, or budget), the feed still works: the headline itself is the hunch and the article's tagged
tickers are the companies.
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import re
import threading
import time
from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional

from . import db, market
from .names import ALIASES, NAMESAKES, same_company

log = logging.getLogger(__name__)

TTL = int(os.getenv("MP_MOVERS_TTL_SECONDS", "1800"))  # refresh at most every 30 minutes
MODEL = os.getenv("MP_MOVERS_MODEL", "claude-haiku-5-5")
KEY = "movers:v2"  # v2 (2026-11-18): v1 held cards whose hunch belonged to a neighbouring headline
MAX_ITEMS = 8
_lock = threading.Lock()
_TICKER = re.compile(r"^[A-Z][A-Z.]{0,5}$")

SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["items"],
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["n", "starts", "keep", "hunch", "why", "companies"],
                "properties": {
                    "n": {"type": "integer"},
                    "starts": {"type": "string"},
                    "keep": {"type": "boolean"},
                    "hunch": {"type": "string"},
                    "why": {"type": "string"},
                    "companies": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "additionalProperties": False,
                            "required": ["ticker", "name", "direction", "why"],
                            "properties": {
                                "ticker": {"type": "string"},
                                "name": {"type": "string"},
                                "direction": {"type": "string", "enum": ["up", "down"]},
                                "why": {"type": "string"},
                            },
                        },
                    },
                },
            },
        }
    },
}

PROMPT = """You turn market news into hunches a regular person could believe or doubt.

For each numbered headline:
- n: its number; starts: its first 5 words, copied exactly (this is how your answer is matched to the headline).
- keep: false for routine noise: analyst rating or price-target changes ("maintains", "raises price target", "upgrades"),
  a single small company's earnings numbers beat/miss, dividend or buyback notices, price moves with no reason, ads,
  listicles, or anything too vague. keep: true for news about the wider world that touches several companies:
  demand shifts, prices of commodities, policy and rates, new technology, consumer habits, big company moves that
  ripple to suppliers and rivals. Keep at most 8, the most interesting first.
  Always keep: false when the news itself is people killed, hurt, missing or trapped (an accident, disaster, attack or
  shooting), whatever it could do to prices: the app never asks anyone to invest in a tragedy.
- hunch: what someone would believe if they took this news seriously, as a plain sentence under 14 words,
  written as a forward-looking belief ("Weight-loss drugs will keep cutting snack sales"). No tickers, no jargon.
- why: one short sentence on why it matters for companies.
- companies: 2 to 4 US-listed stocks or ETFs it most directly moves, with direction "up" or "down" if the hunch
  is right and a 6-10 word reason that says how the hunch helps ("up") or hurts ("down") that company; the reason
  must agree with the direction (never "up" with a reason about pressure on it). Prefer the tagged tickers when they fit. Only real, currently listed tickers.
  Tags can be foreign tickers that belong to a different US company (Centrica's London ticker CNA is CNA Financial,
  an insurer, in the US): use a ticker only if it is the US listing of that very company; leave out companies with
  no US listing (BYD the carmaker is not BYD in the US, which is Boyd Gaming). Barrick's US ticker is B; GOLD is
  Gold.com, a precious-metals dealer, not a miner. name: the company's own name, so the
  app can check the ticker is that company. Only companies this news really moves: never list one just to fill a slot.

Return every headline once, by its number."""


def _today_change(price: float, prev: float, snap: dict) -> Optional[float]:
    """Today's move, or None when it can't be trusted: the comparison close must be the session right before
    today's bar (a stale "previous" bar on the free feed would turn a week's move into "today"), and a move past
    40% is treated as a data error rather than shown."""
    if not (prev > 0):
        return None
    try:
        d_today = str((snap.get("dailyBar") or {}).get("t") or "")[:10]
        d_prev = str((snap.get("prevDailyBar") or {}).get("t") or "")[:10]
        if d_today and d_prev:
            gap = (date.fromisoformat(d_today) - date.fromisoformat(d_prev)).days
            if gap <= 0 or gap > 4:  # weekends and one-day holidays are fine; anything longer is stale
                return None
    except ValueError:
        return None
    ch = price / prev - 1
    return round(ch, 4) if abs(ch) <= 0.40 else None


def _snapshots(symbols: list[str]) -> dict[str, dict]:
    """{sym: {"price", "change", "change_day"}}: change is the latest session's move vs the close before it
    (fraction); change_day is that session's date (YYYY-MM-DD).

    Outside regular hours, price and change come from that session's 4 pm close (dailyBar), not the latest trade: with
    23-hour trading the latest trade can be an after-hours, overnight or next-morning pre-market print (live Fri
    2026-12-11 4:20 PM ET: AMZN read +1.0% then +1.2% "today" minutes after the close), which would mix a later
    session into the day's move, and a story that came out after the close would sit next to "before this news" while
    part of the move came after it. In regular hours (or when the clock can't be read) the latest trade, as before."""
    if not symbols:
        return {}
    try:
        regular = market.is_open()
    except Exception:
        regular = True
    try:
        r = market._session.get(f"{market._data_base()}/v2/stocks/snapshots", headers=market._headers(),
                                params={"symbols": ",".join(symbols), "feed": os.getenv("ALPACA_DATA_FEED", "iex")},
                                timeout=8)
        r.raise_for_status()
        raw = r.json() or {}
    except Exception:
        return {}
    out = {}
    for sym, s in raw.items():
        try:
            bar_c = (s.get("dailyBar") or {}).get("c")
            last = (s.get("latestTrade") or {}).get("p")
            price = float((last if regular else bar_c) or last or bar_c or 0)
            prev = float((s.get("prevDailyBar") or {}).get("c") or 0)
            if price > 0:
                ch = _today_change(price, prev, s)
                out[sym] = {"price": round(price, 2), "change": ch,
                            # the session the move belongs to, so a weekend screen says "Fri", not "today"
                            "change_day": (str((s.get("dailyBar") or {}).get("t") or "")[:10] or None) if ch is not None else None}
        except (TypeError, ValueError):
            continue
    return out


_last_error = {"v": ""}


def _ask_claude(news: list[dict], client: Any = None) -> Optional[dict[int, dict]]:
    if not client and not os.getenv("ANTHROPIC_API_KEY"):
        _last_error["v"] = "no Claude key"
        return None
    try:
        from .interpreter import _client
        client = client or _client()
        lines = [f"{i}. {n['headline']}" + (f"  [tagged: {', '.join(n['symbols'])}]" if n.get("symbols") else "")
                 for i, n in enumerate(news)]
        resp = client.messages.create(
            model=MODEL, max_tokens=12000, system=PROMPT,  # 30 headlines of JSON overflowed 5000 (cut-off reply)
            messages=[{"role": "user", "content": "\n".join(lines)}],
            extra_body={"output_config": {"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}}},
        )
        text = next((b.text for b in resp.content if getattr(b, "type", "") == "text"), "")
        data = json.loads(text)
        out = _align([it for it in data.get("items", []) if isinstance(it, dict) and "n" in it], news)
        _last_error["v"] = "" if out else "Claude returned no items"
        return out or None
    except Exception as e:  # the feed must never break because of this
        log.warning("movers: Claude step failed: %s", e)
        _last_error["v"] = f"Claude: {type(e).__name__}: {str(e)[:160]}"
        return None


def _words(s: Any) -> list[str]:
    return re.findall(r"[a-z0-9]+", str(s or "").lower())


def _align(raw: list[dict], news: list[dict]) -> dict[int, dict]:
    """{headline index: Claude's answer}. Each answer echoes the start of its headline ("starts") and is filed under
    the headline it names, not just under its number: live 2026-11-18 4 AM ET, four cards in a row carried the
    neighbouring headline's hunch ("Sulnox Group PLC Secures New Canadian Patent" -> "Oil majors will keep
    struggling to buy assets in Egypt's gas fields"). An answer whose "starts" matches no headline is dropped.
    Answers without "starts" fall back to their number (with the old numbered-from-1 fix)."""
    heads = [_words(n.get("headline")) for n in news]
    out: dict[int, dict] = {}
    plain = [it for it in raw if not _words(it.get("starts"))]
    for it in raw:
        s = _words(it.get("starts"))
        if not s:
            continue
        k = min(3, len(s))
        try:
            hint = int(it["n"])
        except (TypeError, ValueError):
            hint = -9
        order = [hint, hint - 1, hint + 1] + list(range(len(news)))
        i = next((i for i in order if 0 <= i < len(news) and i not in out and heads[i][:k] == s[:k]), None)
        if i is None:
            log.warning("movers: answer %r matches no headline, dropped", it.get("starts"))
            continue
        out[i] = it
    if plain:
        by_n = {}
        for it in plain:
            try:
                by_n[int(it["n"])] = it
            except (TypeError, ValueError):
                continue
        if by_n and min(by_n) == 1 and 0 not in by_n:  # numbered from 1 instead of 0
            by_n = {k - 1: v for k, v in by_n.items()}
        for k, v in by_n.items():
            out.setdefault(k, v)
    return out


# A reason that says the story doesn't move the company. Live Dec 3, 2026: a BYD story listed NVDA as "story hurts"
# with the reason "Not directly affected; omit" (Claude meant to leave it out but returned it anyway).
_UNMOVED = re.compile(r"\b(omit|not (directly |really |materially )?(affected|impacted|relevant|related)|"
                      r"unaffected|unrelated(?= to\b|\s*[;.,]|\s*$)|no (direct |clear |real )?(impact|effect|link|exposure)|n/a)\b", re.I)


def _fits_story(c: dict, item: dict) -> bool:
    """False for a company the story shouldn't show: a reason saying it isn't moved, or a ticker whose letters are a
    different company's name (BYD in the headline is the carmaker; the US ticker BYD is Boyd Gaming). Cheap (no
    lookups), so it also cleans stories stored before these checks when they are read."""
    if _UNMOVED.search(str(c.get("why") or "")):
        return False
    us_name = NAMESAKES.get(str(c.get("ticker") or "").upper())
    if us_name:
        text = f"{item.get('headline') or ''} {item.get('summary') or ''}".lower()
        return re.search(rf"(?<![a-z0-9]){re.escape(us_name)}(?![a-z0-9])", text) is not None
    return True


# News that is itself people dying. Live Dec 19, 2026: the first "Moving now" card was "Fatal Mine Explosion at Eastern
# Coalfields" (at least 50 dead, rescue under way) with BTU and HCC as "story helps" over an "Invest in this" button,
# and its 30s story opened on "At least 50 dead" in giant type. The prompt now tells Claude to leave these out; this
# catches the ones it keeps, and the ones already stored. Kept narrow: a drug that cuts deaths, traffic-safety
# statistics, yearly death counts and a "killed" deal are ordinary news.
_N = r"(?:\d[\d,]*|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|dozens|scores|hundreds|thousands|several|many)"
_PEOPLE = (r"(?:people|persons?|workers?|miners?|passengers?|civilians?|soldiers?|troops|children|residents?|employees?|"
           r"crew(?: members?)?|pilots?|drivers?|students?|police|officers?|women|men|protesters|tourists|villagers|"
           r"firefighters?|sailors?|pedestrians?|cyclists?|contractors?|staff)")
_TRAGEDY = re.compile(
    rf"\b(?:fatal|deadly)\s+(?:[\w'-]+\s+){{0,2}}?(?:explosions?|blasts?|crash|crashes|collisions?|shootings?|attacks?|"
    rf"fires?|wildfires?|collapse|accidents?|incidents?|derailments?|earthquakes?|floods?|flooding|storms?|hurricanes?|"
    rf"landslides?|strikes?|stampede)\b"
    rf"|\b{_N}\s+(?:[\w'-]+\s+){{0,2}}?(?:dead|killed|fatalities|deaths|casualties)\b"
    rf"|\b(?:kill(?:s|ed|ing)?|claim(?:s|ed|ing)? the lives of)\s+(?:(?:at least|more than|about|nearly|over|up to)\s+)?"
    rf"(?:{_N}\s+(?:[\w'-]+\s+)?{_PEOPLE}\b|{_PEOPLE}\b|{_N}(?=\s+(?:in|at|near|after|and|as|when)\b|\s*[.,;]|\s*$))"
    rf"|\b{_PEOPLE}\s+(?:(?:was|were|are|is|have been|has been|feared)\s+)?(?:killed|dead|died)\b"
    rf"|\bdeath toll\b|\bmass shooting\b|\blost their lives\b|\btrapped (?:workers|miners|people|passengers)\b", re.I)
_TRAGEDY_STAT = re.compile(  # what comes before a match that makes it safety or medical news, not an event
    r"\b(?:reduc\w*|cut(?:s|ting)?|lower\w*|fewer|prevent\w*|avoid\w*|avert\w*|declin\w*|drop(?:s|ped)?|decreas\w*|"
    r"risk of|save[sd]?|without)\b(?:\W+[\w'%-]+){0,4}\W*$", re.I)
_PER_YEAR = re.compile(r"^(?:\W+[\w'-]+){0,6}?\W+(?:(?:a|per|each|every) year|annually|yearly)\b", re.I)


def is_tragedy(item: dict) -> bool:
    """True when the story is people killed (see _TRAGEDY): never shown as something to invest in. Headline and summary
    are read apart, so a word at the end of one can't pair with the start of the other."""
    for k in ("headline", "summary"):
        text = str(item.get(k) or "")
        for m in _TRAGEDY.finditer(text):
            if not _TRAGEDY_STAT.search(text[: m.start()]) and not _PER_YEAR.match(text[m.end():]):
                return True
    return False


def _shown(items: list[dict]) -> list[dict]:
    """Stories with only the companies that fit them; a story left with none is dropped, and so is a tragedy."""
    out = []
    for it in items or []:
        if is_tragedy(it):
            continue
        cos = [c for c in it.get("companies") or [] if _fits_story(c, it)]
        if cos:
            out.append(dict(it, companies=cos))
    return out


def _clean_companies(raw: Any, tagged: list[str], cap: int = 4) -> list[dict]:
    out, seen = [], set()
    for c in raw if isinstance(raw, list) else []:
        if not isinstance(c, dict):
            continue
        t = str(c.get("ticker") or "").upper().strip().lstrip("$")
        if not _TICKER.match(t) or t in seen:
            continue
        d = "down" if str(c.get("direction")).lower() == "down" else "up"
        why = _clip(c.get("why"), 110)  # whole words: [:90] cut "Sociedad Quimica's s"
        if _UNMOVED.search(why):
            continue
        out.append({"ticker": t, "name": str(c.get("name") or "").strip()[:80], "direction": d, "why": why})
        seen.add(t)
        if len(out) == cap:
            break
    if not out:
        out = [{"ticker": t, "direction": None, "why": ""} for t in tagged[:3] if _TICKER.match(t)]
    return out


def _items(news: list[dict], ai: Optional[dict]) -> list[dict]:
    items = []
    for i, n in enumerate(news):
        a = (ai or {}).get(i)
        if (ai is not None and (not a or not a.get("keep"))) or is_tragedy(n):
            continue
        hunch = str((a or {}).get("hunch") or "").strip()[:140] or n["headline"]
        items.append({
            "headline": n["headline"], "source": n.get("source") or "", "url": n.get("url") or "",
            "created_at": n.get("created_at") or "", "summary": n.get("summary") or "",
            "hunch": hunch, "why": str((a or {}).get("why") or "").strip()[:200],
            "companies": _clean_companies((a or {}).get("companies"), n.get("symbols") or []),
            "_tags": [str(t).upper() for t in n.get("symbols") or []],
        })
        if len(items) == MAX_ITEMS:
            break
    return items


_NAME_FILLER = {"the", "inc", "incorporated", "corp", "corporation", "co", "company", "class", "common", "stock",
                "shares", "ordinary", "plc", "ltd", "limited", "holdings", "holding", "group", "sa", "nv", "ag", "adr",
                "american", "depositary", "sponsored", "new"}


def _names_company(info: dict, ticker: str, item: dict) -> bool:
    """True when the story mentions the company: its ticker as a word, or the first real word of its name."""
    name = str(info.get("name") or "")
    if not name:
        return True  # nothing to check against
    text = f"{item.get('headline') or ''} {item.get('summary') or ''}"
    if re.search(rf"(?<![A-Za-z]){re.escape(ticker)}(?![A-Za-z])", text):
        return True
    words = [w for w in re.findall(r"[a-z0-9&']+", name.lower()) if w not in _NAME_FILLER]
    if words and re.search(rf"(?<![a-z0-9]){re.escape(words[0])}(?![a-z0-9])", text.lower()):
        return True
    # the everyday name of a company whose official name differs: "Lawsuit Against Google" names GOOG (Alphabet);
    # without this the subject of the story was dropped from its own card (Nov 24, 2026: only META was left)
    alias = ALIASES.get(ticker.upper())
    return bool(alias) and re.search(rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])", text.lower()) is not None


def build(client: Any = None) -> dict:
    _last_error["v"] = ""
    news = [n for n in market.headlines(50) if n.get("headline")][:30]
    ai = _ask_claude(news, client) if news else None
    items = _items(news, ai)
    if ai is not None and not items:  # Claude kept nothing: fall back to the headlines themselves
        ai, items = None, _items(news, None)
    # drop tickers that aren't tradable US stocks (cheap: asset_info is cached per process)
    for it in items:
        ok = []
        for c in it["companies"]:
            try:
                info = market.asset_info(c["ticker"])
                # a news-source tag must name the company in the story, whether Claude picked it or not: tags are
                # often foreign tickers that are a different US company (Dr. Martens "DOCS" is Doximity here; on
                # 2026-11-15 Claude kept Centrica's London tag "CNA", which is CNA Financial, an insurer, in the US)
                tagged = not c.get("direction") or c["ticker"] in it.get("_tags", [])
                # the company Claude meant must be the one trading under that ticker (BYD the carmaker vs Boyd Gaming)
                if (info and (not tagged or _names_company(info, c["ticker"], it))
                        and same_company(c.get("name") or "", info.get("name") or "", c["ticker"])
                        and _fits_story(c, it)):
                    ok.append(dict(c, fund=market.is_fund_info(info)))  # stored, so the label survives a restart
            except Exception:
                ok.append(c)  # lookup down: keep it rather than empty the card
        it["companies"] = [{k: v for k, v in c.items() if k != "name"} for c in ok]
        it.pop("_tags", None)
    items = [it for it in items if it["companies"]]
    diag = {"headlines": len(news), "error": _last_error["v"] or ((market.news_error["v"] or "no headlines from the news source") if not news else "")}
    return {"items": items, "built_at": datetime.now(timezone.utc).isoformat(), "ai": ai is not None, "diag": diag}


def _stored() -> Optional[dict]:
    row = db.query_one("SELECT v FROM kv_cache WHERE k = ?", (KEY,))
    if not row:
        return None
    try:
        return json.loads(row["v"])
    except Exception:
        return None


KEEP_CURATED = int(os.getenv("MP_MOVERS_KEEP_CURATED_SECONDS", str(3 * 86400)))  # quiet weekend news
CARRY_HOURS = float(os.getenv("MP_MOVERS_CARRY_HOURS", "24"))


def _news_age_hours(item: dict) -> Optional[float]:
    try:
        t = datetime.fromisoformat(str(item.get("created_at") or "").replace("Z", "+00:00"))
        if t.tzinfo is None:
            t = t.replace(tzinfo=timezone.utc)
        return (datetime.now(timezone.utc) - t).total_seconds() / 3600
    except ValueError:
        return None


def _carry(fresh: list[dict], old: list[dict]) -> list[dict]:
    """Each rebuild reads only the latest 30 headlines, so a quiet half hour of press releases left "Moving now"
    with one story (live 2026-11-17 10:24 AM ET: one Temu story, though the feed before it had more). Stories
    Claude already picked stay until they are CARRY_HOURS old, after the new ones; each card shows its own age."""
    out = list(fresh)
    seen = {it.get("headline") for it in out}
    for it in old or []:
        if len(out) >= MAX_ITEMS:
            break
        age = _news_age_hours(it)
        if it.get("headline") in seen or age is None or age > CARRY_HOURS or not it.get("companies") or is_tragedy(it):
            continue
        # prices are re-read on every request; keep only what the story itself says
        out.append(dict(it, companies=[{k: c.get(k) for k in ("ticker", "direction", "why", "fund") if k in c}
                                       for c in it["companies"]]))
        seen.add(it.get("headline"))
    _warm(out)
    return out


def _warm(items: Any) -> None:
    """Fill the asset cache is_fund reads for every ticker on the stored cards. Runs only on a rebuild (at most every
    TTL), never while serving; asset_info is cached per process, so after a restart each ticker is looked up once.
    Live Dec 4 2026: after the 08:11 UTC restart the rebuilds kept the 07:36 curated feed (Claude found nothing new),
    which skipped the lookups, so QQQ read "stock +0.9%" again."""
    for it in items or []:
        for c in it.get("companies") or []:
            try:
                market.asset_info(c["ticker"])
            except Exception:
                pass
    refresh_betas([c.get("ticker") for it in items or [] for c in it.get("companies") or []])


ARCHIVE_KEY = "movers:archive"
ARCHIVE_DAYS = float(os.getenv("MP_MOVERS_ARCHIVE_DAYS", "7"))
ARCHIVE_MAX = 150  # ~11 picked stories a rebuild at most every 30 min; a week of distinct ones stays well under this


def archived() -> list[dict]:
    """Stories Claude picked for "Moving now" over the last ARCHIVE_DAYS, newest first (what News search reads)."""
    row = db.query_one("SELECT v FROM kv_cache WHERE k = ?", (ARCHIVE_KEY,))
    try:
        return _shown(list(json.loads(row["v"]))) if row else []
    except Exception:
        return []


_DOUBT = "i don't think "
_MODAL_WORD = re.compile(r"\b(may|might|could)\b")  # same as seeder._MODAL / text.js oppositeOf


def _hunch_key(s: str) -> str:
    return re.sub(r"\s+", " ", _MODAL_WORD.sub("will", str(s or "").strip().rstrip(".").lower()))


def story_against(text: str) -> set:
    """(ticker, direction) bets that would contradict the "Moving now" card a belief came from. "See how to invest in
    this" sends the card's hunch to the idea engine alone, without the story, so the engine can't tell who is on which
    side of it: live Dec 4, "U.S. Senators Urge DOJ Review of DoorDash-Instacart Merger" said DASH ▼ story hurts, and
    its hunch "A tougher antitrust review could stall grocery delivery consolidation for months" came back with DASH
    bullish. A name the card says the story helps is never played to fall, and the other way round; on "See the other
    side" ("I don't think <hunch>") the card's own direction is the contradiction. Empty when the text is no card's."""
    want = _hunch_key(text)
    doubt = want.startswith(_DOUBT)
    if doubt:
        want = want[len(_DOUBT):]
    if not want:
        return set()
    cur = _stored() or {}
    for it in _shown(list(cur.get("items") or [])) + archived():
        if _hunch_key(it.get("hunch")) != want:
            continue
        flip = {"up": "bullish", "down": "bearish"} if doubt else {"up": "bearish", "down": "bullish"}
        return {(str(c["ticker"]).upper(), flip[c.get("direction")]) for c in it.get("companies") or []
                if c.get("ticker") and c.get("direction") in flip}
    return set()


def card_against(belief: str) -> dict:
    """engine.process_belief kwargs for a user's belief: a belief sent from a "Moving now" card never bets against that
    card's own read of its companies. {} when it isn't a card's (or the lookup fails: the engine works without it)."""
    try:
        bad = story_against(belief)
    except Exception as e:
        log.warning("movers: story_against failed: %s", e)
        bad = set()
    return {"against": bad} if bad else {}


def _archive(items: list[dict]) -> None:
    """Keep each curated story (only what the story says; prices are re-read when shown) for News search."""
    try:
        old = archived()
        seen, out = set(), []
        for it in list(items) + old:
            h = it.get("headline")
            age = _news_age_hours(it)
            if not h or h in seen or not it.get("companies") or age is None or age > ARCHIVE_DAYS * 24:
                continue
            seen.add(h)
            out.append({k: it.get(k) or "" for k in ("headline", "source", "url", "created_at", "summary", "hunch", "why")}
                       | {"companies": [{k: c.get(k) for k in ("ticker", "direction", "why")} for c in it["companies"]]})
        out.sort(key=lambda it: str(it.get("created_at") or ""), reverse=True)
        db.execute("DELETE FROM kv_cache WHERE k = ?", (ARCHIVE_KEY,))
        db.execute("INSERT INTO kv_cache (k, v, created_at) VALUES (?,?,?)",
                   (ARCHIVE_KEY, json.dumps(out[:ARCHIVE_MAX]), datetime.now(timezone.utc).isoformat()))
    except Exception as e:  # search history is a nice-to-have; never break the feed over it
        log.warning("movers archive: %s", e)


def _age(feed: dict, key: str = "checked_at") -> float:
    """Seconds since the feed was last rebuilt or re-checked (key='built_at': since its stories were picked)."""
    try:
        return time.time() - datetime.fromisoformat(feed.get(key) or feed["built_at"]).timestamp()
    except Exception:
        return 1e9


def _refresh_in_background() -> None:
    """Rebuild the stale feed on a side thread (feed() itself takes the lock and re-checks the age)."""
    try:
        feed()
    except Exception:  # noqa: BLE001 - a failed refresh keeps the stored feed; the next request tries again
        log.exception("movers background refresh failed")


def feed(client: Any = None, background: bool = False) -> dict:
    """The shared feed with live prices attached. Rebuilds at most every TTL seconds.

    background=True (the public GET /v4/movers): when a stored feed with stories exists but is stale, serve it at once
    and rebuild on a side thread. A rebuild (headlines + one Claude call + fund checks) took over 60 s live on
    2026-12-12, and the visitor who happened to trigger it sat on "Reading today's news..." the whole time. The stored
    feed says how old it is, so serving it a little longer is honest; the hourly learning round also refreshes it."""
    cur = _stored()
    ttl = TTL if (cur and cur.get("items")) else 120
    if background and cur and cur.get("items") and _age(cur) > ttl:
        if not _lock.locked():
            threading.Thread(target=_refresh_in_background, name="movers-refresh", daemon=True).start()
    elif not cur or _age(cur) > ttl:
        if _lock.acquire(blocking=cur is None):
            try:
                cur2 = _stored()
                if not cur2 or _age(cur2) > ttl:
                    fresh = build(client)
                    keep_curated = (not fresh.get("ai") and cur and cur.get("ai") and cur.get("items")
                                    and _age(cur, "built_at") < KEEP_CURATED)
                    if keep_curated or (cur and cur.get("items") and not fresh["items"]):
                        # Keep the stored stories (they say how old they are) and record that we checked, so the next
                        # visit inside TTL doesn't rebuild again. Either Claude found nothing worth a hunch (or was
                        # down), so the last curated feed beats raw routine headlines (dividend dates, rating notes);
                        # or the rebuild came back empty, e.g. Claude answered but every company failed the fit
                        # checks. Before Dec 13 that second case stored nothing, so checked_at stood still and every
                        # stale visit paid for another rebuild and Claude call (Polish, 2026-12-13).
                        cur = dict(cur, checked_at=fresh["built_at"])
                        db.execute("DELETE FROM kv_cache WHERE k = ?", (KEY,))
                        db.execute("INSERT INTO kv_cache (k, v, created_at) VALUES (?,?,?)",
                                   (KEY, json.dumps(cur), fresh["built_at"]))
                    else:
                        if fresh.get("ai") and cur and cur.get("ai"):
                            fresh["items"] = _carry(fresh["items"], cur.get("items") or [])
                        if fresh.get("ai"):
                            _archive(fresh["items"])
                        db.execute("DELETE FROM kv_cache WHERE k = ?", (KEY,))
                        db.execute("INSERT INTO kv_cache (k, v, created_at) VALUES (?,?,?)",
                                   (KEY, json.dumps(fresh), fresh["built_at"]))
                        cur = fresh
                    _warm((cur or {}).get("items"))
                else:
                    cur = cur2
            finally:
                _lock.release()
    cur = dict(cur or {"items": [], "built_at": None, "ai": False})
    cur["items"] = _shown(cur.get("items"))  # also cleans stories stored before the fit checks
    syms = sorted({c["ticker"] for it in cur["items"] for c in it["companies"]} | {BENCH})
    snaps = _snapshots(syms)
    bench = sp500_move(snaps)
    betas = beta_map()
    cur["benchmark"] = benchmark_of(bench)
    def _served(it: dict) -> dict:
        text = f"{it.get('headline') or ''} {it.get('summary') or ''}"
        url = story_url(it.get("url"), [c["ticker"] for c in it["companies"]] + list(it.get("_tags") or []), text)
        return dict(it, url=url,
                    companies=[_with_timing(_vs_market(dict(c, **snaps.get(c["ticker"], {}), fund=_fund_label(c)), bench, betas),
                                            it.get("created_at"), url, text)
                               for c in it["companies"]])
    cur["items"] = [_served(it) for it in cur["items"]]
    cur["market"] = market.clock()
    return cur


# Some feeds (fiscal.ai summaries) attach one of their citations as the story's link, and it can be a quote page for
# an unrelated company: "Enphase Energy Reports Disappointing Revenue Guidance" linked to moomoo's O-I Glass (OI-US)
# page on 2026-11-23. A quote page for a ticker the story doesn't touch is dropped (the headline shows as plain text).
_QUOTE_PAGE = re.compile(r"/(?:stocks?|quotes?|symbols?)/([A-Za-z][A-Za-z.]{0,5})(?:-[A-Za-z]{2})?/?$", re.I)


# They can also attach a citation for a different story altogether: live 2026-12-13, "Wyld Networks and Precision
# Technic Defence Sign Distribution Agreement..." linked to avanza.se's ".../tofflan-som-faller-birkenstock-2026-12-11"
# (a Birkenstock article). When the link's article slug has 3+ words and not one of them appears in the story's own
# text (headline + summary) or its tickers, the link is dropped too. Ids, hashes and two-word section pages never count
# as a slug, so a link only goes when its own words say it is about something else.
_SLUG_WORD = re.compile(r"[^\W\d_]{3,}\d{0,2}")


def _slug_words(u: str) -> list:
    from urllib.parse import unquote, urlsplit
    sp = urlsplit(u)
    best: list = []
    for seg in re.split(r"[/?=&#]", unquote(sp.path + "?" + sp.query)):
        seg = re.sub(r"\.(?:s?html?|php|aspx?)$", "", seg, flags=re.I)
        if "-" not in seg and "_" not in seg:
            continue
        words = [w.lower() for w in re.split(r"[\W_]+", seg) if len(w) >= 4 and _SLUG_WORD.fullmatch(w)]
        if len(words) > len(best):
            best = words
    return best


def _fold(s: str) -> str:
    import unicodedata
    return "".join(ch for ch in unicodedata.normalize("NFKD", s.lower()) if not unicodedata.combining(ch))


# And sometimes the citation is a section or source listing, not an article: live 2026-12-13, a Birkenstock results
# story linked to finanznachrichten.de's "/nachrichten-medien/boersennews-de.htm" (every story from one source) and a
# JetBlue story to firsthandwire.com's "/section/points-travel/". A reader tapping the headline expects the article.
# An article's address names it somehow: a slug of 3+ words, a number of 4+ digits (an id or a date), or a query value
# (avanza's "?a=/telegram/..."). A link with none of these is a listing page and is dropped (the headline shows as
# plain text). A quote page for a company the story names is kept (checked above it).
def _is_listing_page(u: str) -> bool:
    from urllib.parse import unquote, urlsplit
    sp = urlsplit(u)
    if not sp.scheme or not sp.netloc:
        return False
    if any(len(v) >= 6 for _, _, v in (q.partition("=") for q in sp.query.split("&"))):
        return False
    path = unquote(sp.path)
    if re.search(r"\d{4,}", path):
        return False
    for seg in path.split("/"):
        seg = re.sub(r"\.(?:s?html?|php|aspx?)$", "", seg, flags=re.I)
        if len([w for w in re.split(r"[\W_]+", seg) if len(w) >= 2]) >= 3:
            return False
    return True


def story_url(url: Any, tickers: list, text: str = "") -> str:
    """The story's link, or "" when it is a stock quote page for a company the story doesn't name, a section or
    source listing rather than an article, or (given the story's text) an article whose slug shares no word with it."""
    u = str(url or "").strip()
    from urllib.parse import urlsplit
    try:
        path = urlsplit(u).path
    except ValueError:
        return ""
    m = _QUOTE_PAGE.search(path)
    if m and m.group(1).upper() not in {str(t).upper() for t in tickers or []}:
        return ""
    if not m and _is_listing_page(u):
        return ""
    if text:
        words = _slug_words(u)
        if len(words) >= 3:
            hay = _fold(text + " " + " ".join(str(t) for t in tickers or []))
            if not any(_fold(w) in hay for w in words):
                return ""
    return u


def _as_shown(x: float) -> float:
    """A move in fractions rounded exactly the way the screen shows it, as a fraction: signedPct is
    (x * 100).toFixed(1), which rounds the exact binary value of x * 100 halves-up on its magnitude (live 2026-12-04:
    -0.0095 * 100 is -0.94999... and shows "-0.9%", so a plain half-up of -0.95 made the gap 0.1 off)."""
    from decimal import Decimal, ROUND_HALF_UP
    v = float(Decimal(abs(x * 100)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP) / 100)
    return v if x >= 0 else -v


def _to_tenth(x: float) -> float:
    """A fraction rounded to 0.1 pts, halves away from zero on the decimal value: -9.3 - 1.9 x -1.5 is -6.45 and shows
    -6.5, as a reader working it out by hand would round it (not whatever the float -6.4499... does in the browser)."""
    from decimal import Decimal, ROUND_HALF_UP
    v = float(Decimal(str(round(abs(x) * 100, 6))).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)) / 100
    return round(v if x >= 0 else -v, 4)


BENCH = "SPY"  # the S&P 500, the same yardstick every grade in the app uses


def sp500_move(snaps: dict[str, dict]) -> dict:
    """SPY's snapshot, as the S&P 500's move: on SPY's ex-dividend date its price opens lower by the dividend (about
    0.3%, four times a year) while the index doesn't, so the dividend is added back, and "dividend" says how much.
    Live Fri 2026-12-18 (an ex-date) the feed called SPY's bare price move "S&P 500 +1.3% today" and measured every
    stock's "vs S&P" against it. Without dividend data: the price move, as before. SPY's own card is not changed."""
    b = dict(snaps.get(BENCH) or {})
    if b.get("change") is None or not b.get("change_day") or not b.get("price") or not os.getenv("ALPACA_API_KEY"):
        return b
    paid = sum(d["rate"] for d in market.cash_dividends(BENCH) or [] if d["ex_date"].isoformat() == b["change_day"])
    if paid > 0:
        prev = b["price"] / (1 + b["change"])
        b.update(change=round(b["change"] + paid / prev, 4), dividend=round(paid, 2))
    return b


def benchmark_of(bench: dict) -> Optional[dict]:
    """What the screens show about the S&P's move, or None without one."""
    if bench.get("change") is None:
        return None
    return {"ticker": BENCH, "change": bench["change"], "change_day": bench.get("change_day"),
            **({"dividend": bench["dividend"]} if bench.get("dividend") else {})}


def _vs_market(c: dict, bench: dict, betas: Optional[dict] = None) -> dict:
    """Add vs_market: the part of the stock's move the S&P 500 (SPY) doesn't explain, over the same session, in fractions.

    A whole-market day moves almost every card the same way (live 2026-11-17: ACN "story helps" at -3.4%, MSFT
    -2.4%), so a bare "stock -3.4% today" can't tell the story's effect from the market's. Only set when both moves
    are from the same session; a stock's own ticker stays None (SPY vs itself is 0 by definition).

    With a beta for the stock (betas, from beta_map()): the market-model abnormal return, move - beta x S&P move, and
    vs_beta says which beta (to 0.1, as shown). A plain gap treats every stock as beta 1, which a finance reader spots
    at once: live Fri 2026-12-04 NVDA -9.3% on an S&P -1.5% day read "-7.8 pts vs S&P", but NVDA has tended to move
    about 2% per 1% S&P move, so the market alone explains about -3% of it. Without a beta: the plain gap, vs_beta None."""
    ch, b = c.get("change"), (bench or {}).get("change")
    same_day = c.get("change_day") and c.get("change_day") == (bench or {}).get("change_day")
    ok = ch is not None and b is not None and same_day and c.get("ticker") != BENCH
    beta = (betas or {}).get(c.get("ticker")) if ok else None
    beta = round(float(beta), 1) if isinstance(beta, (int, float)) and math.isfinite(beta) else None
    # From the two moves as the screen shows them (to 0.1%) and the beta as shown (to 0.1), so the numbers add up:
    # live 2026-12-04 showed "S&P 500 -1.3% today" over "APTV stock 0.0% today, +1.4 pts vs S&P" (the gap of the
    # unrounded moves, rounded on its own).
    c["vs_market"] = _to_tenth(_as_shown(ch) - (beta if beta is not None else 1.0) * _as_shown(b)) if ok else None
    c["vs_beta"] = beta if ok else None
    return c


# Betas for the feed's stocks, kept in kv_cache: {ticker: [beta, "YYYY-MM-DD" measured]}. Filled only when the feed
# is rebuilt (at most every TTL), from one batched daily-bars request for the tickers that are missing or older than
# BETA_DAYS; serving only reads it. Only the betas are kept, not the bars (the backend runs close to its memory limit).
BETA_KEY = "movers:betas"
BETA_DAYS = 7
BETA_MAX = 400


def beta_map() -> dict:
    """{ticker: beta} from kv_cache ({} when none is stored yet)."""
    row = db.query_one("SELECT v FROM kv_cache WHERE k = ?", (BETA_KEY,))
    try:
        raw = json.loads(row["v"]) if row else {}
        return {t: float(v[0]) for t, v in raw.items() if v and v[0] is not None}
    except Exception:
        return {}


def _bars_batch(symbols: list[str], start: str) -> dict[str, tuple[list[str], list[float]]]:
    """{sym: (dates, closes)} from Alpaca's multi-symbol daily bars, split-adjusted."""
    out: dict[str, tuple[list[str], list[float]]] = {s: ([], []) for s in symbols}
    params = {"symbols": ",".join(symbols), "timeframe": "1Day", "start": start, "adjustment": "all",
              "feed": os.getenv("ALPACA_DATA_FEED", "iex"), "limit": 10000}
    for _ in range(20):
        r = market._session.get(f"{market._data_base()}/v2/stocks/bars", headers=market._headers(), params=params,
                                timeout=15)
        r.raise_for_status()
        data = r.json() or {}
        for sym, bars in (data.get("bars") or {}).items():
            if sym in out:
                for x in bars or []:
                    out[sym][0].append(str(x["t"])[:10])
                    out[sym][1].append(float(x["c"]))
        if not data.get("next_page_token"):
            break
        params["page_token"] = data["next_page_token"]
    return out


def refresh_betas(tickers: Any, bars: Optional[Any] = None, today: Optional[date] = None) -> dict:
    """Measure beta vs SPY (risk.stats: the last year of matched daily returns, at least ~6 months) for tickers missing
    or older than BETA_DAYS, and store them. A ticker with too little history is stored as None, so it isn't fetched
    again until BETA_DAYS pass. Returns the stored map. Never raises."""
    from . import risk
    today = today or market.today()
    try:
        row = db.query_one("SELECT v FROM kv_cache WHERE k = ?", (BETA_KEY,))
        cur = json.loads(row["v"]) if row else {}
    except Exception:
        cur = {}
    fresh = lambda t: t in cur and (today - date.fromisoformat(cur[t][1])).days < BETA_DAYS  # noqa: E731
    need = sorted({t for t in tickers or [] if isinstance(t, str) and _TICKER.match(t) and t != BENCH and not fresh(t)})
    if not need or (bars is None and not os.getenv("ALPACA_API_KEY")):
        return cur
    start = (today - timedelta(days=400)).isoformat()
    try:
        got = (bars or _bars_batch)(need + [BENCH], start)
    except Exception as e:
        log.warning("[movers] beta bars failed: %s", e)
        return cur
    spy = risk._returns(*got.get(BENCH, ([], [])))
    if len(spy) < risk.MIN_RETURNS:
        return cur
    for t in need:
        st = risk.stats(risk._returns(*got.get(t, ([], []))), spy)
        cur[t] = [st["beta"] if st else None, today.isoformat()]
    if len(cur) > BETA_MAX:  # keep the most recently measured
        cur = dict(sorted(cur.items(), key=lambda kv: kv[1][1], reverse=True)[:BETA_MAX])
    try:
        db.execute("DELETE FROM kv_cache WHERE k = ?", (BETA_KEY,))
        db.execute("INSERT INTO kv_cache (k, v, created_at) VALUES (?,?,?)",
                   (BETA_KEY, json.dumps(cur), datetime.now(timezone.utc).isoformat()))
    except Exception as e:
        log.warning("[movers] beta store failed: %s", e)
    return cur


# A write-up that reports the company's own share move ("Birkenstock Shares Decline Following Annual Results") is a
# recap: the move came first by definition, and the news behind it can be older than the feed's time. A hedged
# forecast ("shares could fall") is not a recap.
_RECAP = re.compile(
    r"(?<!market )(?<!market-)\b(?:shares?|stocks?|stock price)\b((?:\s+[\w'.,-]+){0,3}?)\s+(?:fell|falls?|falling|declin(?:e[sd]?|ing)|"
    r"drop(?:s|ped)?|slump(?:s|ed)?|tumbl(?:e[sd]?|ing)|plung(?:e[sd]?|ing)|sinks?|sank|slid(?:es?)?|sliding|"
    r"ris(?:es?|ing)|rose|jump(?:s|ed)?|surg(?:e[sd]?|ing)|soar(?:s|ed|ing)?|climb(?:s|ed)?|rall(?:y|ies|ied)|"
    r"spik(?:e[sd]?|ing)|skyrocket(?:s|ed)?|dip(?:s|ped)?|gain(?:ed)?|los(?:e|t)|swung|swing(?:s|ing)?|"
    r"whipsaw(?:s|ed|ing)?)\b", re.I)
_HEDGE = re.compile(r"\b(?:could|may|might|would|will|set|poised|expected|likely|to|seen|if|can)\b", re.I)
# The same report as a noun: "...have contributed to share price volatility for Nebius" (live Sun 2026-12-13: the
# Nscale story read "before this news" next to NBIS's Friday -6.6%, the move it was reporting). Hedged unless a
# forecast word sits in the few words before it ("could trigger share price swings").
_RECAP_NOUN = re.compile(
    r"\b(?:share|stock)[- ]price (?:volatility|swings?|declines?|drops?|falls?|slumps?|plunges?|tumbles?|slides?|"
    r"gains?|jumps?|surges?|rall(?:y|ies)|spikes?|sell-?offs?|losses)\b", re.I)
_NOUN_HEDGE = re.compile(r"\b(?:could|may|might|would|will|expected|likely|poised|risks?|fears?|brace[sd]?|if|can)\b",
                         re.I)
_LINK_DATE = re.compile(r"(?<!\d)(20\d\d)([/-])(0[1-9]|1[0-2])\2(0[1-9]|[12]\d|3[01])(?!\d)")


def is_recap(text: Any) -> bool:
    """True when the story's text reports a share price that already moved (see _RECAP)."""
    text = str(text or "")
    def forecast_before(m: re.Match) -> bool:
        return bool(_NOUN_HEDGE.search(" ".join(text[: m.start()].split()[-6:])))
    for m in _RECAP.finditer(text):
        if not _HEDGE.search(m.group(1) or "") and not forecast_before(m):
            return True
    for m in _RECAP_NOUN.finditer(text):
        if not forecast_before(m):
            return True
    return False


def link_date(url: Any) -> Optional[date]:
    """The article date in a link like .../2026/12/11/... or ...-2026-12-11, or None."""
    m = _LINK_DATE.search(str(url or ""))
    try:
        return date(int(m.group(1)), int(m.group(3)), int(m.group(4))) if m else None
    except ValueError:
        return None


def move_timing(created_at: Any, change_day: Any, url: Any = "", text: Any = "") -> Optional[str]:
    """Where the story falls against the session its price move is from (New York time, regular 9:30-4:00 hours).

    'before': the story came out after that session closed, so none of the move can be a reaction to it (live
    2026-11-18 2:50 AM ET: a Wed 7 AM story showed SERV "story helps" next to "-2.8% on Tue"). 'during': it came out
    mid-session, so part of the move came first. None: it came out before the session opened (the whole move is
    after it) or a time is missing. Early-close days (market.NYSE_EARLY_CLOSE) close at 1 PM: on Thu 2026-12-24 a
    2:30 PM story would have read "partly before this news" all holiday weekend, though the whole move came first.

    The feed's time is when the feed posted the story, which can be days after the news (live Sun 2026-12-13: fiscal.ai
    posted "Birkenstock Shares Decline Following Annual Results" at 4 AM ET Sunday, and BIRK's Friday drop read "before
    this news", though the results were out Friday). So a 'before' or 'during' is only kept when nothing says the
    news is older: the article's link carries an earlier date (that date before the session: None; the session's own
    day: 'unclear'), or the story reports the share move itself (a recap: 'unclear')."""
    try:
        from zoneinfo import ZoneInfo
        t = datetime.fromisoformat(str(created_at or "").replace("Z", "+00:00"))
        if t.tzinfo is None:
            t = t.replace(tzinfo=timezone.utc)
        d = date.fromisoformat(str(change_day or "")[:10])
    except ValueError:
        return None
    ny = ZoneInfo("America/New_York")
    opens = datetime(d.year, d.month, d.day, 9, 30, tzinfo=ny)
    closes = datetime(d.year, d.month, d.day, 13 if d.isoformat() in market.NYSE_EARLY_CLOSE else 16, 0, tzinfo=ny)
    if t >= closes:
        out = "before"
    elif t > opens:
        out = "during"
    else:
        return None
    ld = link_date(url)
    if ld is not None and ld < t.astimezone(ny).date():
        if ld < d:
            return None
        if ld == d:
            return "unclear"
    if is_recap(text):
        return "unclear"
    return out


def _cached_fund(ticker: str) -> Optional[bool]:
    """The fund flag from the per-process asset cache, or None when the ticker isn't cached (never a network call)."""
    try:
        info = market._asset_cache.get(str(ticker or "").upper())
    except Exception:
        return None
    return market.is_fund_info(info) if info else None


def is_fund(ticker: str) -> bool:
    """True for an ETF (QQQ, XLE), so a card can say "fund +0.9%" rather than "stock +0.9%". Reads only the
    per-process asset cache that build() fills when it checks each ticker: never a network call while serving.
    A ticker not in the cache reads False here; feed() also trusts the `fund` stored on the card at build time, and
    every rebuild (including one that keeps the last curated feed) warms the cache for the stored cards (_warm)."""
    return bool(_cached_fund(ticker))


def _fund_label(c: dict) -> bool:
    """The cache's answer when it has the ticker (so a card stored when Digital Realty Trust read as a fund is
    corrected), else the flag stored on the card."""
    f = _cached_fund(c.get("ticker"))
    return f if f is not None else bool(c.get("fund"))


def _with_timing(c: dict, created_at: Any, url: Any = "", text: Any = "") -> dict:
    """Add move_timing (see move_timing) to a company that has a price move."""
    c["move_timing"] = move_timing(created_at, c.get("change_day"), url, text) if c.get("change") is not None else None
    return c


# ---------------------------------------------------------------------------------------------------------------
# Story mode: one news item told as 5-6 full-screen cards (hook, what happened, why it matters, the twist, who moves,
# your call). Written once per headline by Claude and shared by everyone (kv_cache), so it costs one small call per
# story no matter how many people open it. Numbers on the cards only ever come from the article itself.

STORY_KEY = "story:v2:"  # v2 (2027-01-02): the facts-and-timing rule below; v1 stories are rewritten on next view

STORY_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["hook_big", "hook_line", "happened", "figures", "why", "twist"],
    "properties": {
        "hook_big": {"type": "string"},
        "hook_line": {"type": "string"},
        "happened": {"type": "string"},
        "figures": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["label", "before_label", "before", "after_label", "after"],
                "properties": {
                    "label": {"type": "string"},
                    "before_label": {"type": "string"},
                    "before": {"type": "string"},
                    "after_label": {"type": "string"},
                    "after": {"type": "string"},
                },
            },
        },
        "why": {"type": "string"},
        "twist": {"type": "string"},
    },
}

STORY_PROMPT = """You turn one market news story into a short, punchy story told on full-screen cards, like a great
finance explainer reel. Plain English, no jargon, no tickers in the text, no hype words like "massive" or "insane".

- hook_big: the attention-grabber, at most 4 words. Use a striking number from the article if there is one
  ("$51 billion", "Half a trillion", "Up 40%"); otherwise a short punchy phrase ("Shoppers are switching").
  Never a bare date or year: it would read like today's date. Never deaths or injuries: say those plainly in "happened".
- hook_line: one sentence under 14 words that makes someone want to keep reading. Stay neutral: report who
  reacted, never judge whose opinion matters or take a political side.
- happened: what happened, in at most 30 words.
- figures: 0 to 2 before/after comparisons, ONLY when both numbers are written in the headline or summary
  ("Cloud sales": "A year ago" "$15.2B" -> "Now" "$30.7B"; or "What Wall Street expected" vs "Actual").
  Copy the numbers exactly as written. Never estimate, round or invent a number. If unsure, return [].
- why: why it matters for companies and investors, as a short chain of cause and effect, at most 30 words, in
  whole sentences.
- twist: the best honest reason this might NOT play out the way people expect (the skeptic's view), at most 25 words.
- Every card states only facts written in the headline or summary: never add a place, rank, superlative, name or
  number that isn't there (live 2027-01-02 a story on BYD's global sales called it "Europe's biggest Chinese EV seller").
- Keep the article's timing: if something has already happened or taken effect, never write that it is "about to" or
  "before it starts"; "just" only for news from the last few days, not a whole year's deals.
"""


def _story_key(headline: str) -> str:
    return STORY_KEY + hashlib.sha1(headline.strip().lower().encode()).hexdigest()[:20]


def _nums(text: str) -> set[str]:
    return {m.replace(",", "") for m in re.findall(r"\d[\d,]*(?:\.\d+)?", text or "")}


def _grounded(fig: dict, source: str) -> bool:
    """A figure is kept only if every number on it is written in the article (no invented numbers)."""
    have = _nums(source)
    need = _nums(fig.get("before", "")) | _nums(fig.get("after", ""))
    return bool(_nums(fig.get("before", ""))) and bool(_nums(fig.get("after", ""))) and need <= have


def _clip(s: Any, n: int) -> str:
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    return s if len(s) <= n else s[: n - 1].rsplit(" ", 1)[0] + "…"


# A sentence may end on a ticker or acronym ("...for producers like ALM. Higher costs..."): two capitals before the stop.
# One capital after a dot ("U.S. cities") is an abbreviation, not an end.
_SENT_END = re.compile(r"(?:(?<=[a-z0-9%)\"'’])|(?<=[A-Z]{2}))[.!?](?=\s+[A-Z\"“]|$)")


def _sentences(s: Any, n: int) -> str:
    """Story text cut at the last whole sentence that fits, so a card never stops mid-thought ("which may matter
    for housing-linked…"). Only when no whole sentence fits is it clipped at a word with "…". Also mends text
    cached before this rule (it ends in "…" with a whole sentence before it)."""
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    if len(s) <= n and not s.endswith("…"):
        return s
    body = s.rstrip("…").rstrip()
    ends = [m.end() for m in _SENT_END.finditer(body[:n])]
    if ends and ends[-1] >= 25:
        return body[: ends[-1]]
    return s if len(s) <= n else _clip(s, n)


_MONTHS = "jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec"
_BARE_DATE = re.compile(rf"^(?:on\s+)?(?:(?P<m1>(?:{_MONTHS})[a-z]*)\.?\s+(?P<d1>\d{{1,2}})(?:st|nd|rd|th)?"
                        rf"|(?P<d2>\d{{1,2}})(?:st|nd|rd|th)?\s+(?P<m2>(?:{_MONTHS})[a-z]*)\.?)(?:,?\s+(?P<y>\d{{4}}))?$", re.I)


_BARE_YEAR = re.compile(r"^(?:in\s+|by\s+)?(?:19|20)\d\d[.!]?$", re.I)


def _undate(s: str) -> str:
    """A bare date as the hook ("November 30, 2026") sits under "Moving now" and reads like the page's own date
    (a future one, if the article is about a launch). Say it as when the news is for: "On Nov 30" (year kept only
    when it isn't this year)."""
    m = _BARE_DATE.match(s)
    if not m:
        return s
    mon = (m.group("m1") or m.group("m2"))[:3].title()
    day = int(m.group("d1") or m.group("d2"))
    y = m.group("y")
    out = f"On {mon} {day}"
    return out + (f", {y}" if y and int(y) != datetime.now(timezone.utc).year else "")


_HEDGES = ("up to", "as much as", "as many as", "more than", "less than", "at least", "nearly", "almost", "about",
           "around", "roughly", "approximately", "an estimated", "over", "under")
_HEDGE_RE = "|".join(re.escape(h) for h in _HEDGES)
# Words that make a number a possibility, not a fact, when they sit a few words before it ("potentially valued at",
# "could be worth", "may reach").
_SOFT_RE = r"[Pp]otentially|[Pp]ossibly|could|may|might"  # case-sensitive: "May" the month is not a hedge
_SOFT_IN_HOOK = r"\b(?:potential(?:ly)?|possibl[ey]|could|may|might|proposed|reported(?:ly)?|eyes|talks?)\b"


# Words that make a number a company's or analyst's forecast, not a result, when they come earlier in its sentence
# ("Mission Produce Projects 10% Increase", "it expects volumes to rise by approximately 10%").
_FORECAST_RE = r"\b(?:project(?:s|ed|ing|ions?)?|forecast(?:s|ed|ing)?|expect(?:s|ed|ing|ations?)?|predict(?:s|ed|ing)?|guid(?:es|ed|ance)|outlook|anticipat\w*)\b"
_FORECAST_IN_HOOK = _FORECAST_RE + r"|\b(?:set to|on track|could|may|might|potential(?:ly)?|plans?|aims?|targets?|estimated?)\b"
_NOT_A_NOUN = {"in", "on", "at", "since", "from", "for", "over", "after", "before", "this", "last", "a", "an", "the", "to",
               "than", "by", "and", "or", "year", "years", "week", "weeks", "day", "days", "month", "months", "quarter",
               "yoy", "ytd", "y/y", "again", "more", "today"}


def _reordered(s: str) -> str:
    """"Up 10% supply" (live 2026-11-22, Story hook) reads like a typo; say it the plain way: "Supply up 10%".
    Only when what follows the number is a short noun phrase ("Up 10% in a week" stays as it is)."""
    m = re.match(r"^(Up|Down)\s+(\$?\d[\d,]*(?:\.\d+)?%?)\s+([A-Za-z][\w'-]*(?:\s+[A-Za-z][\w'-]*){0,2})$", s)
    if not m or any(w.lower() in _NOT_A_NOUN for w in m.group(3).split()):
        return s
    rest = m.group(3)
    rest = rest[0].upper() + rest[1:]
    return f"{rest} {m.group(1).lower()} {m.group(2)}"


def _forecast(s: str, source: str) -> str:
    """A number the article only gives as a forecast ("projects", "expects", "guidance") gets "Forecast:" on the hook,
    so the giant hook doesn't read like a result. Live 2026-11-22: "Up 10% supply" for "Mission Produce Projects 10%
    Increase in Avocado Industry Volumes" (the summary: "it expects ... to rise by approximately 10%")."""
    if not s or not source or re.search(_FORECAST_IN_HOOK, s, re.I):
        return s
    for m in re.finditer(r"\$?\d[\d,]*(?:\.\d+)?", s):
        num = m.group()
        if _BARE_YEAR.match(num):
            continue
        pat = rf"(?<![\w$.,]){re.escape(num)}(?![\d]|[.,]\d)"
        uses = list(re.finditer(pat, source))
        if not uses:
            continue
        sentences = [re.split(r"[.;!?\n]\s", source[: u.start()])[-1] for u in uses]
        if all(re.search(_FORECAST_RE, x, re.I) for x in sentences):
            return f"Forecast: {s}"
    return s


def _hedged(s: str, source: str) -> str:
    """Keep the article's hedge on a hook's number. Live 2026-11-21: the article said Saudi Arabia will supply "up to
    8 million barrels" and the giant hook read "8 million barrels", a firmer claim than the news. If the article only
    writes the number after a hedge ("up to", "about", "more than", ...) and the hook drops it, put it back."""
    if not s or not source:
        return s
    out = s
    for m in reversed(list(re.finditer(r"\$?\d[\d,]*(?:\.\d+)?", s))):
        num = m.group()
        before = s[: m.start()].lower()
        if re.search(rf"(?:{_HEDGE_RE})\s*$", before):
            continue  # the hook kept the hedge
        pat = rf"(?<![\w$.,]){re.escape(num)}(?![\d]|[.,]\d)"
        uses = list(re.finditer(pat, source))
        if not uses:
            continue
        hedges = [re.search(rf"\b({_HEDGE_RE})\s+$", source[: u.start()], re.I) for u in uses]
        if all(hedges):  # every mention is hedged: the bare number overstates it
            h = hedges[0].group(1).lower()
            out = out[: m.start()] + (h.capitalize() if m.start() == 0 else h) + " " + out[m.start():]
            continue
        # A softer hedge a few words back: live 2026-11-22 the article said "a deal potentially valued at $45 billion"
        # and the giant hook read "$45 billion", as if the deal's size were settled.
        if re.search(_SOFT_IN_HOOK, s, re.I):
            continue  # the hook already says it may not happen ("A potential $45 billion deal")
        soft = [re.search(rf"\b({_SOFT_RE})\b(?:\s+[\w-]+){{0,3}}\s+$", source[: u.start()]) for u in uses]
        if all(soft):
            h = "possibly" if soft[0].group(1).lower() == "possibly" else "potentially"
            out = out[: m.start()] + (h.capitalize() if m.start() == 0 else h) + " " + out[m.start():]
    return out


def _hook(s: Any, source: str = "") -> str:
    """The big hook phrase, whole or not at all: clipping it can flip its meaning
    ("Credit stress looks contained" -> "Credit stress looks…"). With the article's text, a number the article
    hedges ("up to 8 million") keeps its hedge, or the hook is dropped if that makes it too long."""
    s = _undate(re.sub(r"\s+", " ", str(s or "")).strip())
    s = _forecast(_hedged(_reordered(s), source), source)
    whole = not s.endswith(("…", "..."))  # a hook cut by an older rule ("11,000 satellites, still…")
    if is_tragedy({"headline": s}):  # a made-to-order story can still touch one; its deaths are never the hook
        return ""
    if _BARE_YEAR.match(s):  # live 2026-11-17: "2026" (a conference's year) as the giant hook under "Moving now"
        return ""
    return s if s and whole and len(s) <= 40 and len(s.split()) <= 5 else ""


def _fallback_story(item: dict) -> dict:
    nums = [n for n in re.findall(r"(?<![A-Za-z\d-])[$]?\d[\d,.]*\s?(?:%|billion|million|trillion|B|M)?(?![A-Za-z\d-])", item["headline"])
            if not _BARE_YEAR.match(n.strip())]  # "2026 Dubai Precious Metals Conference": a year isn't a hook
    return {"hook_big": _clip(nums[0], 20) if nums else "Moving now", "hook_line": _clip(item["headline"], 110),
            "happened": _clip(item.get("summary") or item["headline"], 220), "figures": [],
            "why": _clip(item.get("why") or "News like this can shift which companies people want to own.", 220),
            "twist": "Markets react fast. Some of this may already be priced in, so the next move could surprise.",
            "ai": False}


def _write_story(item: dict, client: Any = None) -> dict:
    if not client and not os.getenv("ANTHROPIC_API_KEY"):
        return _fallback_story(item)
    source = f"{item['headline']}\n{item.get('summary') or ''}"
    companies = ", ".join(f"{c['ticker']} ({c.get('why') or c.get('direction') or ''})" for c in item.get("companies", []))
    try:
        from .interpreter import _client
        client = client or _client()
        resp = client.messages.create(
            model=MODEL, max_tokens=1500, system=STORY_PROMPT,
            messages=[{"role": "user", "content": f"Headline: {item['headline']}\nSummary: {item.get('summary') or '(none)'}\n"
                                                  f"What it could mean: {item.get('hunch') or ''}\nCompanies it touches: {companies}"}],
            extra_body={"output_config": {"effort": "low", "format": {"type": "json_schema", "schema": STORY_SCHEMA}}},
        )
        text = next((b.text for b in resp.content if getattr(b, "type", "") == "text"), "")
        d = json.loads(text)
    except Exception as e:  # a story must never break the page
        log.warning("movers: story step failed: %s", e)
        return _fallback_story(item)
    figs = []
    for f in d.get("figures") or []:
        if isinstance(f, dict) and _grounded(f, source):
            figs.append({k: _clip(f.get(k), 28) for k in ("label", "before_label", "before", "after_label", "after")})
    return {"hook_big": _hook(d.get("hook_big"), source) or _fallback_story(item)["hook_big"], "hook_line": _clip(d.get("hook_line"), 120),
            "happened": _sentences(d.get("happened"), 320), "figures": figs[:2], "why": _sentences(d.get("why"), 240),
            "twist": _sentences(d.get("twist"), 200), "ai": True}


def story(headline: str, client: Any = None) -> Optional[dict]:
    """The story for one headline in today's feed or this week's archive (None otherwise: no arbitrary prompts)."""
    headline = (headline or "").strip()
    if not headline:
        return None
    cur = feed(client)
    item = next((it for it in cur.get("items", []) if it["headline"] == headline), None)
    if not item:  # a story from earlier this week, found through News search (still one Claude picked)
        item = next((it for it in archived() if it.get("headline") == headline), None)
    if not item:
        return None
    key = _story_key(headline)
    row = db.query_one("SELECT v FROM kv_cache WHERE k = ?", (key,))
    st = None
    if row:
        try:
            st = json.loads(row["v"])
        except Exception:
            st = None
    if not st:
        st = _write_story(item, client)
        if st.get("ai"):  # only keep real stories; a fallback is retried next time
            db.execute("DELETE FROM kv_cache WHERE k = ?", (key,))
            db.execute("INSERT INTO kv_cache (k, v, created_at) VALUES (?,?,?)",
                       (key, json.dumps(st), datetime.now(timezone.utc).isoformat()))
    if st.get("hook_big"):  # stories cached before the date rule
        st["hook_big"] = _hook(st["hook_big"], f"{item['headline']}\n{item.get('summary') or ''}") or _fallback_story(item)["hook_big"]
    if st.get("ai"):  # stories cached before the whole-sentence rule
        for k, n in (("happened", 320), ("why", 240), ("twist", 200)):
            if st.get(k):
                st[k] = _sentences(st[k], n)
    # the S&P's move on the same session, so the story's "pts vs S&P" lines can be checked by hand
    return {"story": st, "item": item, "market": cur.get("market"), "benchmark": cur.get("benchmark")}
