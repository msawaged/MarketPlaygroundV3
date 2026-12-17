"""Ticker identity check: is this ticker still the company the idea names?

Tickers get reused (PARA was Paramount until Aug 2025; today it is Parabolic Technologies) and Claude sometimes
pairs a company with the wrong ticker (Philip Morris -> PMI, which is Picard Medical; BYD -> Boyd Gaming). The app
used to trust the ticker alone, so a "Paramount" idea was shown, priced and graded as a penny stock.

`same_company(claude_name, alpaca_name, ticker)` compares the two names with plain rules (shared word, one word the
start of the other, initials such as ADP / IBM / onsemi) plus a short list of well-known renames. It errs toward
keeping a pick: an empty name on either side always passes. Checked on 1,439 live (ticker, Claude name, Alpaca
name) pairs on 2026-11-16: it drops the ~25 real misreads found and keeps the renames/abbreviations.
"""
from __future__ import annotations

import re

# Legal-form, share-class and listing words, fund issuers and very generic corporate words: never evidence of a match.
STOP = frozenset("""
the a an and of de du la le inc incorporated corp corporation co company companies cos ltd limited plc llc lp l p
sa s a b c n v nv ag se spa sab cv bv kk oyj asa ab group holding holdings international intl global worldwide
technologies technology systems industries enterprises class common stock stocks share shares ordinary unit units
american depositary depository receipt receipts ads adr each representing right receive series new
etf etfs fund funds trust index portfolio shs ii iii iv us usa
ishares spdr vanguard invesco proshares direxion wisdomtree vaneck schwab state street first ark amplify
""".split())

# Common place and descriptor words that open many unrelated names. A match on these alone is no evidence: live
# Dec 17, 2026 a "Canadian National Railway" story card showed CP (Canadian Pacific Kansas City), and the same rule
# let "General Motors" pass for General Mills or "United Airlines" for United Parcel Service. They still count when
# one side has nothing else to compare ("Southern Company" is The Southern Company; "Universal Corp" is Universal).
WEAK = frozenset("""
canadian national united general pacific atlantic southern northern eastern western south north east west central
royal federal continental standard universal consolidated great mid america states
""".split())

# US tickers whose letters are also the everyday name of a different company (or a common word), with the US company's
# own name: "BYD" in a headline is the Chinese carmaker (OTC: BYDDY), but the ticker BYD is Boyd Gaming; GOLD was
# Barrick Gold until 2025 (now ticker B), and today it is Gold.com, a precious-metals dealer (formerly A-Mark), not a
# miner. Live Dec 3, 2026: a Gold Fields bid story showed GOLD as a gold miner, priced as Gold.com, and 4 picks named
# it "a major gold miner" because "Barrick Gold" and "Gold.com" share the word "gold". A headline or name spelling the
# ticker is no evidence for these; only the US company's own name is.
NAMESAKES = {"BYD": "boyd", "GOLD": "gold.com"}

# Former / everyday names Claude still uses for a ticker whose official name changed (word overlap can't see these).
ALIASES = {
    "SLB": "schlumberger", "IREN": "iris energy", "POWW": "ammo", "MARA": "marathon digital",
    "MSTR": "microstrategy", "WAB": "westinghouse air brake", "META": "facebook", "GOOGL": "google",
    "GOOG": "google", "BKNG": "priceline", "GE": "general electric", "RTX": "raytheon", "WBD": "warner",
    "BRK.B": "berkshire", "BRK.A": "berkshire", "XYZ": "block square",
    "QQQ": "nasdaq", "QQQM": "nasdaq", "DIA": "dow jones", "IWM": "russell", "VTI": "total market",
    "CARZ": "nasdaq global auto", "SQ": "block square",
}


def _words(name: str) -> list[str]:
    s = re.sub(r"\(.*?\)", lambda m: " " + m.group(0)[1:-1] + " ", (name or "").lower())  # keep words in brackets
    s = s.replace("&", " and ")
    return [w for w in re.split(r"[^a-z0-9]+", s) if w]


def _core(name: str) -> list[str]:
    return [w for w in _words(name) if len(w) >= 2 and w not in STOP and not w.isdigit()]


def _initials(words: list[str]) -> str:
    return "".join(w[0] for w in words if w)


def same_company(claude_name: str, alpaca_name: str, ticker: str = "") -> bool:
    """True unless the two names clearly describe different companies (see module docstring)."""
    if not (claude_name or "").strip() or not (alpaca_name or "").strip():
        return True
    cw, aw = _core(claude_name), _core(alpaca_name)
    if not cw or not aw:  # e.g. Claude just wrote "Inc." or only generic words: nothing to compare
        return True
    namesake = NAMESAKES.get((ticker or "").upper())
    if namesake:  # the shared word ("gold") is the trap: only the US company's own name counts
        return namesake in (claude_name or "").lower()
    alias = ALIASES.get((ticker or "").upper())
    if alias and set(_core(alias)) & set(cw):
        return True
    cs, as_ = [w for w in cw if w not in WEAK], [w for w in aw if w not in WEAK]
    if not cs or not as_:  # one side is only weak words: a shared weak word is all there is to go on
        if set(cw) & set(aw):
            return True
    for c in cs:
        for a in as_:
            if c == a and len(c) >= 2:
                return True
            short, long_ = (c, a) if len(c) <= len(a) else (a, c)
            if len(short) >= 4 and long_.startswith(short):  # financial / financials, MARA / Marathon
                return True
            if len(short) >= 5 and short in long_:  # Strategy / MicroStrategy
                return True
    cj, aj = "".join(cw), "".join(aw)
    if len(cj) >= 4 and (aj.startswith(cj) or cj.startswith(aj) and len(aj) >= 4):  # onsemi / ON Semiconductor
        return True
    # initials: "ADP" / Automatic Data Processing, "UEC" / Uranium Energy Corp, "TSMC", "GE" / General Electric
    a_all = _initials(_words(alpaca_name))
    for c in cw:
        if len(c) >= 2 and (a_all.startswith(c) or _initials(aw).startswith(c)):
            return True
    for a in aw:
        if len(a) >= 2 and _initials(cw) == a:
            return True
        if len(_initials(cw)) >= 3 and a.startswith(_initials(cw)):  # Westinghouse Air Brake Tech. / Wabtec
            return True
    return False
