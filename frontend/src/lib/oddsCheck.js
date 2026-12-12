// "Do the market's odds mean what they say?" Words for the scorecard's odds_check (backend yesno.odds_check).
// Each graded question is read from the side the market favoured (a 40% YES is a 60% NO). Questions that close on
// the same day share one market move, so the backend's verdict counts each closing day once.
const pc = (p) => `${Math.round(Number(p || 0) * 100)}%`;
// The gap as the reader would work it out from the two rounded percentages shown, so the numbers add up.
const gapPts = (x) => Math.round(Number(x.won || 0) * 100) - Math.round(Number(x.odds || 0) * 100);
const pts = (g) => `${Math.abs(g)} point${Math.abs(g) === 1 ? '' : 's'}`;
// With few closing days the clustered error rests on few independent pieces, so the backend's bar is Student's t
// with days - 1 degrees of freedom (2.18 at 13 days), not 2. Said when it rounds above 2.0, so the reader can check.
export function barNote(x) {
  const b = Number(x && x.bar);
  if (!Number.isFinite(b) || b.toFixed(1) === '2.0' || b < 2) return '';
  return `with only ${x.days} closing days, a gap has to be ${b.toFixed(1)} times its error to count, not the usual 2`;
}

export function oddsCheckText(check, minDays = 5, swing = null) {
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
    const g = gapPts(o);
    const bn = barNote(o);
    verdict = Math.abs(g) >= 3
      ? `Favourites won ${pts(g)} ${g > 0 ? 'more' : 'less'} often than their odds said, but that is within what luck would explain (each closing day counted once${bn ? `; ${bn}` : ''}): so far the odds can't be told apart from meaning what they say.`
      : `That is within what luck would explain (each closing day counted once${bn ? `; ${bn}` : ''}): so far the odds have meant about what they say.`;
  } else if (o.verdict === 'favourites_won_more') {
    tone = 'notable';
    const sv = swing && swing.verdict;
    let why;
    if (sv === 'smaller') {
      why = 'The stocks also swung less than the options priced in (below), the usual reason odds sit too close to 50/50.';
    } else if (sv === 'as_priced' || sv === 'bigger') {
      why = `The usual reason, options pricing in bigger swings than stocks then make, doesn't fit here: the stocks moved ${sv === 'bigger' ? 'further than' : 'about as far as'} the options priced in (below). So the gap came from which way the stocks moved, not how far.`;
    } else {
      why = 'A usual reason is options pricing in bigger swings than stocks then make, which pulls the odds toward 50/50; the swing check below tests that.';
    }
    verdict = `Favourites won ${pts(gapPts(o))} more often than their odds said, more than luck would explain even counting each closing day once${barNote(o) ? ` (${barNote(o)})` : ''}. So the odds have been too close to 50/50. ${why} But ${o.days} days is a short record and a few strong market days can do this too, so it's a first look, not a rule to trade on.`;
  } else if (o.verdict === 'favourites_won_less') {
    tone = 'notable';
    verdict = `Favourites won ${pts(gapPts(o))} less often than their odds said, more than luck would explain even counting each closing day once${barNote(o) ? ` (${barNote(o)})` : ''}: the odds have been too sure. ${o.days} days is a short record, so it's a first look, not a rule to trade on.`;
  }
  const rows = (check.bands || []).map((b) => ({
    band: b.band,
    n: b.n,
    odds: pc(b.odds),
    won: pc(b.won),
    gap: gapPts(b),
    luck: b.verdict === 'too_early' ? 'too few days' : b.verdict === 'fits' ? 'within luck' : 'past luck',
  }));
  return { head, verdict, tone, rows, bandsNote: bandsNote(check) };
}

// The bands are several looks at the same questions: with 3 of them, one reads "past luck" by chance far more often
// than 1 time in 20, so the backend holds each band to a stricter bar (Bonferroni, luck_bar(days, looks)). Says so,
// with both bars, so a reader can see why a band's gap can be bigger than the overall one and still be within luck.
export function bandsNote(check) {
  const bands = (check && check.bands) || [];
  const o = check && check.overall;
  const looks = Math.max(0, ...bands.map((b) => Number(b.looks) || 0));
  const bars = bands.map((b) => Number(b.bar)).filter((b) => Number.isFinite(b));
  if (looks < 2 || !bars.length) return '';
  const lo = Math.min(...bars).toFixed(1);
  const hi = Math.max(...bars).toFixed(1);
  const bar = lo === hi ? lo : `${lo} to ${hi}`;
  const ob = o && Number.isFinite(Number(o.bar)) ? Number(o.bar).toFixed(1) : null;
  return `Each band is one of ${looks} looks at the same questions, and with ${looks} looks some gap clears the usual bar by luck far more often than 1 time in 20, so a band's gap has to be ${bar} times its error to count${ob ? `, not the ${ob} the overall line uses` : ''} (the Bonferroni rule).`;
}

// "Did the stocks swing as far as the options priced in?" Words for the scorecard's swing_check (backend
// yesno.swing_check): one move per stock, closing day and day asked; ratio is the root-mean-square move over the
// priced-in one (1 = priced right), inside is the share of closes within one priced-in swing (~68% if right).
export function swingText(swing, minDays = 5) {
  if (!swing || !swing.n) return null;
  const m = `${swing.n.toLocaleString()} stock move${swing.n === 1 ? '' : 's'}`;
  const d = `${swing.days} closing day${swing.days === 1 ? '' : 's'}`;
  const pin = `±${(Number(swing.priced_in || 0) * 100).toFixed(1)}%`;
  const head = `On ${m} (${d}), the options priced in a typical swing of ${pin} by the close. The stocks' moves came out ${Number(swing.ratio).toFixed(2)} times that size, and ${pc(swing.inside)} of closes landed within one priced-in swing (about 68% would if the options had the size right).`;
  let verdict;
  let tone = 'neutral';
  if (swing.verdict === 'too_early') {
    verdict = `Too early to say: moves closing on the same day share one market, so each day counts once and the check waits for ${minDays} days (${swing.days} so far).`;
  } else if (swing.verdict === 'as_priced') {
    const bn = barNote(swing);
    verdict = `That is within what luck would explain (each closing day counted once${bn ? `; ${bn}` : ''}): so far the options have priced the size of the moves about right.`;
  } else if (swing.verdict === 'smaller') {
    tone = 'notable';
    verdict = 'The stocks swung less than the options priced in, more than luck would explain even counting each closing day once. Pricing in too much movement pulls the odds toward 50/50.';
  } else if (swing.verdict === 'bigger') {
    tone = 'notable';
    verdict = 'The stocks swung more than the options priced in, more than luck would explain even counting each closing day once. Pricing in too little movement makes the odds too sure.';
  }
  return { head, verdict, tone };
}
