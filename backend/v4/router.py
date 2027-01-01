"""v4 API routes (mounted at /v4)."""
from __future__ import annotations

import os
import re
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Header, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel

from . import agreement, auth, brokerage, customstory, db, engine, grader, interpreter, market, movers, newssearch, nn, notify, passkeys, brain, push

router = APIRouter()


class BeliefIn(BaseModel):
    belief: str
    user_id: str = "anonymous"
    risk_profile: str = "moderate"
    prefs: Optional[dict] = None


class WaitlistIn(BaseModel):
    email: str
    belief: Optional[str] = None
    source: Optional[str] = None
    website: Optional[str] = None  # honeypot: real people never fill this in


_EMAIL = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,255}\.[A-Za-z]{2,24}$")


class FeedbackIn(BaseModel):
    belief_id: str
    kind: str  # up | down | executed
    user_id: str = "anonymous"
    pick_id: Optional[str] = None


class WrongIfIn(BaseModel):
    belief_id: str
    user_id: str = "anonymous"
    text: Optional[str] = None
    price: Optional[float] = None
    ticker: Optional[str] = None


class WrongIfAnswerIn(BaseModel):
    belief_id: str
    user_id: str = "anonymous"
    answer: Optional[str] = None


class SureIn(BaseModel):
    belief_id: str
    user_id: str = "anonymous"
    prob: Optional[float] = None


def _check_admin(token: Optional[str]) -> None:
    expected = os.getenv("MP_ADMIN_TOKEN")
    if not expected or token != expected:
        raise HTTPException(status_code=403, detail="admin token required (set MP_ADMIN_TOKEN)")


async def run_belief(belief: str, user_id: str, risk_profile: str, prefs: Optional[dict] = None) -> dict:
    try:
        return await run_in_threadpool(lambda: engine.process_belief(belief, user_id, risk_profile, prefs=prefs,
                                                                     **movers.card_against(belief)))
    except engine.BudgetError as e:
        raise HTTPException(status_code=429, detail=str(e))
    except engine.BeliefError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except interpreter.InterpreterError as e:
        print(f"[v4] interpreter failed: {e}")
        raise HTTPException(status_code=502, detail="The AI had trouble reading that one. Please try again in a moment.")
    except market.MarketDataError as e:
        print(f"[v4] market data failed: {e}")
        raise HTTPException(status_code=502, detail="Market prices are unavailable right now. Please try again in a moment.")


@router.post("/belief")
async def post_belief(body: BeliefIn):
    return await run_belief(body.belief, body.user_id, body.risk_profile, body.prefs)


@router.post("/feedback")
async def post_feedback(body: FeedbackIn):
    try:
        return await run_in_threadpool(engine.record_feedback, body.belief_id, body.kind, body.user_id, body.pick_id)
    except engine.BeliefError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/wrong_if")
async def post_wrong_if(body: WrongIfIn):
    try:
        return await run_in_threadpool(engine.set_wrong_if, body.belief_id, body.user_id, body.text, body.price, body.ticker)
    except engine.BeliefError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/wrong_if/answer")
async def post_wrong_if_answer(body: WrongIfAnswerIn):
    try:
        return await run_in_threadpool(engine.answer_wrong_if, body.belief_id, body.user_id, body.answer)
    except engine.BeliefError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/user_prob")
async def post_user_prob(body: SureIn):
    try:
        return await run_in_threadpool(engine.set_user_prob, body.belief_id, body.user_id, body.prob)
    except engine.BeliefError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/belief/{belief_id}")
async def get_belief(belief_id: str):
    b = await run_in_threadpool(engine.get_belief, belief_id)
    if not b:
        raise HTTPException(status_code=404, detail="not found")
    return b


_trending_cache: dict = {}
TRENDING_TTL = 60  # seconds; trending moves slowly and each build is ~20 DB round trips (3-5 s on Render)


