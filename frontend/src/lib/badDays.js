// "Bad days" on the Portfolio's risk card (backend risk.bad_days, 2026-12-15): today's holdings replayed over the past
// year in dollars, read the way a bank's risk desk reads it (historical simulation): the one-day 95% value at risk and
// the 97.5% expected shortfall, plus the single worst day. Display only.

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const usd = (x) => `$${Math.round(Math.abs(x)).toLocaleString('en-US')}`;
// U+2060 keeps the sign on the same line as the amount on a narrow phone
const loss = (x) => (Math.round(x) > 0 ? `−\u2060${usd(x)}` : Math.round(x) < 0 ? `+\u2060${usd(x)}` : '$0');
const share = (p) => `${Math.abs(p) < 0.995 ? Math.abs(p).toFixed(2) : Math.abs(p).toFixed(1)}%`;

// "Apr 4, 2026" (the past year spans two calendar years, so the year is always named).
export function dayText(iso) {
  const [y, m, d] = String(iso || '').slice(0, 10).split('-').map(Number);
  return y && m && d ? `${MONTHS[m - 1]} ${d}, ${y}` : String(iso || '');
}

export function badDaysLine(b) {
  if (!b || !b.days) return null;
  const oneIn = (lvl) => Math.round(1 / (1 - lvl));
  if (b.var_usd <= 0) {
    return `Over the past ${b.days} trading days, today's mix would have lost money on fewer than 1 day in ${oneIn(b.var_level)}. `
      + `Its worst day was ${dayText(b.worst_day)}: ${loss(b.worst_usd)}.`;
  }
  return `On ${b.var_rank} of the past ${b.days} trading days (1 in ${oneIn(b.var_level)}), today's mix would have lost `
    + `${usd(b.var_usd)} or more in a day (${share(b.var_pct)} of your account). The worst ${b.es_n} (1 in ${oneIn(b.es_level)}) `
    + `lost ${usd(b.es_usd)} on average, and the worst day (${dayText(b.worst_day)}) lost ${usd(b.worst_usd)}.`;
}

export function badDaysNote(b, withOptions) {
  if (!b || !b.days) return null;
  return `Bad days: a one-day ${Math.round(b.var_level * 100)}% value at risk and ${(b.es_level * 100).toFixed(1)}% expected shortfall `
    + `by historical simulation: each of the past ${b.days} trading days `
    + `(${dayText(b.first_day)} to ${dayText(b.last_day)}) replayed on what you hold now, shares at their own move that day`
    + (withOptions ? ', options repriced in full at their stock\'s move (same volatilities), not by delta' : '')
    + `. ${(b.es_level * 100).toFixed(1)}% is the level Basel's market-risk rules set for banks' expected shortfall, but banks `
    + 'measure it over 10 days or more and on a stressed period, so this one-day, past-year figure is not what a bank would report. '
    + 'It only knows the past year: a calm year understates the tail, and it can\'t see a day worse than any in it.';
}
