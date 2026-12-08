// Trade sizing, the way a desk does it: a dollar amount, or a % of the whole account (net liquidation value:
// cash plus what you own). Selling: any % of the position, or a dollar amount. Pure functions, tested in
// sizing.test.mjs.

const STEP = 10000; // practice shares are fractional to 4 decimals (backend SHARE_STEP)
const floorShares = (x) => Math.floor(x * STEP + 1e-7) / STEP;

/**
 * "12.5" / "$2,500" / "" -> a positive number, or 0. A comma is a thousands separator only when groups of three
 * digits follow it ("2,500", "1,000,000"); otherwise it's a decimal comma ("2,5" -> 2.5), which is what the iPhone
 * decimal keypad types in many regions. Reading "2,5" as 25 would size a trade ten times too big.
 */
export function parseAmount(raw) {
  let s = String(raw ?? '').replace(/[^0-9.,]/g, '');
  if (s.includes(',') && !s.includes('.') && !/^\d{1,3}(,\d{3})+$/.test(s)) {
    const k = s.lastIndexOf(',');
    s = s.slice(0, k).replace(/,/g, '') + '.' + s.slice(k + 1);
  }
  const n = Number(s.replace(/,/g, ''));
  return Number.isFinite(n) && n > 0 ? n : 0;
}

/** Dollars a size means: mode 'usd' -> the amount; 'pct' -> that % of the account's total value. */
export function toDollars(mode, raw, accountValue) {
  const n = parseAmount(raw);
  if (mode === 'pct') return n > 0 && accountValue > 0 ? (accountValue * Math.min(n, 100)) / 100 : 0;
  return n;
}

/**
 * A buy of `dollars` of shares, checked against the account: what it buys, its weight in the account
 * and the cash left. `over` when it costs more than the spare cash (the server refuses that).
 */
export function buyPlan(dollars, price, { accountValue = 0, cash = null, held = 0 } = {}) {
  const shares = price > 0 && dollars > 0 ? floorShares(dollars / price) : 0;
  const cost = shares * price;
  const after = (held || 0) * price + cost;
  return {
    shares, cost,
    weight: accountValue > 0 ? (cost / accountValue) * 100 : null,          // this order, % of the account
    weightAfter: accountValue > 0 ? (after / accountValue) * 100 : null,    // the whole position after it
    cashLeft: cash == null ? null : cash - cost,
    over: cash != null && cost > cash + 0.005,
  };
}

/**
 * A weight in percent, as a trade ticket shows it: one decimal under 10%, whole numbers above. A small trade never
 * reads "0.0% of account" (it says "under 0.1%"), and part of a position never rounds up to "100%".
 */
export function weightTxt(x) {
  const v = Number(x);
  if (!Number.isFinite(v)) return '';
  if (v > 0 && v < 0.05) return 'under 0.1%';
  if (v < 10) return `${v.toFixed(1)}%`;
  if (v < 100 && Math.round(v) >= 100) return 'over 99%';
  return `${Math.round(v)}%`;
}

/** Whole contracts that fit a budget (0 if not even one). */
export function contractsFor(dollars, perContract, max = 1000) {
  if (!(dollars > 0) || !(perContract > 0)) return 0;
  return Math.min(max, Math.floor(dollars / perContract + 1e-9));
}

/**
 * True when n contracts at perContract each cost more than the spare practice cash (the server refuses that
 * trade). False while the cash isn't known yet, so the ticket never blocks on a slow portfolio load.
 */
export function overCash(n, perContract, cash) {
  if (cash == null || !Number.isFinite(Number(cash)) || !(n >= 1) || !(perContract > 0)) return false;
  return n * perContract > Number(cash) + 0.005;
}

/**
 * An options ticket's size, each % tied to the number it describes: what the trade ties up (premium, or the shares
 * plus the put) and the most it can lose, both as a share of the account. A protective put ties up $18,895 (19%)
 * but can lose only $1,645 (1.6%): the old line put "19% of account" right after the worst case.
 */
export function optionTicket(n, perContract, worstPerContract, accountValue) {
  const k = Math.max(1, Math.floor(Number(n) || 1));
  const total = k * (Number(perContract) || 0);
  const worst = k * Math.abs(Number(worstPerContract) || 0);
  const v = Number(accountValue);
  const pct = (x) => (v > 0 ? weightTxt((x / v) * 100) : '');
  return { total, worst, totalPct: pct(total), worstPct: pct(worst) };
}

