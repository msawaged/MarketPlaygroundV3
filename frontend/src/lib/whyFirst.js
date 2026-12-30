// "Why it's #1" on the pick card (engine.why_first): what put the #1 first when the brain's ranker orders the call.
// Honest by construction: built only from the call's own stored facts, and always with the rule's record and its limits.
import { inputLabel, ruleLabel } from './luck.js';

// What the favoured end of an input means, in plain words, for the rules that have gone live.
const ENDS = {
  rskew: {
    low: 'whose daily moves over the past 3 months had the fewest rare big jumps up (the least lottery-like)',
    high: 'whose daily moves over the past 3 months had the most rare big jumps up (lottery-like stocks have tended to lag, so it is the one to bet against)',
  },
};

const ORD = (n) => `${n}${n % 10 === 1 && n % 100 !== 11 ? 'st' : n % 10 === 2 && n % 100 !== 12 ? 'nd' : n % 10 === 3 && n % 100 !== 13 ? 'rd' : 'th'}`;
const pts = (v) => { const x = Math.round(v * 1000) / 10; return `${x >= 0 ? '+' : ''}${x.toFixed(1)}`; }; // as on /brain

/**
 * w: the pick's why_first ({kind: "rule", rule, input, favours, place, of, app_first, lift, n} | {kind: "learned"}).
 * Returns {lead, record} sentences, or null when there's nothing honest to say.
 */
export function whyFirstText(w, ticker) {
  if (!w) return null;
  if (w.kind === 'learned') {
    return { lead: 'The brain orders these ideas with a learned model, so there is no single reason this one came first.', record: 'On any single call it is often wrong.' };
  }
  if (w.kind !== 'rule' || !w.input || !(w.of >= 2) || w.place !== 1) return null;
  const end = ENDS[w.input]?.[w.favours] || `with the ${w.favours === 'high' ? 'highest' : 'lowest'} ${inputLabel(w.input)}`;
  const name = ruleLabel(w.rule);
  let lead = `The brain's research rule${name ? ` ("${name}")` : ''} puts first the idea ${end}. Of the ${w.of} ideas we found going your way, ${ticker} ranked 1st on that.`;
  lead += w.app_first ? ` Without the rule, ${w.app_first} would have been first.` : ' The app\'s own score had it first too.';
  const rec = w.lift != null && w.n > 0
    // the same practice-call record the Brain page shows under "How good is it?" (90-day checkpoint), with its caveat
    ? `On ${Number(w.n).toLocaleString('en-US')} practice calls it never saw, the rule's #1 beat the call's average idea by ${pts(Number(w.lift))} pts after 90 days. Practice calls were written in autumn 2026 as of past dates, so hindsight can flatter them, and the rule was chosen from many we tried, so part of that may be luck. On any single call it is often wrong.`
    : 'It was chosen from many rules we tried, and on any single call it is often wrong.';
  return { lead, record: rec };
}