def _trending_cached(days: int, limit: int) -> dict:
    import time
    key = (days, limit)
    hit = _trending_cache.get(key)
    if hit and time.time() - hit[0] < TRENDING_TTL:
        return hit[1]
    v = engine.trending(days, limit)
    _trending_cache[key] = (time.time(), v)
    return v


@router.get("/trending")
async def get_trending(days: int = 14, limit: int = 8):
    return await run_in_threadpool(_trending_cached, max(1, min(days, 90)), max(1, min(limit, 20)))


@router.get("/stats")
async def get_stats():
    return await run_in_threadpool(engine.stats)


# ---------------- accounts ----------------

class SignupIn(BaseModel):
    email: str
    password: str
    name: Optional[str] = ""
    device_id: Optional[str] = None


class LoginIn(BaseModel):
    email: str
    password: str
    device_id: Optional[str] = None


class ProfileIn(BaseModel):
    name: str = ""


class PasswordIn(BaseModel):
    current: str
    new: str


class DeleteIn(BaseModel):
    password: str


def _token(authorization: Optional[str]) -> Optional[str]:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return None


async def _auth_call(fn, *args):
    try:
        return await run_in_threadpool(fn, *args)
    except auth.AuthError as e:
        raise HTTPException(status_code=e.status, detail=str(e))


@router.post("/auth/signup")
async def auth_signup(body: SignupIn):
    return await _auth_call(auth.signup, body.email, body.password, body.name or "", body.device_id)


@router.post("/auth/login")
async def auth_login(body: LoginIn):
    return await _auth_call(auth.login, body.email, body.password, body.device_id)


@router.get("/auth/me")
async def auth_me(authorization: Optional[str] = Header(None)):
    acc = await _auth_call(auth.require, _token(authorization))
    return {"account": auth._public(acc)}


class AgreeIn(BaseModel):
    version: str


@router.get("/methods")
async def methods_facts():
    """The thresholds the /methods page ("How the numbers work") quotes, read from the constants the code runs on.
    Off the event loop: facts() reads two kv_cache rows through db's global lock, and waiting on that lock inside the
    loop froze every request, /health included, until Render restarted the server (Dec 14, 21:25 and 21:27 UTC)."""
    from . import methods
    return await run_in_threadpool(methods.facts)


@router.get("/agreement")
async def agreement_current():
    """The current User Agreement version (its text is the app's /terms page)."""
    return {"version": agreement.VERSION}


@router.get("/agreement/status")
async def agreement_status(authorization: Optional[str] = Header(None)):
    acc = await _auth_call(auth.require, _token(authorization))
    return await run_in_threadpool(agreement.status, acc["id"])


@router.post("/agreement/accept")
async def agreement_accept(body: AgreeIn, authorization: Optional[str] = Header(None)):
    """The signed-in account accepts the current User Agreement (sign-up's ticked box, or the one-time screen)."""
    acc = await _auth_call(auth.require, _token(authorization))
    try:
        return await run_in_threadpool(agreement.record, acc["id"], body.version)
    except agreement.AgreementError as e:
        raise HTTPException(status_code=409, detail=str(e))


@router.post("/auth/logout")
async def auth_logout(authorization: Optional[str] = Header(None)):
    await _auth_call(auth.logout, _token(authorization))
    return {"ok": True}


@router.post("/auth/profile")
async def auth_profile(body: ProfileIn, authorization: Optional[str] = Header(None)):
    return {"account": await _auth_call(auth.update_profile, _token(authorization), body.name)}


@router.post("/auth/password")
async def auth_password(body: PasswordIn, authorization: Optional[str] = Header(None)):
    await _auth_call(auth.change_password, _token(authorization), body.current, body.new)
    return {"ok": True}


