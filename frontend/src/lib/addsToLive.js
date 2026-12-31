// "Does anything add to today's rule?" (research.vs_live, docs/feature_ideas.md 2026-12-29). Since ranker v2 went live a
// fixed research rule puts the #1 first, so "is it new?" (vs the old app's #1) no longer answers "would it improve what
// users see now". Each other rule is set against the live rule on the same practice test calls: how often they agree,
// the head-to-head where they differ, and whether a plain 50/50 blend beats the live rule alone. Reporting only.
import { ruleLabel } from './luck.js';

export const ADDS_MIN_DIFF = 100; // disagreements needed before a verdict is given (same as "is it new?")

const pts = (v) => (Math.round(Math.abs(Number(v)) * 1000) / 10).toFixed(1);
const tOf = (x, k) => (x[k + '_t_nw'] != null ? Number(x[k + '_t_nw']) : x[k + '_t'] != null ? Number(x[k + '_t']) : null);
const pct = (v) => `${Math.round(Number(v) * 100)}%`;

/** vs: skill.luck.vs_live ({live, live_lift_eb, order, rows}). Returns null, or {live, lead, verdict, blend, rest, honest} as plain sentences. */
export function addsToLiveView(vs) {
  const rows = (vs?.rows || []).filter((r) => r && r.same_as_live != null);
  if (!vs?.live || !rows.length) return null;
  const live = ruleLabel(vs.live);
  const [b, ...others] = rows;
  const name = ruleLabel(b.name);
  const nd = Number(b.n_diff_live || 0);
  const enough = nd >= ADDS_MIN_DIFF && b.lift_diff_live != null;
  const td = tOf(b, 'lift_diff_live');
  const te = tOf(b, 'enc_live');
  const nw = b.lift_diff_live_t_nw != null ? ', counting overlap honestly' : '';
  // vs.order "likely": rows ranked by the lead's likely size once luck is allowed for (research.vs_live, shrink); older
  // runs ranked by t, so say which yardstick put this rule first
  const likely = vs.order === 'likely' && b.lift_eb != null;
  const liveEb = vs.live_lift_eb != null ? `; today\u2019s rule: +${pts(vs.live_lift_eb)}` : '';
  let lead = likely
    ? `The other way with the biggest lead once luck is allowed for, \u201c${name}\u201d (likely about ${Number(b.lift_eb) >= 0 ? '+' : '\u2212'}${pts(b.lift_eb)} pts over the average idea${liveEb}), picks the same #1 as \u201c${live}\u201d on ${pct(b.same_as_live)} of test calls.`
    : `The other way with the surest lead (highest t), \u201c${name}\u201d, picks the same #1 as \u201c${live}\u201d on ${pct(b.same_as_live)} of test calls.`;
  if (enough) {
    lead += ` On the ${nd.toLocaleString('en-US')} calls where they pick differently, its #1 ${Number(b.lift_diff_live) >= 0 ? 'is ahead by' : 'trails by'} ${pts(b.lift_diff_live)} pts (t ${td.toFixed(1)}${nw}).`;
  } else {
    lead += ` They pick differently on only ${nd.toLocaleString('en-US')} calls.`;
  }
  let blend = '';
  if (enough && b.enc_live != null && te != null) {
    const keeps = b.enc_same != null ? `; it keeps the rule's #1 on ${pct(b.enc_same)} of calls` : '';
    blend = ` A plain 50/50 blend of the two, no fitted weights, ${pts(b.enc_live) === '0.0' ? `is level with \u201c${live}\u201d alone (under 0.05 pts apart, ` : `${Number(b.enc_live) >= 0 ? 'beats' : 'trails'} \u201c${live}\u201d alone by ${pts(b.enc_live)} pts (`}t ${te.toFixed(1)}${keeps}).`;
  }
  let verdict;
  if (!enough) verdict = ' Too few disagreements to judge yet.';
  else if (td >= 2 && te != null && te >= 2) verdict = ' That is the first sign a second rule could add to what users see, though it is one of many ways we tried, so part of it may be luck.';
  else if (td >= 2) verdict = ' It is ahead where they differ, but blending the two doesn\u2019t clearly help yet.';
  else if (td <= -2) verdict = ' Where they differ, today\u2019s rule does clearly better, so it doesn\u2019t add to the live rule.';
  else if (Number(b.same_as_live) >= 0.7) verdict = ' So it mostly re-states the live rule.';
  else if (te != null && te >= 2) verdict = ' Neither #1 is clearly better where they differ, but the blend does beat the rule alone: a hint the two could add up, though it is one of many ways we tried, so part of it may be luck.';
  else if (Number(b.lift_diff_live) < 0) verdict = ' Where they differ, today\u2019s rule is ahead, though not by more than luck could explain, and the blend doesn\u2019t clearly help, so for now it doesn\u2019t add to the live rule.';
  else verdict = ' Neither the head-to-head nor the blend is clearly better, so for now it doesn\u2019t add to the live rule.';
  const rest = others.length
    ? ` Next strongest: ${others.map((x) => `\u201c${ruleLabel(x.name)}\u201d agrees ${pct(x.same_as_live)} of the time${x.lift_diff_live != null && Number(x.n_diff_live || 0) >= ADDS_MIN_DIFF ? ` and ${Number(x.lift_diff_live) >= 0 ? 'is ahead' : 'trails'} by ${pts(x.lift_diff_live)} pts where they differ` : ''}`).join('; ')}.`
    : '';
  const honest = ' These are practice calls with hindsight, made before the rule went live, so this compares rules, not what users saw. Reporting only: it doesn\u2019t change today\u2019s #1.';
  return { live, lead, blend, verdict, rest, honest };
}
