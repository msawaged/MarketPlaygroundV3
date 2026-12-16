// "Past market falls" on the Portfolio's risk card (backend risk.stress, 2026-12-16): today's holdings put through three
// big S&P 500 falls of the past five years, all at once (a historical stress scenario, as a risk desk runs one).
// Display only.

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const parts = (iso) => String(iso || '').slice(0, 10).split('-').map(Number);
// U+2060 keeps a sign on the same line as its amount on a narrow phone
const sign = (x) => (x < 0 ? '−⁠' : x > 0 ? '+⁠' : '');

// "Feb 19 – Apr 8, 2025" (one year) or "Dec 1, 2021 – Jan 5, 2022"
export function stressWhen(start, end) {
  const [y1, m1, d1] = parts(start);
  const [y2, m2, d2] = parts(end);
  if (!(y1 && y2)) return '';
  return y1 === y2 ? `${MONTHS[m1 - 1]} ${d1} – ${MONTHS[m2 - 1]} ${d2}, ${y2}`
    : `${MONTHS[m1 - 1]} ${d1}, ${y1} – ${MONTHS[m2 - 1]} ${d2}, ${y2}`;
}

export function stressPct(p) {
  const v = Math.round(Number(p) * 10) / 10;
  return `${sign(v)}${Math.abs(v).toFixed(1)}%`;
}

export function stressUsd(x) {
  const v = Math.round(Number(x));
  return `${sign(v)}$${Math.abs(v).toLocaleString('en-US')}`;
}

export function stressRows(list) {
  return (list || []).map((s) => ({
    key: s.key, label: s.label, when: stressWhen(s.start, s.end), spy: stressPct(s.spy_pct),
    usd: stressUsd(s.usd), pct: stressPct(s.pct), tone: s.usd < 0 ? 'down' : s.usd > 0 ? 'up' : 'flat',
  }));
}

// Tickers that didn't trade at the start or end of a period, across all periods (moved by their beta instead).
export function stressByBeta(list) {
  const out = [];
  for (const s of list || []) for (const t of s.by_beta || []) if (!out.includes(t)) out.push(t);
  return out;
}

export function stressNote(list, withOptions) {
  if (!list?.length) return null;
  const late = stressByBeta(list);
  return 'Past market falls: each period from the S&P 500\'s closing peak to its low, applied to what you hold now all at once '
    + '(a historical stress test), each stock at its own move over that period (dividends included)'
    + (late.length ? `, except ${late.join(', ')}, which didn't trade then and moves by its beta times the S&P's move` : '')
    + (withOptions ? '. Options are repriced in full at the moved price with today\'s volatilities and days left; in a real fall '
      + 'volatility usually jumps, which helps options you own and hurts ones you\'re short, and isn\'t counted here' : '')
    + '. The periods were fixed in advance, not picked to make anyone look good or bad. Past falls, not a forecast.';
}