@router.post("/auth/delete")
async def auth_delete(body: DeleteIn, authorization: Optional[str] = Header(None)):
    acc = await _auth_call(auth.require, _token(authorization))
    await _auth_call(auth.delete_account, _token(authorization), body.password)
    # Data kept outside auth.py goes with the account (auth.py itself is unchanged).
    from . import chess
    await run_in_threadpool(chess.delete, acc["id"])
    await run_in_threadpool(push.forget_account, acc["id"])   # no more alerts to a deleted account
    return {"ok": True}


# mulabs.co chess trainer (chess.py): progress kept per MarketPlayground account. The page shows sign-in only once
# /chess/status answers.
@router.get("/chess/status")
async def chess_status():
    return {"ok": True}


@router.get("/chess/progress")
async def chess_progress_get(authorization: Optional[str] = Header(None)):
    from . import chess
    acc = await _auth_call(auth.require, _token(authorization))
    return await run_in_threadpool(chess.get, acc["id"])


@router.put("/chess/progress")
async def chess_progress_put(request: Request, authorization: Optional[str] = Header(None)):
    import json
    from fastapi.responses import JSONResponse
    from . import chess
    acc = await _auth_call(auth.require, _token(authorization))
    raw = await request.body()
    if len(raw) > chess.MAX_BYTES + 1024:  # the body is {"data": ...}; the data itself is checked exactly in put()
        raise HTTPException(status_code=413, detail=f"Progress is larger than {chess.MAX_BYTES // 1024} KB.")
    try:
        body = json.loads(raw or b"{}")
    except ValueError:
        raise HTTPException(status_code=400, detail="Body must be JSON: {\"data\": {...}}.")
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="Body must be JSON: {\"data\": {...}}.")
    try:
        return await run_in_threadpool(chess.put, acc["id"], body.get("data"))
    except chess.ChessError as e:
        if e.status == 409:
            return JSONResponse(status_code=409, content={"detail": str(e), **(e.stored or {})})
        raise HTTPException(status_code=e.status, detail=str(e))


class PasskeyIn(BaseModel):
    credential: dict
    label: Optional[str] = ""


class PasskeyLoginIn(BaseModel):
    challenge_id: str
    credential: dict
    device_id: Optional[str] = None


@router.post("/auth/passkey/register/options")
async def passkey_reg_options(authorization: Optional[str] = Header(None), origin: Optional[str] = Header(None)):
    return await _auth_call(passkeys.register_options, _token(authorization), origin)


@router.post("/auth/passkey/register/verify")
async def passkey_reg_verify(body: PasskeyIn, authorization: Optional[str] = Header(None), origin: Optional[str] = Header(None)):
    return await _auth_call(passkeys.register_verify, _token(authorization), body.credential, origin, body.label or "")


@router.post("/auth/passkey/login/options")
async def passkey_login_options(origin: Optional[str] = Header(None)):
    return await _auth_call(passkeys.login_options, origin)


@router.post("/auth/passkey/login/verify")
async def passkey_login_verify(body: PasskeyLoginIn, origin: Optional[str] = Header(None)):
    return await _auth_call(passkeys.login_verify, body.challenge_id, body.credential, body.device_id, origin)


@router.get("/auth/passkey/status")
async def passkey_status(authorization: Optional[str] = Header(None)):
    return await _auth_call(passkeys.status, _token(authorization))


@router.post("/auth/passkey/remove")
async def passkey_remove(authorization: Optional[str] = Header(None)):
    return await _auth_call(passkeys.remove_all, _token(authorization))


class TokenIn(BaseModel):
    token: str
    device_id: Optional[str] = None


class EmailIn(BaseModel):
    email: str


class NewPasswordIn(BaseModel):
    token: str
    password: str


@router.post("/auth/verify")
async def auth_verify(body: TokenIn):
    return await _auth_call(auth.verify_email, body.token, body.device_id)


@router.post("/auth/resend")
async def auth_resend(body: EmailIn):
    await _auth_call(auth.resend_verification, body.email)
    return {"ok": True}


