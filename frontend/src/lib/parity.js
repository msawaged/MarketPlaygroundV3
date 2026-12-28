// Close Call: why YES + NO cost a little under the payout. The backend sends `pair` only when the two practice prices
// add up to the payout valued today (yesno.pair_value); otherwise nothing is said.
const money = (v) => {
  const n = Number(v || 0);
  const cents = Math.abs(Math.round(n * 100)) % 100 !== 0;
  return `$${n.toLocaleString('en-US', { minimumFractionDigits: cents ? 2 : 0, maximumFractionDigits: cents ? 2 : 0 })}`;
};

export function pairText(pair, ticker, dayLabel) {
  if (!pair || !(pair.total > 0) || !(pair.payout > 0)) return '';
  const rate = `${+(Number(pair.rate || 0) * 100).toFixed(2)}%`;
  const on = dayLabel ? ` on ${dayLabel}` : '';
  return `YES + NO cost ${money(pair.total)} together, not ${money(pair.payout)}. Wherever ${ticker} closes${on}, the two spreads pay ${money(pair.payout)} between them (between the strikes each pays part), so together they're worth that ${money(pair.payout)} paid then, valued today at the ${rate} a year every option price here uses (put-call parity).`;
}
