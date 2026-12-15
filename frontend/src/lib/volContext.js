// "Implied vs how it's moved" on live option cards (backend strategy.vol_context, 2026-12-15): the at-the-money implied
// volatility the card is priced at, beside the stock's own past 20- and 60-day volatility, the typical move each
// prices to expiry, and what that means for this trade (by the sign of its vega). Display only.

const pct = (x) => `${Math.round(x * 100)}%`;
const pct1 = (x) => `${(x * 100).toFixed(1)}%`;
const money = (x) => `$${x >= 100 ? Math.round(x).toLocaleString('en-US') : x.toFixed(2)}`;
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

// "Jan 15", or "Jan 15, 2027" when the expiry isn't in the year of `today` (YYYY-MM-DD strings).
export function shortDate(iso, today) {
  const [y, m, d] = String(iso).slice(0, 10).split('-').map(Number);
  if (!y || !m || !d) return String(iso);
  const ty = Number(String(today || '').slice(0, 4));
  return `${MONTHS[m - 1]} ${d}${ty && ty !== y ? `, ${y}` : ''}`;
}

export function volTitle(vc) {
  return `options ${pct(vc.implied)} · past 60 days ${pct(vc.past60)}`;
}

export function volTiles(vc) {
  return [
    { k: 'Options price in', v: pct(vc.implied), s: 'a year, at the money' },
    vc.past20 ? { k: 'Past 20 days', v: pct(vc.past20), s: 'how much it moved' } : null,
    { k: 'Past 60 days', v: pct(vc.past60), s: 'how much it moved' },
  ].filter(Boolean);
}

// The typical (one standard deviation) move to expiry each volatility prices, with the price range.
export function volMoveLine(vc, ticker, today) {
  const lo = vc.price * (1 - vc.move_implied), hi = vc.price * (1 + vc.move_implied);
  return `By ${shortDate(vc.expiration, today)} (${vc.days} day${vc.days === 1 ? '' : 's'}), options price a typical move of `
    + `±${pct1(vc.move_implied)}, about ${money(lo)} to ${money(hi)} from ${money(vc.price)}. At its past 60 days' pace it `
    + `would be ±${pct1(vc.move_past)}.`;
}

export function volCompare(vc, ticker) {
  const r = vc.ratio;
  if (r >= 1.1) return `Options are pricing ${ticker} to move about ${r.toFixed(1)} times as much as it did over the past 60 days.`;
  if (r <= 1 / 1.1) return `Options are pricing ${ticker} to move less than it did over the past 60 days (about ${r.toFixed(1)} times as much).`;
  return `Options are pricing ${ticker} to move about as much as it did over the past 60 days.`;
}

// What the comparison means for this trade, from the sign of its vega ($ per 1 vol point, for n contracts).
export function volStance(vega, n = 1) {
  const v = (Number(vega) || 0) * n;
  const usd = `${v > 0 ? '+' : v < 0 ? '−' : ''}$${Math.abs(v) >= 100 ? Math.round(Math.abs(v)).toLocaleString('en-US') : Math.abs(v).toFixed(2)}`;
  if (Math.abs(v) < 1) return `Its vega is about $0 a point, so the level of volatility matters little to this trade: it's mostly a bet on direction.`;
  if (v > 0) return `This trade owns volatility (vega ${usd} a point): it pays today's implied level, which turns out cheap if the stock goes on to move more than that and dear if it moves less.`;
  return `This trade is short volatility (vega ${usd} a point): it collects today's implied level, which pays if the stock goes on to move less than that and costs if it moves more.`;
}

export const VOL_NOTE = 'On average implied volatility has run above the moves that followed, most of all for the index, because buyers pay extra '
  + 'for protection against big falls (the variance risk premium; Carr and Wu, 2009). It also rises ahead of known events such '
  + 'as earnings, which past moves don\'t show. Past volatility is not a forecast. Past: close-to-close daily returns, annualized; '
  + 'implied: the at-the-money option nearest the card\'s expiry.';
