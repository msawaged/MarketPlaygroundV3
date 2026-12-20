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
export function expiryNote(horizonDays, from, expiration) {
  const day = (d) => Date.parse(`${String(d || '').slice(0, 10)}T00:00:00Z`);
  const days = Math.round((day(expiration) - day(from)) / 86400000);
  if (!(horizonDays > 0) || !Number.isFinite(days) || days - horizonDays <= 7) return '';
  const span = SPAN[horizonDays] || `${horizonDays} days`;
  return `You said ${span}; this expires in ${days} days. We use the standard monthly expirations and take the first one at least ${span} out, so it can't run out before your time is up.`;
}