@router.post("/auth/forgot")
async def auth_forgot(body: EmailIn):
    await _auth_call(auth.forgot_password, body.email)
    return {"ok": True}


@router.post("/auth/reset")
async def auth_reset(body: NewPasswordIn):
    return await _auth_call(auth.reset_password, body.token, body.password)


class ResetIn(BaseModel):
    email: str


@router.post("/admin/reset_password")
async def admin_reset(body: ResetIn, x_admin_token: Optional[str] = Header(None)):
    _check_admin(x_admin_token)
    return {"temporary_password": await _auth_call(auth.admin_reset_password, body.email)}


@router.get("/admin/accounts")
async def admin_accounts(x_admin_token: Optional[str] = Header(None)):
    _check_admin(x_admin_token)
    rows = await run_in_threadpool(db.query, "SELECT email, name, created_at, last_login FROM accounts ORDER BY created_at DESC")
    return {"count": len(rows), "accounts": rows}


# ---------------- real money (switched off until MP_REAL_MONEY=on) ----------------

class PreviewIn(BaseModel):
    ticker: str
    side: str = "buy"
    amount_usd: float
    belief_id: Optional[str] = None
    pick_id: Optional[str] = None
    take_profit_pct: Optional[float] = None
    max_loss_pct: Optional[float] = None


class PlaceIn(BaseModel):
    preview_id: str
    confirm: bool = False


async def _broker_call(fn, *args):
    try:
        return await run_in_threadpool(fn, *args)
    except brokerage.BrokerError as e:
        raise HTTPException(status_code=e.status, detail=str(e))
    except auth.AuthError as e:
        raise HTTPException(status_code=e.status, detail=str(e))


@router.get("/broker/status")
async def broker_status(authorization: Optional[str] = Header(None)):
    return await _broker_call(brokerage.status, _token(authorization))


@router.get("/broker/connect")
async def broker_connect(authorization: Optional[str] = Header(None)):
    return {"url": await _broker_call(brokerage.connect_url, _token(authorization))}


@router.get("/broker/callback")
async def broker_callback(code: str = "", state: str = "", error: str = ""):
    from fastapi.responses import RedirectResponse
    site = os.getenv("MP_SITE_URL", "").rstrip("/")
    if error or not code:
        return RedirectResponse(f"{site}/account?broker=cancelled")
    try:
        await run_in_threadpool(brokerage.finish_connect, code, state)
    except brokerage.BrokerError:
        return RedirectResponse(f"{site}/account?broker=failed")
    return RedirectResponse(f"{site}/account?broker=connected")


class SwitchIn(BaseModel):
    on: bool
    max_order_usd: Optional[float] = None


@router.post("/broker/switch")
async def broker_switch(body: SwitchIn, authorization: Optional[str] = Header(None)):
    return await _broker_call(brokerage.set_switch, _token(authorization), body.on, body.max_order_usd)


@router.post("/broker/disconnect")
async def broker_disconnect(authorization: Optional[str] = Header(None)):
    await _broker_call(brokerage.disconnect, _token(authorization))
    return {"ok": True}


@router.post("/broker/preview")
async def broker_preview(body: PreviewIn, authorization: Optional[str] = Header(None)):
    return await _broker_call(brokerage.preview, _token(authorization), body.ticker, body.side, body.amount_usd, body.belief_id,
                              body.pick_id, body.take_profit_pct, body.max_loss_pct)


@router.post("/broker/order")
async def broker_order(body: PlaceIn, authorization: Optional[str] = Header(None)):
    return await _broker_call(brokerage.place, _token(authorization), body.preview_id, body.confirm)


class OptionPreviewIn(BaseModel):
    underlying: str
    option_type: str
    strike: float
    expiration: str
    contracts: int = 1
    limit_price: Optional[float] = None
    belief_id: Optional[str] = None
    pick_id: Optional[str] = None
    take_profit_pct: Optional[float] = None
    max_loss_pct: Optional[float] = None


