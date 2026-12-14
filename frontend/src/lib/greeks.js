// Greeks of open practice options trades (backend practice_options._greeks: Black-Scholes on the same spot, vols,
// dividends and expiry the Portfolio's marks use, already scaled to the trade's contracts). Pure, so it's tested.

// "+$12", "−$3.40", "$0": dollars with a sign, cents only under $100.
export const signedUsd = (x) => {
  const a = Math.abs(x);
  const r = a >= 100 ? Math.round(a) : Math.round(a * 100) / 100;
  if (r === 0) return '$0';
  const s = a >= 100 ? r.toLocaleString('en-US') : r.toFixed(2);
  return `${x > 0 ? '+' : '−'}$${s}`;
};

const signedNum = (x, d = 0) => {
  const r = Number(Number(x).toFixed(d));
  return `${r > 0 ? '+' : r < 0 ? '−' : ''}${Math.abs(r).toFixed(d)}`;
};

// Plain-words rows for one open trade: what each Greek means for this trade's value today. fixedVol: the trade is
// marked at the vols it opened at (marks source other than 'today'), so a change in implied volatility moves a real
// trade by vega but not the value shown here: the vega row says so rather than promise a move that won't show.
export function greeksRows(g, ticker, fixedVol = false) {
  if (!g) return [];
  const d = Number(g.delta) || 0, ga = Number(g.gamma) || 0, th = Number(g.theta) || 0, ve = Number(g.vega) || 0;
  const sh = Math.abs(Math.round(d));
  // The explanation uses the delta itself (23.4 shares, +$23.40), not the rounded count in the label.
  const shTxt = Math.abs(d) >= 100 ? Math.round(Math.abs(d)).toLocaleString('en-US') : Math.abs(d).toFixed(1);
  const gd = Math.abs(ga) >= 10 ? 0 : Math.abs(ga) >= 1 ? 1 : 2;
  return [
    { k: 'Delta', v: `${signedNum(d)} sh`, t: sh === 0
      ? `About neutral: a $1 move in ${ticker} changes it by less than 50 cents.`
      : `Moves like ${d < 0 ? 'being short' : 'owning'} ${shTxt} shares: about ${signedUsd(d)} if ${ticker} rises $1.` },
    { k: 'Gamma', v: signedNum(ga, gd), t: `Delta changes by about ${Math.abs(ga).toFixed(gd)} shares for each $1 ${ticker} moves${ga < -0.005 ? ', against you' : ''}.` },
    { k: 'Theta', v: `${signedUsd(th)}/day`, t: th < 0
      ? `Time decay: about ${signedUsd(th)} a day if ${ticker} and volatility stay put.`
      : `Time works for you: about ${signedUsd(th)} a day if ${ticker} and volatility stay put.` },
    { k: 'Vega', v: signedUsd(ve), t: fixedVol
      ? `A real trade would change about ${signedUsd(ve)} if implied volatility rose 1 point${ve < 0 ? ' (gain if it fell)' : ''}. This one is marked at the volatility it opened at, so that won't show here.`
      : `About ${signedUsd(ve)} if implied volatility rises 1 point${ve < 0 ? ' (you gain if it falls)' : ''}.` },
  ];
}

// All open (not settling) options trades together. Delta is summed as dollars of stock (shares x each stock's price),
// since shares of different stocks don't add; theta and vega are dollars and add as they are (vega: every implied
// volatility up 1 point at once). null with fewer than 2 trades, where the trade's own panel already says it.
export function bookGreeks(opts) {
  const live = (opts || []).filter((o) => !o.settling && o.greeks && Number(o.spot) > 0);
  if (live.length < 2) return null;
  let dollarDelta = 0, theta = 0, vega = 0;
  for (const o of live) {
    dollarDelta += Number(o.greeks.delta) * Number(o.spot);
    theta += Number(o.greeks.theta) || 0;
    vega += Number(o.greeks.vega) || 0;
  }
  const fixed = live.filter((o) => o.marks?.source !== 'today').length;
  return { n: live.length, dollarDelta: Math.round(dollarDelta), theta: Math.round(theta * 100) / 100, vega: Math.round(vega * 100) / 100, fixed };
}

export function bookGreeksText(b) {
  if (!b) return '';
  const dd = Math.abs(b.dollarDelta);
  const stock = dd < 50 ? 'barely move with their stocks' : `move like ${b.dollarDelta < 0 ? 'being short' : 'owning'} about $${dd.toLocaleString('en-US')} of their stocks`;
  return `Your ${b.n} options trades together ${stock}; time changes them by about ${signedUsd(b.theta)} a day; `
    + `and if every implied volatility rose 1 point they'd change by about ${signedUsd(b.vega)}`
    + (!b.fixed ? '.' : b.fixed === b.n ? ' on real trades (these are marked at the volatilities they opened at, so it won\'t show here).'
      : ` on real trades (${b.fixed} of these ${b.fixed === 1 ? 'is' : 'are'} marked at the volatility ${b.fixed === 1 ? 'it' : 'they'} opened at, so ${b.fixed === 1 ? 'its' : 'their'} part won't show here).`);
}
