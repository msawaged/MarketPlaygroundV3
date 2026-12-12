// frontend/src/lib/api.js
// One place for the backend address and every call the app makes.
//
// Backend address, in order:
//   1. VITE_API_BASE (set it in Render / .env.local), e.g. https://marketplayground-backend-18mm.onrender.com
//   2. http://localhost:8000 when the app itself runs on localhost
//   3. the default Render backend URL

const PROD_DEFAULT = "https://marketplayground-backend-18mm.onrender.com";
// Inside the phone app (Capacitor) the page itself is served from "localhost", but it must still talk to Render.
const inApp = typeof window !== "undefined" && !!window.Capacitor?.isNativePlatform?.();
const isLocal = !inApp && typeof window !== "undefined" && ["localhost", "127.0.0.1"].includes(window.location.hostname);

export const API_BASE = (import.meta.env.VITE_API_BASE || (isLocal ? "http://localhost:8000" : PROD_DEFAULT)).replace(/\/$/, "");

/** Anonymous per-device id so the shared learning can tell users apart (no sign-in needed for the beta). */
export function userId() {
  const KEY = "mp_user_id";
  try {
    let id = localStorage.getItem(KEY);
    if (!id) {
      id = "u-" + (crypto.randomUUID ? crypto.randomUUID() : Math.random().toString(36).slice(2)) ;
      localStorage.setItem(KEY, id);
    }
    return id;
  } catch {
    return "anonymous";
  }
}

function authHeader() {
  try { const t = localStorage.getItem("mp_token"); return t ? { Authorization: `Bearer ${t}` } : {}; } catch { return {}; }
}

// The server is briefly unreachable while a new version deploys (about a minute). Requests wait it out:
// 502/503/504 come from the hosting proxy before the app sees anything, so any request is safe to resend;
// a dropped connection is only resent for reads and logins, never for trades.
const SAFE_TO_RESEND = /^\/v4\/auth\/(login|passkey\/login\/options|me)|^\/v4\/(movers|brain|trending|headlines|learning|my_beliefs|stats)/;
const WAITS = [1500, 3000, 5000, 8000];
const OFFLINE = "Can't reach MarketPlayground right now. Check your connection, or try again in a minute.";
const sleep = (ms) => new Promise((res) => setTimeout(res, ms));

export async function request(path, { method = "GET", body, signal, headers = {} } = {}) {
  const resendOnDrop = method === "GET" || SAFE_TO_RESEND.test(path);
  for (let attempt = 0; ; attempt++) {
    let r;
    try {
      r = await fetch(`${API_BASE}${path}`, {
        method,
        signal,
        headers: { ...(body ? { "Content-Type": "application/json" } : {}), ...authHeader(), ...headers },
        body: body ? JSON.stringify(body) : undefined,
      });
    } catch (e) {
      if (e?.name === "AbortError") throw e;
      if (resendOnDrop && attempt < WAITS.length) { await sleep(WAITS[attempt]); continue; }
      const err = new Error(OFFLINE); err.status = 0; err.offline = true; throw err;
    }
    if ([502, 503, 504].includes(r.status) && attempt < WAITS.length) { await sleep(WAITS[attempt]); continue; }
    let data = null;
    try { data = await r.json(); } catch { /* empty body */ }
    if (!r.ok) {
      const msg = [502, 503, 504].includes(r.status) ? OFFLINE : (data && (data.detail || data.message)) || `The server returned ${r.status}`;
      const err = new Error(typeof msg === "string" ? msg : `The server returned ${r.status}`);
      err.status = r.status;
      throw err;
    }
    return data;
  }
}

/** Belief -> strategy (v4 engine behind the existing endpoint). */
export function processBelief(belief, { riskProfile = "moderate", prefs = null, signal } = {}) {
  return request("/strategy/process_belief", {
    method: "POST",
    body: { belief, user_id: userId(), risk_profile: riskProfile, prefs },
    signal,
  });
}

/** Thumbs up/down or "placed a paper trade" — feeds the shared learning. */
export function sendFeedback(beliefId, kind, pickId) {
  if (!beliefId) return Promise.resolve();
  return request("/v4/feedback", { method: "POST", body: { belief_id: beliefId, pick_id: pickId, kind, user_id: userId() } })
    .catch(() => {}); // feedback must never break the UI
}

export function getTrending(days = 14) {
  return request(`/v4/trending?days=${days}`);
}

export function getTickerPrices(symbols) {
  return request(`/ticker/prices?tickers=${encodeURIComponent(symbols.join(","))}`);
}

export function searchTickers(query, signal) {
  return request(`/ticker/search?query=${encodeURIComponent(query)}&limit=10`, { signal });
}

export function paperTrade(strategyData, belief) {
  return request("/api/paper-trading/execute", {
    method: "POST",
    body: { user_id: userId(), strategy_data: strategyData, belief },
  });
}

export function generateBasket(inputText) {
  return request("/basket/generate_basket", { method: "POST", body: { input_text: inputText, user_id: userId() } });
}

/** How the shared learning is going (aggregate, plain English). */
/** Owner-only: the learning page shows the practice feed and network internals. */
export function ownerKey() {
  try { return localStorage.getItem("mp_owner_key") || ""; } catch { return ""; }
}

export function getLearning() {
  return request("/v4/learning", { headers: { "X-Admin-Token": ownerKey() } });
}

/** This device's beliefs and how the picks it was shown are doing so far. */
export function getMyBeliefs() {
  return request(`/v4/my_beliefs?user_id=${encodeURIComponent(userId())}`);
}