/**
 * After a practice options trade opens: one line when what it set aside differs from the total the card showed.
 * The server re-reads the stock price and each strike's implied vol at the moment of the trade, so a card left open
 * a while (or re-opened from My beliefs) can fill at a different price. '' when they match (within $1 or 0.5%).
 * Without this, a card reading "$4,044 total" filled at $4,180 with nothing saying why.
 */
export function fillNote(cardTotal, setAside) {
  const c = Number(cardTotal), s = Number(setAside);
  if (!(c > 0) || !(s > 0)) return '';
  const d = s - c;
  if (Math.abs(d) < Math.max(1, 0.005 * c)) return '';
  const $ = (x) => `$${Math.round(x).toLocaleString('en-US')}`;
  return `That's ${$(Math.abs(d))} ${d > 0 ? 'more' : 'less'} than the card's ${$(c)}: prices are re-read from the latest quotes when you trade.`;
}

/**
 * Practice cash set aside for share buys waiting for the open (cash minus buying power). The header's "Cash" is the
 * whole balance; tickets check the spare part, so say how much is held. 0 when nothing is (under 50 cents).
 */
export function heldForOrders(account) {
  const cash = Number(account?.cash_balance), bp = Number(account?.buying_power);
  if (!Number.isFinite(cash) || !Number.isFinite(bp)) return 0;
  // Margin set aside for a practice short isn't waiting for the open, so it's left out here (shown on its own line).
  const held = cash - bp - (Number(account?.short_margin) || 0);
  return held >= 0.5 ? held : 0;
}

/**
 * A sale: mode 'pct' (any % of the position) or 'usd' (about that many dollars of it). Rounds shares down;
 * sells everything when under $1 would be left (the server does the same).
 */
export function sellPlan(position, mode, raw) {
  const held = Number(position?.quantity) || 0;
  const px = Number(position?.current_price) || 0;
  const n = parseAmount(raw);
  let qty = 0;
  if (mode === 'pct') qty = n >= 100 ? held : floorShares(held * (n / 100));
  else qty = n > 0 && px > 0 ? floorShares(n / px) : 0;
  if (qty > 0 && (qty >= held || (held - qty) * px < 1)) qty = held;
  const all = qty > 0 && qty >= held;
  return {
    qty, all, value: qty * px, left: held - qty,
    pctOfPosition: held > 0 ? (qty / held) * 100 : 0,
    tooMuch: (mode === 'usd' && n > held * px + 0.005) || (mode === 'pct' && n > 100),
  };
}

const NICE = [1, 1.5, 2, 2.5, 3, 4, 5, 6, 7.5, 10];
/** The smallest "round" number at or above x (1, 1.5, 2, 2.5, 3, 4, 5, 6, 7.5 times a power of ten). */
export function niceUp(x) {
  if (!(x > 0)) return 0;
  const p = 10 ** Math.floor(Math.log10(x));
  const m = x / p;
  return Number((NICE.find((s) => s >= m - 1e-9) * p).toPrecision(6));
}

/**
 * Quick picks for a contract ticket sized in dollars or % of account, scaled to what one contract costs, so the
 * first pick always buys one and the rest buy at least 2, 3 and 5. Fixed $100-$1,000 picks bought nothing on a TSLA
 * Close Call ($886 or $1,111 a contract). Falls back to `fallback` when the cost (or, for %, the account) isn't known.
 * With `cash` (spare practice cash) known, picks after the first that would spend more than it are left out: a
 * $19,118 protective put on a $100,000 account with $95,000 spare offered "$100,000" / "100%", which bought 5
 * contracts ($95,590) that the ticket then refused as more than the spare cash. The first pick always stays, so the
 * ticket still shows what one contract costs.
 */
export function contractPicks(perContract, { accountValue = 0, cash = null, fallback = { usd: [], pct: [] } } = {}) {
  if (!(perContract > 0)) return fallback;
  const mult = [1, 2, 3, 5];
  const spare = cash != null && Number.isFinite(Number(cash)) ? Number(cash) : null;
  const fits = (dollars, i) => i === 0 || spare == null || dollars <= spare + 0.005;
  const dedup = (a) => a.filter((v, i) => v > 0 && a.indexOf(v) === i);
  const usd = dedup(mult.map((k) => niceUp(perContract * k))).filter((v, i) => fits(v, i));
  const pct = accountValue > 0
    ? dedup(mult.map((k) => Math.min(100, niceUp((perContract * k * 100) / accountValue))))
      .filter((v, i) => fits((accountValue * v) / 100, i))
    : fallback.pct;
  return { usd, pct };
}
