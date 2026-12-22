// How this person likes to trade (shares vs options, and what matters most). Kept on this device.
const KEY = 'mp_prefs';

export function getPrefs() {
  try { return JSON.parse(localStorage.getItem(KEY) || 'null'); } catch { return null; }
}

export function setPrefs(p) {
  try { localStorage.setItem(KEY, JSON.stringify(p)); } catch { /* private mode */ }
}

export const INSTRUMENTS = [
  { id: 'shares', label: 'Shares & funds', hint: 'Simple: own a piece of the company' },
  { id: 'auto', label: 'Let the AI pick', hint: 'Shares first, options when they fit better' },
  { id: 'options', label: 'Options', hint: 'More ways to win, more to learn' },
];

export const GOALS = [
  { id: 'upside', label: 'Biggest upside', hint: 'Make the most if I’m right' },
  { id: 'limited', label: 'Limit my risk', hint: 'Know my worst case up front' },
  { id: 'income', label: 'Earn income', hint: 'Get paid while I wait' },
  { id: 'protect', label: 'Protect what I own', hint: 'Insurance for shares I have' },
];

function baseLabel(p) {
  if (!p || p.instrument === 'auto' || !p.instrument) return 'Shares first, AI picks';
  if (p.instrument === 'shares') return 'Shares & funds';
  const g = GOALS.find((x) => x.id === p.goal);
  return `Options${g ? ` · ${g.label}` : ''}`;
}

const SPAN = { 30: '1 month', 90: '3 months', 180: '6 months', 365: '1 year' };

export function prefsLabel(p) {
  const bits = [baseLabel(p)];
  if (p?.budget_usd) bits.push(`$${Number(p.budget_usd).toLocaleString()}`);
  if (p?.horizon_days) bits.push(SPAN[p.horizon_days] || `${p.horizon_days} days`);
  return bits.join(' · ');
}

/**
 * Options expire on the standard monthly dates, and the card takes the first one on or after the time asked for
 * (backend strategy.pick_expiry), so "1 month" on Dec 20 is a Feb 19 option, 61 days out. This says so on the card
 * when the gap is over a week, or '' when there's nothing to explain. Dates are 'YYYY-MM-DD'.
 */
// With "AI decides" the time comes from the AI's reading of the belief (beliefs.horizon_days: mostly 180, also 90,
// 120, 365, 540, 730), so the card says it read it rather than "You said". Under 30 days the floor
// (strategy.MIN_DAYS_TO_EXPIRY) sets the date, not the belief's time.
const MIN_DAYS = 30;
function spanText(d) {
  if (SPAN[d]) return SPAN[d];
  if (d % 365 === 0) return `${d / 365} years`;
  if (d % 30 === 0) return `${d / 30} months`;
  if (d % 7 === 0) return d === 7 ? '1 week' : `${d / 7} weeks`;
  return `${d} days`;
}

export function expiryNote(horizonDays, from, expiration, { read = false } = {}) {
  const day = (d) => Date.parse(`${String(d || '').slice(0, 10)}T00:00:00Z`);
  const days = Math.round((day(expiration) - day(from)) / 86400000);
  if (!(horizonDays > 0) || !Number.isFinite(days)) return '';
  const floor = Math.max(horizonDays, MIN_DAYS);
  if (days - floor <= 7) return '';
  const span = spanText(horizonDays);
  const lead = read ? `We read your belief as about ${span}` : `You said ${span}`;
  if (horizonDays < MIN_DAYS) return `${lead}; this expires in ${days} days. Options here are never shorter than ${MIN_DAYS} days, and we use the standard monthly expirations, so this is the first one at least ${MIN_DAYS} days out.`;
  return `${lead}; this expires in ${days} days. We use the standard monthly expirations and take the first one at least ${span} out, so it can't run out before your time is up.`;
}

/**
 * The amount the person said they want to put in, when the belief itself says so ("..., I have $3,000", "invest 2k",
 * "$500 to spend"), so the "How much?" step starts from it instead of "Not sure" (live: "AI chip demand will keep
 * rising over the next 2 weeks, I have $3,000" got cards for one $1,181 contract, never sized to the $3,000).
 * Only with a word that makes it a budget and a "$", "dollars", "bucks" or "k": a price or market-size claim
 * ("NVDA hits $250", "a $5 trillion company", "with $100 oil") is not one. Returns whole dollars, or 0.
 */
const AMT = String.raw`\$\s?(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s*(k|thousand)?(?![\w.,]*\s*(?:%|percent|trillion|billion|million|bn|mn)\b)(?!\s*(?:a|per)\s+share)|(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s*(?:(k|thousand)\s*(?:dollars|bucks|usd)?|(?:dollars|bucks|usd))\b`;
const BEFORE = new RegExp(String.raw`\b(?:i\s+(?:have|had|got|can\s+(?:spare|spend|put|invest|risk|use)|want\s+to\s+(?:put|invest|spend|risk|use)|ll\s+(?:put|invest|spend|risk|use))|i'(?:ve\s+got|ll\s+(?:put|invest|spend|risk|use))|invest(?:ing)?|put(?:ting)?(?:\s+in)?|spend(?:ing)?|risk(?:ing)?|budget(?:\s+(?:of|is))?|bet(?:ting)?)\s+(?:about\s+|around\s+|roughly\s+|up\s+to\s+|only\s+|just\s+)?(?:${AMT})`, 'i');
const AFTER = new RegExp(String.raw`(?:${AMT})\s+(?:to\s+(?:invest|spend|put|play\s+with|risk|bet|trade)|budget)\b`, 'i');

export function budgetFromText(text) {
  const s = String(text || '');
  const m = s.match(BEFORE) || s.match(AFTER);
  if (!m) return 0;
  const num = m[1] ?? m[3];
  const k = m[2] ?? m[4];
  const n = Number(String(num).replace(/,/g, '')) * (k ? 1000 : 1);
  return Number.isFinite(n) && n >= 10 ? Math.round(n) : 0;
}