class ClosePreviewIn(BaseModel):
    symbol: str
    qty: Optional[float] = None
    limit_price: Optional[float] = None


@router.post("/broker/preview_option")
async def broker_preview_option(body: OptionPreviewIn, authorization: Optional[str] = Header(None)):
    return await _broker_call(brokerage.preview_option, _token(authorization), body.underlying, body.option_type, body.strike,
                              body.expiration, body.contracts, body.limit_price, body.belief_id, body.pick_id,
                              body.take_profit_pct, body.max_loss_pct)


@router.post("/broker/preview_close")
async def broker_preview_close(body: ClosePreviewIn, authorization: Optional[str] = Header(None)):
    return await _broker_call(brokerage.preview_close, _token(authorization), body.symbol, body.qty, body.limit_price)


@router.get("/broker/positions")
async def broker_positions(authorization: Optional[str] = Header(None)):
    return {"positions": await _broker_call(brokerage.positions, _token(authorization))}


@router.get("/broker/orders")
async def broker_orders(authorization: Optional[str] = Header(None)):
    return {"orders": await _broker_call(brokerage.orders, _token(authorization))}


@router.get("/broker/exits")
async def broker_exits(authorization: Optional[str] = Header(None)):
    from backend.v4 import exits
    return {"exits": await _broker_call(lambda t: exits.for_account(brokerage._require(t)), _token(authorization))}


@router.post("/broker/exits/{eid}/cancel")
async def broker_exit_cancel(eid: str, authorization: Optional[str] = Header(None)):
    from backend.v4 import exits
    return await _broker_call(lambda t: exits.cancel(brokerage._require(t), eid), _token(authorization))


@router.get("/practice/exit_quote")
async def practice_exit_quote(user_id: str, position_id: str):
    """What closing one open practice options trade would get on the listed quotes (sell what you own at the bid, buy
    back what you're short at the ask), beside the practice estimate. Information only: the practice close is unchanged."""
    from backend.v4 import practice_options
    try:
        return await run_in_threadpool(practice_options.exit_quote, user_id[:80], position_id[:80])
    except Exception as e:
        print(f"[v4] exit quote failed: {e}")
        return {"available": False, "why": "The listed quotes didn't load just now."}


@router.get("/day_range")
async def day_range(symbol: str = "SPY"):
    """Public, read-only: an index fund's high, low and latest price today, and where it sits in that range."""
    try:
        return {"available": True, **await run_in_threadpool(market.day_range, symbol[:10])}
    except Exception as e:
        print(f"[v4] day range failed: {e}")
        return {"available": False, "why": "The price feed didn't load just now, or that symbol isn't covered."}


@router.get("/price_check")
async def price_check(underlying: str, option_type: str, strike: float, expiration: str, pick_id: Optional[str] = None,
                      card_premium: Optional[float] = None, card_vol: Optional[float] = None,
                      card_vol_source: Optional[str] = None, card_spot: Optional[float] = None):
    """Public: is this option fairly priced (put-call parity), cheap or expensive (implied vs realized vol), and what
    does it cost to trade (spread)? Cached 10 minutes per contract. With card_premium (the idea card's own estimate),
    also says how the card's price compares with the listed quote."""
    from backend.v4 import pricecheck
    card = {"premium": card_premium, "vol": card_vol, "vol_source": (card_vol_source or "")[:20], "spot": card_spot} \
        if card_premium else None
    return await run_in_threadpool(pricecheck.check, underlying[:10], option_type, strike, expiration, pick_id, card)


class HQMessage(BaseModel):
    body: str
    to: str = "all"


def _hq_owner(authorization):
    from backend.v4 import auth, brokerage
    acc = auth.account_for_token(_token(authorization))
    if not acc:
        raise HTTPException(status_code=403, detail="Sign in with your owner account to open Agent HQ.")
    extra = {e.strip().lower() for e in os.getenv("MP_HQ_EMAILS", "").split(",") if e.strip()}
    if not (brokerage.is_owner(acc) or acc["email"].lower() in extra):
        raise HTTPException(status_code=403, detail="Agent HQ is for the owner only.")


