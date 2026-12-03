// What an expired practice options trade settled at, in words: the stock's expiration-day close, and for a Close
// Call whether that close answered YES or NO (and why the trade can pay part when it closed between its strikes).
const money = (v) => `$${Number(v).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const strike = (k) => { const n = Number(k); return Number.isInteger(n) ? `$${n}` : money(n); };
const day = (iso) => new Date(`${String(iso).slice(0, 10)}T12:00:00`).toLocaleDateString('en-US', { month: 'short', day: 'numeric' });

export function settleNote(t) {
  if (!t || !t.expired || t.settle_price == null || !t.expiration) return null;
  const px = Number(t.settle_price);
  const cc = /^Close Call: (YES|NO) \S+ > \$([\d,.]+)/.exec(t.structure || '');
  if (!cc) return `Settled at ${t.ticker}'s ${day(t.expiration)} close, ${money(px)}.`;
  const level = Number(cc[2].replace(/,/g, ''));
  const answer = px > level ? 'YES' : 'NO';
  let s = `${t.ticker} closed at ${money(px)} on ${day(t.expiration)}, ${px > level ? 'above' : px < level ? 'below' : 'right at'} the ${strike(level)} line, so ${answer} was right.`;
  const ks = (t.legs || []).filter((l) => l.instrument === 'option').map((l) => Number(l.strike_price));
  if (ks.length === 2) {
    const [lo, hi] = [Math.min(...ks), Math.max(...ks)];
    if (px > lo && px < hi) s += ` It closed between the trade's ${strike(lo)} and ${strike(hi)} strikes, where it pays part, not all or nothing.`;
  }
  return s;
}