/** A call's share card ("I called it"): its link, its checks from stored grades, and Wordle-style copy text. */
export function getShareCard(beliefId) {
  return request(`/c/${encodeURIComponent(beliefId)}.json`);
}

/** The share link for a call; its preview card is drawn by the backend at /c/<id>.png. */
export function shareUrl(beliefId) {
  return `${API_BASE}/c/${encodeURIComponent(beliefId)}`;
}

/** "I'm wrong if...": the user's own one-line test of their call (optional price line on one pick). */
export function saveWrongIf(beliefId, { text = null, price = null, ticker = null } = {}) {
  return request("/v4/wrong_if", { method: "POST", body: { belief_id: beliefId, user_id: userId(), text, price, ticker } });
}

/** "Did that happen?": the user's own yes / partly / no on their "I'm wrong if..." line (null clears it). */
export function answerWrongIf(beliefId, answer) {
  return request("/v4/wrong_if/answer", { method: "POST", body: { belief_id: beliefId, user_id: userId(), answer } });
}

/** "How sure are you?": the user's own probability (0.55 / 0.65 / 0.75 / 0.9) that their call plays out. */
let _baseRates = null;
// Base rates ("the outside view"): one small public table, fetched once per page load.
export function getBaseRates() {
  if (!_baseRates) _baseRates = request("/v4/base_rates").catch((e) => { _baseRates = null; throw e; });
  return _baseRates;
}

export function saveUserProb(beliefId, prob) {
  return request("/v4/user_prob", { method: "POST", body: { belief_id: beliefId, user_id: userId(), prob } });
}

export function getPortfolio() {
  return request(`/api/paper-trading/portfolio/${encodeURIComponent(userId())}?ts=${Date.now()}`);
}

/** Sell a practice position: all of it, or part ({ fraction: 0.25 } or { amount_usd: 500 }). */
export function closePosition(positionId, { fraction = null, amount_usd = null } = {}) {
  return request("/api/paper-trading/close_position", {
    method: "POST", body: { user_id: userId(), position_id: positionId, fraction, amount_usd },
  });
}

export function cancelQueued(orderId) {
  return request("/api/paper-trading/cancel_queued", { method: "POST", body: { user_id: userId(), order_id: orderId } });
}

export function getHeadlines(limit = 4) {
  return request(`/v4/headlines?limit=${limit}`);
}

export function getReplay(picks, days = 365) {
  const t = picks.map((p) => p.ticker).join(",");
  const d = picks.map((p) => p.direction || "bullish").join(",");
  return request(`/v4/replay?tickers=${encodeURIComponent(t)}&directions=${encodeURIComponent(d)}&days=${days}`);
}

/** Today's headlines as hunches, with the companies each one moves (shared feed, refreshed ~30 min). */
export function getMovers() {
  return request("/v4/movers");
}

/** News search: this week's stories about a company, ticker or topic. */
export function searchMovers(q, signal, exact = false) {
  return request(`/v4/movers/search?q=${encodeURIComponent(q)}${exact ? '&exact=1' : ''}`, { signal });
}

/** "Make a story about this": a fresh story about anything searched, from its real recent headlines. */
export function getCustomStory(q) {
  return request(`/v4/movers/custom?q=${encodeURIComponent(q)}`);
}

/** Ways to play today's custom story about q: { status: 'ready' | 'working' | 'none' | 'missing', plays }. */
export function getCustomPlays(q) {
  return request(`/v4/movers/custom/plays?q=${encodeURIComponent(q)}`);
}

/** Story mode: one of today's news stories as full-screen cards. */
export function getStory(headline) {
  return request(`/v4/movers/story?h=${encodeURIComponent(headline)}`);
}

/** Practice options: the server re-prices every leg; we only send which contracts. */
export function paperTradeOptions({ ticker, structure, trade_legs, contracts, belief }) {
  return request("/api/paper-trading/execute_options", {
    method: "POST", body: { user_id: userId(), ticker, structure, trade_legs, contracts, belief },
  });
}

/** What closing a practice options trade would get on the listed quotes (information only). */
export function optionExitQuote(positionId) {
  return request(`/v4/practice/exit_quote?${new URLSearchParams({ user_id: userId(), position_id: positionId })}`);
}

export function closeOption(positionId) {
  return request("/api/paper-trading/close_option", { method: "POST", body: { user_id: userId(), position_id: positionId } });
}

/** Yes / No questions (2026-11-12). */
export function yesnoExpirations(ticker) {
  return request(`/v4/yesno/expirations?ticker=${encodeURIComponent(ticker)}`);
}
export function yesnoQuote(ticker, level, expiration) {
  return request(`/v4/yesno/quote?${new URLSearchParams({ ticker, level, expiration })}`);
}
export function yesnoCall({ ticker, level, expiration, side, trade, contracts }) {
  return request("/v4/yesno/call", { method: "POST", body: { user_id: userId(), ticker, level, expiration, side, trade, contracts } });
}
export function yesnoMine() {
  return request(`/v4/yesno/mine?user_id=${encodeURIComponent(userId())}`);
}
export function yesnoMyRecord() {
  return request(`/v4/yesno/my_record?user_id=${encodeURIComponent(userId())}`);
}
export function yesnoScorecard() {
  return request("/v4/yesno/scorecard");
}

/** Agent HQ (owner only, 2026-11-13). */
export function hqBoard() {
  return request("/v4/hq");
}
export function hqPost(body, to = "all") {
  return request("/v4/hq/message", { method: "POST", body: { body, to } });
}
