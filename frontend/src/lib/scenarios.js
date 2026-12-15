// "What if" grid for an open practice options trade (backend practice_options.scenarios, 2026-12-15): the trade's gain
// since it opened if the stock were at a few prices, re-priced in full (not from the Greeks), today and at expiration.
// Moves are sized to the trade's own volatility (about half, one and two standard deviations to expiration).
const whole = (v) => {
  const r = Math.round(Number(v) || 0);
  return `${r > 0 ? '+' : r < 0 ? '−' : ''}$${Math.abs(r).toLocaleString('en-US')}`;
};
const glue = (t) => t.replace(/([+−])\$/g, '$1\u2060$'); // a line may not break between a sign and its amount
const px = (v) => `$${Number(v).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const pctTxt = (m) => {
  const p = Math.round(Number(m) * 1000) / 10;
  return p === 0 ? 'Now' : `${p > 0 ? '+' : '−'}${Math.abs(p)}%`;
};
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const day = (iso) => {
  const [y, m, d] = String(iso).slice(0, 10).split('-').map(Number);
  return `${MONTHS[m - 1]} ${d}, ${y}`;
};

export function scenarioRows(sc) {
  if (!sc?.rows?.length) return null;
  return sc.rows.map((r) => ({
    key: String(r.move),
    move: pctTxt(r.move),
    price: px(r.price),
    now: whole(r.now),
    expiry: whole(r.expiry),
    nowV: Number(r.now) || 0,
    expiryV: Number(r.expiry) || 0,
    here: Number(r.move) === 0,
  }));
}

// Folded title: the gain today at the one-standard-deviation-ish moves either way (the middle pair of moves).
export function scenarioSummary(sc) {
  const rows = sc?.rows || [];
  if (rows.length < 3) return '';
  const k = rows.length >= 5 ? 1 : 0; // the second-largest move down (about one standard deviation), mirrored up
  const down = rows[k];
  const up = rows[rows.length - 1 - k];
  return `${pctTxt(down.move)} ${whole(down.now)} · ${pctTxt(up.move)} ${whole(up.now)}`;
}

// The expiry column names its year unless it's this year: on Dec 15, 2026 "At expiry, Dec 17" reads as two days away
// for a December 2027 option.
export function scenarioHeads(sc, ticker, today = new Date()) {
  const sameYear = String(sc.expiration).slice(0, 4) === String(today.getFullYear());
  const d = day(sc.expiration);
  return { price: `${ticker} at`, now: 'If today', expiry: `At expiry, ${sameYear ? d.replace(/, \d{4}$/, '') : d}` };
}

export function scenarioVolLine(sc, marksSource) {
  if (!sc || sc.vol_up == null) return '';
  const pts = Math.round((Number(sc.vol_shift) || 0.05) * 100);
  const base = glue(`If every strike's implied volatility rose ${pts} points today: ${whole(sc.vol_up)}; if it fell ${pts}: ${whole(sc.vol_down)}.`);
  return marksSource === 'today' ? base
    : `${base} That's what a real trade would feel; this one is marked at the volatilities it opened at, so its value shown here won't move with them.`;
}

export function scenarioNote(sc, ticker) {
  if (!sc) return '';
  const sd = Math.round((Number(sc.sd) || 0) * 1000) / 10;
  const parts = [
    `Gain since it opened, all contracts, with the whole trade re-priced on the same model as its value (Greeks are slopes at today's price and miss the curve).`,
    `"If today": ${ticker} jumps there now and each strike keeps today's volatility. "At expiry": ${sc.mixed_expiry ? 'each option expiring that day is worth what exercising pays at that close, and the later ones are still priced by the model' : 'each option is worth what exercising pays at that close'}${Number(sc.later_divs) ? `, plus ${whole(sc.later_divs).replace('+', '')} of dividends its shares would still be paid by then` : ''}.`,
    `The moves are sized to the trade: about half, one and two standard deviations of ${ticker} to ${day(sc.expiration)} (one is about ${sd}%, from its implied volatility), not odds or a forecast.`,
  ];
  if (sc.mixed_expiry) parts.push('Its options expire on different days; "At expiry" is the first of them.');
  return parts.join(' ');
}
