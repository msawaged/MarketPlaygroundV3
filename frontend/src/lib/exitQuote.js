// What closing a practice options trade would get on the listed quotes (backend practice_options.exit_quote), shown
// beside the practice estimate when someone taps Close. Practice closes at the model's mark with no bid/ask cost; a
// real close sells what you own at the bid and buys back what you're short at the ask (the "natural" price).

import { regularHours } from './marketHours.js';

const money = (v) => `$${Math.abs(Number(v)).toLocaleString('en-US', { maximumFractionDigits: 0 })}`;
const result = (v) => `${Number(v) >= 0 ? 'a gain' : 'a loss'} of ${money(v)}`;
const strike = (k) => `$${Number(k).toLocaleString('en-US', { minimumFractionDigits: Number.isInteger(k) ? 0 : 2, maximumFractionDigits: 2 })}`;

// "get about $780" / "cost about $120" (a trade you're short on net costs money to close)
const flow = (v) => (Number(v) >= 0 ? `get about ${money(v)}` : `cost about ${money(v)}`);

export function exitQuoteLines(q) {
  if (!q) return null;
  if (!q.available) return { main: q.why || "The listed quotes couldn't be read for this trade just now.", why: '', legs: '', wide: '', source: '' };
  const indicative = q.feed === 'indicative';
  const when = q.market_open === false ? `On the last listed quotes (options trade ${regularHours()}, so these are from the last session)`
    : indicative ? 'On the latest listed quotes' : 'On the listed quotes now';
  const acts = new Set((q.legs || []).map((l) => l.action));
  const how = !acts.has('Sell') ? 'selling at the bid' : !acts.has('Buy') ? 'buying back at the ask'
    : "selling what you own at the bid and buying back what you're short at the ask";
  const main = `${when}, a real close would ${flow(q.natural)}, ${how}: `
    + `${result(q.gain_natural)}, where the practice estimate shows ${result(q.gain_mark)}. This practice close pays the estimate, with no bid/ask cost.`;
  // The gap between the two splits into crossing the bid/ask (mid - natural, never negative) and the model's estimate
  // vs the listed mid (mark - mid): the estimate is a model price, not a quote.
  const spread = Number(q.mid) - Number(q.natural), gap = Number(q.mark) - Number(q.mid);
  const cross = `crossing the bid/ask costs ${money(spread)}`;
  let why = '';
  if (Math.abs(gap) >= 1) {
    why = `At the middle of bid and ask it would ${flow(q.mid)}, ${money(gap)} ${gap > 0 ? 'worse' : 'better'} for you than the estimate (a model price, not a quote)`
      + (spread >= 1 ? `, and ${cross}.` : '.');
  } else if (spread >= 1) {
    why = `The estimate is about the listed mid; ${cross}.`;
  }
  const legs = (q.legs || []).map((l) => `${strike(l.strike)} ${l.type}${l.quantity > 1 ? ` ×${l.quantity}` : ''} ${l.bid > 0 ? `$${l.bid.toFixed(2)}` : 'no'} bid / $${l.ask.toFixed(2)} ask`).join(' · ');
  const wide = q.wide ? 'Some of these quotes are wide (no bid, or a gap of more than half the price), so a real order could fill far from either number.' : '';
  // The free feed isn't the exchanges' own best bid/ask, so the numbers are a guide, not a fill.
  const source = indicative ? "Quotes from Alpaca's free \"indicative\" option feed, which can lag and differ a little from the real market's best bid and ask." : '';
  return { main, why, legs, wide, source };
}
