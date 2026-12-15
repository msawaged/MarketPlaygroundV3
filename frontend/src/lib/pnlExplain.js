// "Where the gain came from" for an open practice options trade (backend practice_options.pnl_explain, 2026-12-15):
// the gain since the open, re-priced in steps (time, then the stock's move, then volatility), plus dividends on the
// trade's shares. The rows add up to the gain the Portfolio shows, to the cent.
const money = (v) => {
  const r = Number((Number(v) || 0).toFixed(2));
  return `${r >= 0 ? '+' : '−'}$${Math.abs(r).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
};
const px = (v) => `$${Number(v).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

export function explainRows(e, ticker, marksSource) {
  if (!e) return null;
  const days = Number(e.days) || 0;
  const moved = Number(e.spot) - Number(e.open_spot);
  const rows = [
    {
      k: 'stock',
      label: Math.abs(moved) < 0.005 ? `${ticker} unchanged at ${px(e.spot)}` : `${ticker} ${moved > 0 ? 'up' : 'down'} from ${px(e.open_spot)} to ${px(e.spot)}`,
      v: e.stock,
    },
    { k: 'time', label: days === 0 ? 'Time (opened today)' : `Time: ${days} day${days === 1 ? '' : 's'} closer to expiry`, v: e.time },
  ];
  if (marksSource === 'today') rows.push({ k: 'vol', label: 'Implied volatility since it opened', v: e.vol });
  if (Math.abs(Number(e.dividends) || 0) >= 0.005) rows.push({ k: 'dividends', label: 'Dividends on its shares', v: e.dividends });
  if (Math.abs(Number(e.rest) || 0) >= 0.005) rows.push({ k: 'rest', label: 'Rounding and the rest', v: e.rest });
  return rows.map((r) => ({ ...r, text: money(r.v) }));
}

export function explainSummary(e) {
  if (!e) return '';
  const parts = [['stock', e.stock], ['time', e.time]].filter(([, v]) => Math.abs(Number(v) || 0) >= 0.005);
  // whole dollars, each part kept on one line (non-breaking space), so the folded title stays short on a phone
  const whole = (v) => { const r = Math.round(Number(v) || 0); return `${r >= 0 ? '+' : '−'}$${Math.abs(r).toLocaleString('en-US')}`; };
  return parts.map(([k, v]) => `${k}\u00a0${whole(v)}`).join(' · ');
}

export function explainNote(e, marksSource) {
  if (!e) return '';
  const days = Number(e.days) || 0;
  const vol = marksSource === 'today'
    ? "then each strike's implied volatility moving from when it opened to today's"
    : 'with no step for volatility: this trade is marked at the volatilities it opened at, so a change in them doesn\'t show in its value';
  // A trade looked at right after it opened usually hasn't moved: say so rather than "a move from $185.00 to $185.00".
  const still = Math.abs(Number(e.spot) - Number(e.open_spot)) < 0.005;
  const first = days > 0
    ? `first ${days} day${days === 1 ? '' : 's'} passing at the opening price (${px(e.open_spot)}) and volatilities, then ${still ? `the stock's move (none: still ${px(e.spot)})` : `the stock's move to ${px(e.spot)}`}, `
    : still ? `the stock's move (none yet: still at its opening price, ${px(e.spot)}), ` : `the stock's move from ${px(e.open_spot)} to ${px(e.spot)}, `;
  return `Re-priced in steps with the same model as the trade's value: ${first}${vol}.${still ? '' : ' The order matters a little: after a big move, how much time costs depends on where the stock is.'}`;
}

// The panel's title: "gain" or "loss" by the sign of the total, and neutral wording while it's still even (a trade
// opened minutes ago would otherwise read "Where the gain came from" above +$0.00).
export function explainTitle(e) {
  const t = Number(e?.total) || 0;
  return t > 0.004 ? 'Where the gain came from' : t < -0.004 ? 'Where the loss came from' : 'Where a gain or loss would come from';
}

export { money as explainMoney };