@router.get("/hq")
async def hq_board(authorization: Optional[str] = Header(None)):
    """Owner only: every agent's role, schedule, status and needs, plus the meeting thread."""
    from backend.v4 import hq
    await run_in_threadpool(_hq_owner, authorization)
    return await run_in_threadpool(hq.board)


@router.post("/hq/message")
async def hq_message(body: HQMessage, authorization: Optional[str] = Header(None)):
    from backend.v4 import hq
    await run_in_threadpool(_hq_owner, authorization)
    try:
        return await run_in_threadpool(hq.post, body.body, body.to)
    except hq.HQError as e:
        return {"ok": False, "message": str(e)}


class YesNoCall(BaseModel):
    user_id: str = "anonymous"
    ticker: str
    level: float
    expiration: str
    side: str
    trade: bool = False
    contracts: int = 1


def _yesno(fn, *a):
    from backend.v4 import yesno
    try:
        return fn(yesno)(*a)
    except yesno.YesNoError as e:
        return {"status": "error", "message": str(e)}
    except market.MarketDataError as e:
        # A quote-feed hiccup used to escape as a bare 500 (no CORS headers), so the page sat on a blank card for ~20s
        # of retries and then blamed the user's connection. Say what happened instead (a call fails before anything is opened or logged).
        print(f"[v4] close call market data failed: {e}")
        return {"status": "error", "message": "Live prices didn't load just now (the quote feed may be busy). "
                                              "Try again in a minute."}


@router.get("/yesno/expirations")
async def yesno_expirations(ticker: str):
    """Public: listed expirations, the live price and suggested lines for a Yes / No question."""
    return await run_in_threadpool(_yesno, lambda m: m.expirations, ticker[:10])


@router.get("/yesno/quote")
async def yesno_quote(ticker: str, level: float, expiration: str):
    """Public: the market's odds, the brain's lean and the YES / NO practice trades for one question."""
    return await run_in_threadpool(_yesno, lambda m: m.quote, ticker[:10], level, expiration)


@router.post("/yesno/call")
async def yesno_call(body: YesNoCall):
    return await run_in_threadpool(_yesno, lambda m: m.make_call, body.user_id, body.ticker[:10], body.level,
                                   body.expiration, body.side, body.trade, body.contracts)


@router.get("/yesno/mine")
async def yesno_mine(user_id: str):
    return await run_in_threadpool(_yesno, lambda m: m.mine, user_id)


@router.get("/yesno/my_record")
async def yesno_my_record(user_id: str):
    """The user's own Close Call record vs what the market's odds expected when they answered."""
    return await run_in_threadpool(_yesno, lambda m: m.my_record_for, user_id)


@router.get("/yesno/scorecard")
async def yesno_scorecard():
    """Public: the brain's yes/no lean vs the market's odds on graded questions."""
    return await run_in_threadpool(_yesno, lambda m: m.scorecard)


@router.get("/journey")
async def get_journey():
    """Public: the owner's real-money trades, every fill, wins and losses. Off unless MP_JOURNEY_PUBLIC=on."""
    return await _broker_call(brokerage.journey)


@router.get("/headlines")
async def get_headlines(limit: int = 6):
    return {"headlines": await run_in_threadpool(market.headlines, max(1, min(limit, 12)))}


@router.get("/base_rates")
async def get_base_rates():
    """How often graded calls of each direction beat the S&P 500 at each check (public, aggregate, info only)."""
    from . import baserate
    return await run_in_threadpool(baserate.public)


@router.get("/brain")
async def get_brain():
    """Public, aggregate view of the learning. No user's own words."""
    return await run_in_threadpool(brain.snapshot)


