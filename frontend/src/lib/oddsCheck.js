// "Do the market's odds mean what they say?" Words for the scorecard's odds_check (backend yesno.odds_check).
// Each graded question is read from the side the market favoured (a 40% YES is a 60% NO). Questions that close on
// the same day share one market move, so the backend's verdict counts each closing day once.
const pc = (p) => `${Math.round(Number(p || 0) * 100)}%`;
// The gap as the reader would work it out from the two rounded percentages shown, so the numbers add up.
const gapPts = (x) => Math.round(Number(x.won || 0) * 100) - Math.round(Number(x.odds || 0) * 100);
const pts = (g) => `${Math.abs(g)} point${Math.abs(g) === 1 ? '' : 's'}`;

export function oddsCheckText(check, minDays = 5) {
  const o = check && check.overall;
  if (!o || !o.n) return null;
  const q = `${o.n.toLocaleString()} graded question${o.n === 1 ? '' : 's'}`;
  const d = `${o.days} closing day${o.days === 1 ? '' : 's'}`;
  const head = `On ${q} (${d}), the side the market favoured had ${pc(o.odds)} odds on average and won ${pc(o.won)} of the time.`;
  let verdict;
  let tone = 'neutral';
  if (o.verdict === 'too_early') {
    verdict = `Too early to say whether that gap is real: questions closing on the same day share one market move, so each day counts once and the check waits for ${minDays} days (${o.days} so far).`;
  } else if (o.verdict === 'fits') {
    verdict = 'That is within what luck would explain (each closing day counted once): so far the odds have meant about what they say.';
  } else if (o.verdict === 'favourites_won_more') {
    tone = 'notable';
    verdict = `Favourites won ${pts(gapPts(o))} more often than their odds said, more than luck would explain even counting each closing day once. So the odds have been too close to 50/50. A known reason: option prices usually build in bigger swings than stocks then make (implied volatility above what follows), which pulls the odds toward 50/50. But ${o.days} days is a short record and a few strong market days can do this too, so it's a first look, not a rule to trade on.`;
  } else if (o.verdict === 'favourites_won_less') {
    tone = 'notable';
    verdict = `Favourites won ${pts(gapPts(o))} less often than their odds said, more than luck would explain even counting each closing day once: the odds have been too sure. ${o.days} days is a short record, so it's a first look, not a rule to trade on.`;
  }
  const rows = (check.bands || []).map((b) => ({
    band: b.band,
    n: b.n,
    odds: pc(b.odds),
    won: pc(b.won),
    gap: gapPts(b),
    luck: b.verdict === 'too_early' ? 'too few days' : b.verdict === 'fits' ? 'within luck' : 'past luck',
  }));
  return { head, verdict, tone, rows };
}
