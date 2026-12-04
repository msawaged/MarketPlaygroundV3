// The "Image" share for a call on My beliefs: the same numbers the card shows, nothing extra.
// Headline = the call's own score (b.call: the idea's theme vs the S&P 500, the "✓ Your call is playing out" chip),
// not a separate average of the picks, so the picture never shows a number the card doesn't. Picks made on the
// latest trading day read "new", as on the card. No image until the call itself has a score.

const pts = (v) => `${v >= 0 ? '+' : ''}${(v * 100).toFixed(1)} pts`;

// A pick has a score once it was made before `asOf` (the backend's today); same-day picks read "new".
export function scoredPick(p, asOf) {
  return p.vs_spy != null && !!p.entry_date && (!asOf || p.entry_date < asOf);
}

export function canShareImage(b, asOf) {
  return !!b.call && b.call.vs_spy != null && b.picks.some((p) => scoredPick(p, asOf));
}

/** The shareCard() input for belief `b` (from /v4/my_beliefs), or null when there's nothing scored to show. */
export function callShareCard(b, asOf, now = Date.now(), host = '') {
  if (!canShareImage(b, asOf)) return null;
  const v = b.call.vs_spy;
  const days = Math.max(1, Math.floor((now - new Date(b.created_at).getTime()) / 86400000));  // as the card's "9 days ago"
  const inDays = `in ${days} day${days === 1 ? '' : 's'}`;
  // when the call is measured by a sector fund that isn't one of the picks, say so (else a red headline over green
  // picks looks wrong)
  const by = b.call.measured_by;
  const fund = by && by !== 'your picks' && !b.picks.some((p) => p.ticker === by) ? by : null;
  const tail = fund ? `, measured by ${fund}` : '';
  return {
    kicker: 'My call, so far',
    belief: b.text,
    headline: b.direction === 'volatile'
      ? `Moved ${(Math.abs(v) * 100).toFixed(1)} pts ${v >= 0 ? 'more' : 'less'} than the S&P 500 ${inDays}${tail}`
      : `${pts(v)} vs the S&P 500 ${inDays}${tail}`,
    good: v >= 0,
    picks: b.picks.map((p) => {
      const s = scoredPick(p, asOf);
      return {
        ticker: p.ticker,
        label: p.direction === 'volatile' ? 'move vs S&P' : 'vs S&P 500',
        value: s ? pts(p.vs_spy) : 'new',
        good: s ? p.vs_spy >= 0 : null,
      };
    }),
    url: host,
  };
}