@router.get("/record.csv")
async def get_record(request: Request):
    """Public: the live forward test's calls, one row per call and check (record.py says what is left out and why)."""
    import gzip
    from . import record
    body = await run_in_threadpool(record.csv_gz)
    headers = {"Content-Disposition": f'attachment; filename="marketplayground-real-time-calls-{market.today()}.csv"',
               "Cache-Control": "public, max-age=900", "Vary": "Accept-Encoding"}
    if "gzip" in request.headers.get("accept-encoding", "").lower():
        headers["Content-Encoding"] = "gzip"
    else:
        body = await run_in_threadpool(gzip.decompress, body)
    return Response(content=body, media_type="text/csv; charset=utf-8", headers=headers)


@router.get("/movers")
async def get_movers():
    """Today's headlines as hunches, with the companies each one moves and their move today."""
    return await run_in_threadpool(movers.feed, background=True)


@router.get("/movers/search")
async def search_movers(q: str = "", exact: bool = False):
    """News search: this week's stories about a company, ticker or topic, plus that company's latest headlines.
    A search that finds nothing tries the likely spelling ("nvdia" -> "nvidia") unless exact=1."""
    return await run_in_threadpool(newssearch.search, q[:60], not exact)


@router.get("/movers/custom")
async def custom_story(request: Request, q: str = "", authorization: Optional[str] = Header(None)):
    """"Make a story about this": a fresh Story-mode story about anything searched, from its real recent headlines.
    One per subject per day for everyone; a capped number of new ones per person per day (signed in: per account,
    otherwise per network address)."""
    who = None
    tok = _token(authorization)
    if tok:
        try:
            who = "acc:" + str((await run_in_threadpool(auth.require, tok))["id"])
        except Exception:
            who = None
    if not who:
        fwd = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
        who = "ip:" + (fwd or (request.client.host if request.client else "?"))
    return await run_in_threadpool(customstory.make, q[:60], who)


@router.get("/movers/custom/plays")
async def custom_story_plays(q: str = ""):
    """Ways to play today's custom story about q (the idea engine's top picks), or "working" while they're found."""
    return await run_in_threadpool(customstory.plays, q[:60])


@router.get("/movers/story")
async def get_movers_story(h: str = ""):
    """One news story from today's feed, told as full-screen cards (Story mode)."""
    out = await run_in_threadpool(movers.story, h[:200])
    if not out:
        raise HTTPException(status_code=404, detail="That story is no longer in today's news.")
    return out


@router.get("/push/key")
async def push_key():
    """The server's public key the browser needs to turn on alerts."""
    return {"key": await run_in_threadpool(push.public_key)}


@router.post("/push/subscribe")
async def push_subscribe(body: dict, authorization: Optional[str] = Header(None)):
    acc_id = None
    tok = _token(authorization)
    if tok:
        try:
            acc_id = (await run_in_threadpool(auth.require, tok))["id"]
        except Exception:
            acc_id = None
    try:
        return await run_in_threadpool(push.subscribe, body.get("subscription"), acc_id, body.get("device_id"))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/push/unsubscribe")
async def push_unsubscribe(body: dict):
    return await run_in_threadpool(push.unsubscribe, str(body.get("endpoint") or ""))


@router.post("/push/status")
async def push_status(body: dict):
    return {"subscribed": await run_in_threadpool(push.is_subscribed, str(body.get("endpoint") or ""))}


@router.post("/push/test")
async def push_test(body: dict):
    try:
        return await run_in_threadpool(push.send_test, str(body.get("endpoint") or ""))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/install/event")
async def install_event(body: dict):
    """Home-screen app counts: shown / accepted / dismissed / installed / opened_standalone. Counts only."""
    from backend.v4 import install
    try:
        return await run_in_threadpool(install.record, str(body.get("kind") or ""), str(body.get("device_id") or "") or None)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/visit/event")
