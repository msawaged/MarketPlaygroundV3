// What an open practice options trade's marks are (backend practice_options.mark_legs, 2026-12-08): one plain line
// under the trade in the Portfolio, so nobody reads a model value as a quote. 'today' = each strike at its listed
// implied vol now (a change in volatility shows in the gain); 'opened' = the per-strike vols it opened at (no usable
// quote for every strike right now); 'one_vol' = one vol for every leg, as opened; 'close_call' = a Close Call spread.
const pct = (v) => `${(Number(v) * 100).toFixed(1)}%`;
const mean = (xs) => xs.reduce((a, b) => a + b, 0) / xs.length;
const strike = (x) => `$${Number(x).toLocaleString('en-US', { minimumFractionDigits: Number.isInteger(Number(x)) ? 0 : 2, maximumFractionDigits: 2 })}`;

export function marksText(marks, pricingVol) {
  if (!marks || !marks.source) return null;
  const legs = (marks.legs || []).filter((l) => l.vol != null);
  const still = 'so only the stock\'s move and time show in the gain, not a change in volatility';
  if (marks.source === 'close_call') {
    return 'Marked at the volatilities it opened at, not re-read from quotes: two strikes this close, read from quotes, would swing the price more than the market did. It settles on the close on expiration day.';
  }
  if (marks.source === 'one_vol') {
    return pricingVol ? `Marked at one volatility for every strike, the ${pct(pricingVol)} it opened at, ${still}.` : null;
  }
  if (!legs.length) return null;
  const one = legs.length === 1;
  const name = one ? `the ${strike(legs[0].strike)} ${String(legs[0].type || '').toLowerCase()}'s` : "each strike's";
  if (marks.source === 'opened') {
    const v = one ? pct(legs[0].vol) : `avg ${pct(mean(legs.map((l) => l.vol)))}`;
    return `Marked at ${name} implied volatility from when it opened (${v}): there's no usable quote for every strike right now, ${still}.`;
  }
  // today
  const now = mean(legs.map((l) => l.vol));
  const was = legs.every((l) => l.open_vol != null) ? mean(legs.map((l) => l.open_vol)) : null;
  const v = one ? pct(now) : `avg ${pct(now)}`;
  let then = '';
  if (was != null) {
    const d = (now - was) * 100;
    then = Math.abs(d) < 0.05 ? ', the same as when it opened' : `, ${pct(was)} when it opened, ${d > 0 ? 'up' : 'down'} ${Math.abs(d).toFixed(1)} pts`;
  }
  // vols read allowing for dividends (backend vol_with_dividends, legs with "div"): not the quote's own figure
  const divs = legs.some((l) => l.div) ? ', read from listed prices allowing for dividends' : '';
  return `Marked at ${name} ${divs ? '' : 'listed '}implied volatility today (${v}${then}${divs}), so a change in volatility shows in the gain, as well as the stock's move and time.`;
}