async def visit_event(body: dict):
    """Visits by link tag: a visit on ?ref=<tag>, then a Close Call answer or a first idea. Counts only."""
    from backend.v4 import visits
    try:
        return await run_in_threadpool(visits.record, str(body.get("ref") or ""), str(body.get("kind") or ""),
                                       str(body.get("device_id") or "") or None)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/unsubscribe")
async def get_unsubscribe(a: str = "", s: str = ""):
    from fastapi.responses import HTMLResponse
    ok = await run_in_threadpool(notify.unsubscribe, a, s)
    msg = "You won't get these emails anymore." if ok else "That link didn't work. Reply to any of our emails and we'll take you off."
    return HTMLResponse(f"<html><body style='font-family:-apple-system,Arial;padding:40px;max-width:480px;margin:auto'>"
                        f"<h2>MarketPlayground</h2><p>{msg}</p></body></html>")


@router.get("/replay")
async def get_replay(tickers: str, directions: str = "", days: int = 365):
    ts = [t.strip().upper() for t in tickers.split(",") if t.strip()][:5]
    ds = [d.strip().lower() for d in directions.split(",")] if directions else []
    ds = (ds + ["bullish"] * len(ts))[:len(ts)]
    if not ts:
        raise HTTPException(status_code=400, detail="tickers required")
    try:
        return await run_in_threadpool(engine.replay, ts, ds, days)
    except market.MarketDataError as e:
        raise HTTPException(status_code=404, detail=f"Not enough price history for a replay ({e}).")


@router.get("/learning")
async def get_learning(x_admin_token: Optional[str] = Header(None)):
    """How the shared learning is going (owner only: it shows the practice feed and network internals)."""
    _check_admin(x_admin_token)
    return await run_in_threadpool(engine.learning_status)


@router.get("/my_beliefs")
async def get_my_beliefs(user_id: str):
    return await run_in_threadpool(engine.my_beliefs, user_id)


@router.get("/admin/ml")
async def admin_ml(x_admin_token: Optional[str] = Header(None)):
    """Full network report: data counts, every version's walk-forward metrics."""
    _check_admin(x_admin_token)
    return {"stats": await run_in_threadpool(engine.stats), "versions": await run_in_threadpool(nn.history, 30),
            "health": await run_in_threadpool(brain.health, False)}


@router.post("/admin/grade")
async def admin_grade(train: bool = False, x_admin_token: Optional[str] = Header(None)):
    _check_admin(x_admin_token)
    out = {"grade": await run_in_threadpool(grader.grade)}
    if train:
        out["train"] = await run_in_threadpool(nn.train)
    return out


@router.post("/waitlist")
async def join_waitlist(body: WaitlistIn):
    """Landing-page signup. Beliefs people leave here are kept for later seeding (not run automatically)."""
    if body.website:  # bot filled the hidden field; pretend success
        return {"status": "ok"}
    email = body.email.strip().lower()
    if len(email) > 254 or not _EMAIL.match(email):
        raise HTTPException(status_code=400, detail="Enter a valid email address.")
    belief = (body.belief or "").strip()[:500] or None
    source = (body.source or "").strip()[:60] or None

    def save():
        if db.query_one("SELECT email FROM waitlist WHERE email = ?", (email,)):
            if belief:
                db.execute("UPDATE waitlist SET belief = ? WHERE email = ?", (belief, email))
            return
        db.execute("INSERT INTO waitlist (email, belief, source, created_at) VALUES (?,?,?,?)",
                   (email, belief, source, datetime.now(timezone.utc).isoformat()))

    await run_in_threadpool(save)
    return {"status": "ok"}


@router.get("/admin/waitlist")
async def admin_waitlist(x_admin_token: Optional[str] = Header(None)):
    _check_admin(x_admin_token)
    rows = await run_in_threadpool(db.query, "SELECT email, belief, source, created_at FROM waitlist ORDER BY created_at")
    return {"count": len(rows), "signups": rows}
