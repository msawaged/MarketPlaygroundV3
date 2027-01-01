// "At a glance" for the Brain page's luck check: one row per check, each with a plain pass / mixed / fail / too-early
// mark, all about the SAME version of the #1 pick. Reporting only: nothing here feeds a gate or today's #1.
//
// Which version: the live ranker's out-of-sample result (a retrained model or a fixed research rule) when it is on; otherwise our #1 rebuilt without the
// look-ahead peek (ranker.old_pit) when the stored version looks better than it (d856c72); otherwise the #1 as stored.
// The paragraphs under the glance still describe each check in full, including the stored version.

const pts = (v) => { const x = Math.round(Number(v) * 1000) / 10; return `${x >= 0 ? '+' : ''}${x.toFixed(1)}`; }; // same rounding as /review (0.0055 -> +0.6 on both)
const num = (v) => (v == null || !Number.isFinite(Number(v)) ? null : Number(v));

/**
 * True when a real-time score's overlap-honest t came out larger than the plain one (research.realtime_store keeps the
 * smaller as `t`): with only a handful of call days the overlap can't be measured, so the t shown is the
 * every-call-independent one, which if anything overstates how sure we can be. Same test as brain._forward's
 * overlap_floor. On Dec 10 "avoid right-skewed stocks" read t 7.4 at 30 days on 13 call days (overlap count 25.6).
 */
export const rtFloored = (r) => {
  // Since Dec 11 research stores the overlap-honest t already floored at the plain one and says so (overlap_floor);
  // results stored before that show it by the overlap t coming out larger.
  if (r?.overlap_floor != null) return Boolean(r.overlap_floor);
  const p = num(r?.lift_t), w = num(r?.lift_t_nw);
  return p != null && w != null && Math.abs(w) > Math.abs(p);
};

const shortDay = (iso) => new Date(`${String(iso).slice(0, 10)}T12:00:00Z`).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC' });

/**
 * "How many independent stretches back this?" (research._block_t, Ibragimov & Mueller 2010; reporting only). The calls
 * are cut into stretches one grading window apart, each stretch's lead averaged, and a plain t-test run on those few
 * averages. m: {im_q, lift_t_im, im_need, im_lifts, im_from, im_to, n}; window: the grading days. Returns
 * {q, t, need, clears, few, text} or null when not stored.
 */
export function stretchView(m, window = 90) {
  const q = num(m?.im_q);
  if (q == null || q < 1) return null;
  const n = num(m?.n ?? m?.beliefs);
  const span = m?.im_from && m?.im_to ? ` (${shortDay(m.im_from)} to ${shortDay(m.im_to)})` : '';
  if (q < 2 || num(m?.lift_t_im) == null) {
    return {
      q, t: null, need: null, clears: false, few: true,
      text: `All ${n != null ? `${n.toLocaleString()} ` : ''}calls${span} fall within one ${window}-day stretch of market, so they are closer to one bet than to many: too early to tell, whatever the t.`,
    };
  }
  const t = Number(m.lift_t_im), need = num(m.im_need), clears = need != null && t >= need;
  const few = q < 4;
  const lifts = Array.isArray(m.im_lifts) && m.im_lifts.length === q ? m.im_lifts.map((v) => pts(v)).join(', ') : null;
  const text = `These calls${span} span ${q} separate ${window}-day stretches of market.`
    + (lifts ? ` The lead stretch by stretch, oldest first: ${lifts} pts.` : '')
    + ` Treating each stretch as one result, t is ${t.toFixed(1)} across them${need != null ? ` (about ${need.toFixed(1)} needed with ${q})` : ''}`
    + (clears ? ': clear of luck counted this way.' : ': not yet clear of luck counted this way.')
    + (few && !clears ? ' With so few stretches this test is weak, so read it as "not yet", not as a fail.' : '');
  return { q, t, need, clears, few, text };
}

/** The luck bar as research stores it (3.33, not "3.3"), so a t just under it never reads as equal to it. */
export function fmtBar(bar) {
  return String(Number(Number(bar).toFixed(2)));
}

/**
 * A t-stat shown next to the bar it is judged against: one decimal, or more when one decimal would make a miss look
 * like a pass or a tie (t 3.25 vs bar 3.33 -> "3.25", not "3.3 (needs 3.3)").
 */
export function fmtT(t, bar) {
  const x = Number(t), b = num(bar);
  if (b == null) return x.toFixed(1);
  const shown = fmtBar(b), br = Number(shown);
  // Near the bar, use at least as many decimals as the bar shows, so the two read on the same scale.
  const start = Math.abs(x - b) < 0.1 ? Math.max(1, (shown.split('.')[1] || '').length) : 1;
  for (let d = start; d <= 3; d += 1) {
    const xr = Number(x.toFixed(d));
    if ((x >= b) === (xr >= br) && xr !== br) return x.toFixed(d);
  }
  return x.toFixed(3);
}

/** A research rule's name without its formula tag: "avoid right-skewed stocks (-z_rskew)" -> "avoid right-skewed stocks". */
export function ruleLabel(name) {
  return String(name || '').replace(/\s*\((?:-?z_|vp|rvol|frog)[^)]*\)\s*$/, '');
}

/**
 * How to name whatever orders the live #1 when ranker v2 is on (/v4/brain skill.ranker). Since 2026-12-05 that can be a
 * fixed research rule (kind "rule", model "rule:<name>"), which has nothing trained: it must not read as "the retrained
 * model". {rule, name: full noun phrase, short: "the research rule" | "the retrained model", dated: "last re-checked" | "last retrained"}
 */
export function rankerWho(r) {
  const rule = r?.kind === 'rule' || String(r?.model || '').startsWith('rule:');
  if (!rule) return { rule: false, name: 'the retrained model', short: 'the retrained model', dated: 'last retrained' };
  const nm = ruleLabel(r?.rule || String(r?.model || '').slice(5));
  return { rule: true, name: nm ? `the research rule \u201c${nm}\u201d` : 'a fixed research rule', short: 'the research rule', dated: 'last re-checked', label: nm };
}

/**
 * What a fixed research rule had to pass to order the live #1 (research.rule_candidates: luck `clear` AND `clear_adj`
 * AND `steady`, plus the real-time proof in fit_production), and where it stands on today's re-check. The bar is the
 * plain t (each call alone) and "steady" is ahead in at least steady_min of n_blocks stretches, NOT every stretch: until
 * Dec 11 the Brain page said "stay ahead in every stretch of time" while the glance above it showed 3 of 4. The
 * overlap-honest t is not part of that gate, so it is reported as its own sentence. Returns {need, now}; `now` may be ''.
 */
export function ruleGateText(o, L) {
  const bar = num(L?.bar_ever), need = Number(L?.steady_min || 3);
  const nb = num(o?.n_blocks) || 4;
  const barTxt = bar != null ? ` (t ${fmtBar(bar)} or more)` : '';
  const needTxt = `But it was chosen after testing many rules, so it had to pass more than a trained model does: clear the luck bar${barTxt} counting each call alone, both plain and matched for each stock's risk; be ahead of our average idea in at least ${need} of ${nb} stretches of time; and do at least as well as the old way on calls made in real time.`;
  const t = num(o?.lift_t), ta = num(o?.lift_adj_t), tn = num(o?.lift_t_nw), pb = num(o?.pos_blocks), lb = num(o?.last_block_lift);
  const parts = [];
  if (t != null) parts.push(`t ${bar != null ? fmtT(t, bar) : t.toFixed(1)}${ta != null ? ` plain and ${bar != null ? fmtT(ta, bar) : ta.toFixed(1)} risk-matched` : ''}`);
  if (pb != null) parts.push(`ahead in ${pb} of ${nb} stretches${lb != null ? ` (latest ${pts(lb)} pts)` : ''}`);
  let now = parts.length ? `On today's re-check: ${parts.join(', ')}.` : '';
  if (tn != null && bar != null) {
    now += tn >= bar
      ? ` Counted with calls made close together as one bet, it clears the bar too (t ${fmtT(tn, bar)}).`
      : ` Counted with calls made close together as one bet, it isn't clear of luck yet (t ${fmtT(tn, bar)}); that stricter count isn't part of the bar.`;
  }
  return { need: needTxt, now: now.trim() };
}

export function luckSubject(sk) {
  const r = sk?.ranker || {};
  if (r.active && r.oos?.n > 0) return { who: rankerWho(r).rule ? rankerWho(r).name : 'the retrained ranker', m: r.oos };
  const pit = r.old_pit, stored = r.old;
  if (pit?.n > 0 && stored && (stored.lift || 0) > (pit.lift || 0) + 0.002) return { who: 'our #1 rebuilt without the peek', m: pit };
  if (stored?.n > 0) return { who: 'our #1 pick', m: stored };
  const L = sk?.luck || {};
  if (L.app_lift == null) return null;
  // Older research output without ranker.old: rebuild what we can from the luck block.
  return {
    who: 'our #1 pick',
    m: { n: L.n, lift: L.app_lift, lift_t: L.app_t, lift_t_nw: L.app_t_nw, lift_w: L.app_lift_w, top10_share: L.app_top10_share,
      pos_blocks: L.app_blocks?.pos_blocks, n_blocks: L.app_blocks?.n_blocks, last_block_lift: L.app_blocks?.last_block_lift,
      decay: L.app_blocks?.decay, cusum: L.app_blocks?.cusum },
  };
}

/** Rows: {key, mark: 'pass'|'mixed'|'fail'|'early', label, value}. `forward` is /v4/brain's forward block (optional). */
export function luckGlance(sk, forward) {
  const L = sk?.luck;
  const S = luckSubject(sk);
  if (!L || !S) return { who: null, rows: [], verdict: null };
  const m = S.m, bar = num(L.bar_ever) ?? 3.3, tries = L.tries_ever;
  const rows = [];
  const lift = num(m.lift) ?? 0;
  rows.push({
    key: 'lead', mark: lift > 0.002 ? 'pass' : 'fail', label: 'Ahead of our average idea',
    value: `${pts(lift)} pts${m.n ? ` on ${Number(m.n).toLocaleString()} test calls` : ''}`,
  });
  const t = num(m.lift_t);
  if (t != null) {
    rows.push({
      key: 'plain', mark: t >= bar ? 'pass' : 'fail', label: 'Clear of luck, each call counted alone',
      value: `t ${fmtT(t, bar)} (needs ${fmtBar(bar)}, since we tried ${tries} ways)`,
    });
  }
  const tn = num(m.lift_t_nw);
  if (tn != null) {
    const k = (L.clear_nw || []).length;
    rows.push({
      key: 'overlap', mark: tn >= bar ? 'pass' : 'fail', label: 'Clear of luck, overlapping calls counted honestly',
      value: `t ${fmtT(tn, bar)} (needs ${fmtBar(bar)}); ${k} of ${tries} ways clear it`,
    });
  }
  const w = num(m.lift_w), sh = num(m.top10_share);
  if (w != null && lift > 0.002) {
    const heavy = sh != null && sh > 0.5;
    const mark = w < 0.5 * lift ? 'fail' : (w >= 0.7 * lift && !heavy ? 'pass' : 'mixed');
    rows.push({
      key: 'extremes', mark, label: 'Not carried by a few huge calls',
      value: `${pts(w)} pts with the extremes capped${sh != null ? `; its 10 best calls are ${Math.round(sh * 100)}% of the lead` : ''}`,
    });
  }
  const pb = num(m.pos_blocks), nb = num(m.n_blocks), lb = num(m.last_block_lift);
  if (pb != null && nb > 1) {
    const need = Number(L.steady_min || 3);
    const mark = pb >= need ? (lb == null || lb > 0 ? 'pass' : 'mixed') : 'fail';
    rows.push({
      key: 'time', mark, label: 'Holds through time',
      value: `ahead in ${pb} of ${nb} stretches${lb != null ? `, latest ${pts(lb)} pts` : ''}`,
    });
  }
  const fv = fadeView(m);
  if (fv) rows.push({ key: 'fade', mark: fv.mark, label: 'Not fading over time', value: fv.value });
  const pbo = num(L.pbo?.pbo);
  if (pbo != null) {
    rows.push({
      key: 'pbo', mark: pbo <= 0.1 ? 'pass' : pbo < 0.35 ? 'mixed' : 'fail', label: 'Best-looking way still good on unseen data',
      value: `bottom half ${Math.round(pbo * 100)}% of the time (passes at 10% or less; pure luck would be 50%)`,
    });
  }
  const fd = forward?.by_days ? Object.keys(forward.by_days).map(Number).sort((a, b) => b - a)[0] : null;
  const own = ruleRealtime(sk);
  if (own) {
    // Today's #1 is a research rule: its own score on the real-time calls (research.realtime_store), not the forward
    // test's #1 as shown, which a different way picked (on Dec 7 that row read +0.5 pts under this rule's heading,
    // while the rule itself was +1.7 pts on the same 784 calls).
    const mark = own.d < 90 ? 'early' : (own.t >= 2 && own.lift > 0 ? 'pass' : 'fail');
    rows.push({
      // The rule is kept on only while it beats the old way on these same real-time calls (research.live_check), so
      // its score on them is not a clean, no-hindsight test: say so (the clean one is the head-to-head on calls it ordered).
      key: 'live', mark, label: 'Real-time calls, scored after the fact',
      value: `after ${own.d} days: ${pts(own.lift)} pts, t ${own.t.toFixed(1)}${own.floored ? ' (counting every call as independent)' : ''} on ${own.n.toLocaleString()} calls`
        + `${own.dates ? ` made on ${own.dates} ${own.dates === 1 ? 'day' : 'days'}` : ''}; the rule is kept on partly by how it does on these calls, so this has hindsight in it`
        + `${own.d < 90 ? '. The 90-day test is what counts' : ''}`,
    });
  } else if (fd) {
    const f = forward.by_days[String(fd)];
    const ft = num(f.lift_t_nw ?? f.lift_t) ?? 0;
    const mark = fd < 90 ? 'early' : (ft >= 2 && f.lift > 0 ? 'pass' : 'fail');
    // With a trained ranker on, the forward test's #1 is whatever each call showed when it was made, not the model
    // alone: say so rather than file it under the model's name.
    const asShown = sk?.ranker?.active && S.m === sk.ranker.oos ? ' (the #1 each call showed at the time)' : '';
    rows.push({
      key: 'live', mark, label: 'Real-time calls (no hindsight)',
      value: `after ${fd} days: ${pts(f.lift)} pts, t ${ft.toFixed(1)}${asShown}${fd < 90 ? '; the 90-day test is what counts' : ''}`,
    });
  }
  const strict = rows.find((r) => r.key === 'overlap') || rows.find((r) => r.key === 'plain');
  const verdict = lift <= 0.002
    ? `${cap(S.who)} isn't ahead of our average idea on these test calls.`
    : strict && strict.mark === 'pass'
      ? `${cap(S.who)} leads our average idea by ${pts(lift)} pts and clears the luck bar.`
      : `${cap(S.who)} leads our average idea by ${pts(lift)} pts, but that isn't clear of luck yet.`;
  return { who: S.who, rows, verdict, size: luckSize(sk) };
}

const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);

/**
 * "How much of that lead is likely real?" (research.shrink_lifts, empirical Bayes; reporting only). The glance's #1
 * keeps `keep` of its distance from the average rule we tested: expect mu + keep x (lift - mu). Only for a #1 that is
 * in the shrunk set (a fixed research rule, or our #1 rebuilt without the peek); the stored #1 (look-ahead) and trained
 * models aren't, so null. {measured, likely, keep, mu, nRules, text}.
 */
export function luckSize(sk) {
  const sh = sk?.luck?.shrink;
  const S = luckSubject(sk);
  if (!sh?.rules || !S) return null;
  const r = sk?.ranker || {};
  let key = null;
  if (r.active && r.oos?.n > 0) key = rankerWho(r).rule ? r.rule : null;
  else if (S.who === 'our #1 rebuilt without the peek') key = 'app, no look-ahead';
  const x = key ? sh.rules[key] : null;
  const lift = num(S.m?.lift), keep = num(x?.keep), mu = num(sh.mu);
  if (!x || lift == null || keep == null || mu == null || lift <= 0.002) return null;
  const likely = mu + keep * (lift - mu);
  const n = Number(sh.n_rules) || 0;
  const pct = Math.round(keep * 100);
  const ways = Number(sk?.luck?.tries_ever) || 0;
  const of = ways > n ? ` among the ${ways} ways we tested` : ' we tested';
  return {
    measured: lift, likely, keep, mu, nRules: n, ways,
    text: `Likely size: it measured ${pts(lift)} pts ahead; allowing for luck across the ${n} fixed rules${of}, `
      + `expect about ${pts(likely)} pts. The best-looking rule is usually the one luck helped most, so a rule this noisy `
      + `keeps about ${pct}% of its distance from the average rule (${pts(mu)} pts).${leftOutText(sh, n, ways, sk?.luck?.tests)}`,
  };
}

/**
 * Why the likely size uses fewer rules than the luck bar counts (Dec 13: "43 fixed rules" beside "62 ways", unexplained).
 * shrink.left_out (research.shrink_lifts) counts the scored ways it leaves out; ways tried before but no longer scored
 * (tries_ever - tests) are the rest. Says nothing when the counts are missing or don't add up to the total.
 */
export function leftOutText(sh, n, ways, tests) {
  const lo = sh?.left_out;
  if (!lo || !(ways > n)) return '';
  const k = (v) => Math.max(0, Number(v) || 0);
  const retired = tests != null ? k(ways - tests) : 0;
  if (n + k(lo.fitted) + k(lo.stored) + k(lo.filling) + k(lo.no_se) + retired !== ways) return '';
  const parts = [];
  if (k(lo.fitted)) parts.push(`the ${k(lo.fitted)} trained models and blends (fitted on these same calls, they'd count the same luck twice)`);
  if (k(lo.stored)) parts.push('the #1 as stored (it peeked at later results)');
  if (k(lo.filling)) parts.push(`${k(lo.filling)} ${k(lo.filling) === 1 ? 'rule' : 'rules'} whose data is still filling in`);
  if (k(lo.no_se)) parts.push(`${k(lo.no_se)} with no usable measure of their noise`);
  if (retired) parts.push(`${retired} ${retired === 1 ? 'way' : 'ways'} no longer tested`);
  if (!parts.length) return '';
  const list = parts.length === 1 ? parts[0] : `${parts.slice(0, -1).join(', ')}${parts.length > 2 ? ',' : ''} and ${parts[parts.length - 1]}`;
  return ` Of the ${ways} ways, it leaves out ${list}.`;
}

/**
 * When a fixed research rule orders today's #1 (ranker active, kind rule), its own score on real-time calls at the
 * longest checkpoint research.realtime_store has scored: {d, lift, t, n, dates} (t is the more cautious of the plain
 * and overlap counts, as the real-time table shows it). Null otherwise, or when the rule has no real-time row yet.
 */
export function ruleRealtime(sk) {
  const r = sk?.ranker;
  if (!r?.active || !rankerWho(r).rule || !r.rule) return null;
  const by = sk?.realtime?.by_days || {};
  const ds = Object.keys(by).map(Number).filter((d) => by[String(d)]?.rules?.[r.rule]).sort((a, b) => b - a);
  if (!ds.length) return null;
  const h = by[String(ds[0])], x = h.rules[r.rule];
  const lift = num(x.lift), t = num(x.t ?? x.lift_t), n = num(x.n);
  if (lift == null || t == null || !n || x.verdict === 'inputs_missing') return null;
  return { d: ds[0], lift, t, n, dates: num(x.dates ?? h.dates), floored: rtFloored(x) };
}

/**
 * The small print under "How good is it?" (the Brain page's top tiles). Those tiles read practice calls: written this
 * autumn as of past dates, so hindsight and survivorship can flatter them, which the top card used to leave to the full
 * scorecard ("on 2,703 past calls it never saw"). `basis` says so; `realtime` puts the same #1's score on calls made in
 * real time beside it (a fixed rule's own row, or our #1 as shown when the tiles grade the old way), at the longest
 * checkpoint scored, with how many call days back it and when 90-day real-time grades start. Reporting only.
 */
export function headlineNotes(sk, forward = null) {
  const H = scoreHeadline(sk);
  if (!H) return null;
  const n = Number(H.n).toLocaleString('en-US');
  const basis = H.basis === 'ranker'
    ? `Today's #1, on ${n} practice calls it never saw. Practice calls were written in autumn 2026 as of past dates, so hindsight can flatter them.`
    : H.basis === 'nopeek'
      ? `On ${n} past practice calls, each stock scored only on what was known that day. Practice calls were written in autumn 2026 as of past dates, so hindsight can flatter them.`
      : `On ${n} graded #1 picks, mostly practice calls written in autumn 2026 as of past dates, so hindsight can flatter them.`;
  const rt = sk?.realtime || {};
  const by = rt.by_days || {};
  let x = null, d = null;
  let shown = null;  // with a rule on: the #1 each call actually showed when it was made, at the same checkpoint
  if (H.basis === 'ranker') {
    const own = ruleRealtime(sk);
    if (own) {
      x = own; d = own.d;
      const a = by[String(d)]?.rules?.['app (current #1)'];
      if (a && num(a.lift) != null && num(a.n)) shown = { lift: num(a.lift), n: num(a.n), dates: num(a.dates ?? by[String(d)].dates) };
    }
  } else {
    const ds = Object.keys(by).map(Number).filter((k) => by[String(k)]?.rules?.['app (current #1)']).sort((a, b) => b - a);
    const r = ds.length ? by[String(ds[0])].rules['app (current #1)'] : null;
    if (r && num(r.lift) != null && num(r.n)) { d = ds[0]; x = { lift: num(r.lift), n: num(r.n), dates: num(r.dates ?? by[String(d)].dates) }; }
  }
  if (!x) return { basis, realtime: '' };
  const need = num(rt.verdict_dates) ?? 20;
  const from = by[String(d)]?.from;
  let first90 = '';
  if (d < 90 && !Object.keys(by['90']?.rules || {}).length && from) {
    const t = new Date(`${String(from).slice(0, 10)}T12:00:00Z`);
    if (!Number.isNaN(t.getTime())) {
      t.setUTCDate(t.getUTCDate() + 91);
      first90 = t.toLocaleDateString('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' });
    }
  }
  const daysOf = (y) => (y.dates ? ` made on ${y.dates} ${y.dates === 1 ? 'day' : 'days'}` : '');
  const earlyOf = (y) => (y.dates != null && y.dates < need ? `, too few days to judge yet (we wait for ${need})` : '');
  // The boxes above (realtimeHeadline, from `forward`) are refreshed after each close's grading; this check is rerun with
  // the evening training run. Live Tue 2026-12-29 the box read "3,884 calls" over "+0.6 pts on 3,391 calls made on 28
  // days" for most of the day, two counts for the same measure with nothing saying why. When the counts differ, say
  // which calls this one covers and that it trails. Only for the #1 as shown (the same measure as the boxes).
  const fwd = num(forward?.by_days?.[String(d)]?.beliefs);
  const md = (s) => new Date(`${String(s).slice(0, 10)}T12:00:00Z`).toLocaleDateString('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' });
  const lagOf = (y) => {
    const f = by[String(d)]?.from, t = by[String(d)]?.to;
    if (!fwd || fwd === Number(y.n) || !f || !t) return '';
    return `, ${md(f)} to ${md(t)} (this check is rerun each evening, so it can trail the boxes above, which count ${fwd.toLocaleString('en-US')} so far)`;
  };
  const calls = (y, asShown = false) => `${Number(y.n).toLocaleString('en-US')} calls${daysOf(y)}${asShown ? lagOf(y) : ''}${earlyOf(y)}`;
  // Today's rule is kept on only while it leads the old way on these same real-time calls (research.live_check), so
  // its score there is after the fact. The no-hindsight number is the #1 each call showed when it was made (as /review).
  const realtime = H.basis !== 'ranker'
    ? ` On calls made in real time (no hindsight), ${d} days on: ${pts(x.lift)} pts vs its average idea on ${calls(x, true)}${first90 ? `; the first 90-day grades arrive ${first90}` : ''}.`
    : (shown
      ? ` On calls made in real time (no hindsight), ${d} days on, the #1 each call showed then led its average idea by ${pts(shown.lift)} pts on ${calls(shown, true)}. Today's rule scores ${pts(x.lift)} pts on the same calls, but it is kept on partly by how it does on them, so that has hindsight in it.`
      : ` On calls made in real time, ${d} days on, today's rule scores ${pts(x.lift)} pts vs its average idea on ${calls(x)}, but it is kept on partly by how it does on them, so that has hindsight in it.`)
      + (first90 ? ` The first 90-day grades arrive ${first90}.` : '');
  return { basis, realtime };
}

/**
 * One line under the live forward test saying whose #1 it grades. It grades the #1 each call showed when it was
 * made (the old way, or ranker v2 while one was on: brain._forward's `ranked`), so once today's #1 comes from a
 * research rule it must not read as that rule's record. Null when there's nothing to add.
 */
export function forwardWho(sk, forward) {
  const by = forward?.by_days || {};
  const ds = Object.keys(by).map(Number).filter((d) => num(by[String(d)]?.ranked) != null).sort((a, b) => a - b);
  const anyRanked = ds.some((d) => Number(by[String(d)].ranked) > 0);
  const own = ruleRealtime(sk);
  if (!ds.length || (!anyRanked && !own && !sk?.ranker?.active)) return null;  // old way only, and still the old way
  const parts = ds.map((d) => {
    const f = by[String(d)], k = Number(f.ranked), n = Number(f.beliefs);
    if (k === 0) return `all ${n.toLocaleString()} at ${d} days were the old way's`;
    if (k >= n) return `all ${n.toLocaleString()} at ${d} days were ordered by a ranker that was on then`;
    return `at ${d} days, ${k.toLocaleString()} of ${n.toLocaleString()} were ordered by a ranker that was on then, the rest the old way`;
  });
  let line = `These grade the #1 each call showed when it was made: ${parts.join('; ')}.`;
  if (own) {
    line += ` Today's #1, ${rankerWho(sk.ranker).name}, scored on the same real-time calls after the fact: ${pts(own.lift)} pts after ${own.d} days (t ${own.t.toFixed(1)}${own.floored ? ' if every call were independent' : ''}${own.dates ? `, calls made on ${own.dates} ${own.dates === 1 ? 'day' : 'days'}` : ''}), in the table above. It is kept on partly by how it does on these calls, so that score has hindsight in it.`;
  }
  return line;
}

const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const monYr = (d) => {
  const [y, mo] = String(d).split('-').map(Number);
  return `${MON[mo - 1]} '${String(y).slice(2)}`;
};
const longDate = (d) => {
  const [y, mo, dd] = String(d).split('-').map(Number);
  return `${MON[mo - 1]} ${dd}, ${y}`;
};

/**
 * "Is the edge fading?" (research._decay / _cusum_backtest, reporting only) for one result (a _metrics dict with
 * `decay` and maybe `cusum`). Returns null without a trend line, else {mark, value, text}:
 * - mark: 'fail' when the line falls clearly (|t| >= 2, overlap counted) or the alarm is on now; 'mixed' when it falls
 *   but not clearly, or the alarm went off once and the lead came back; else 'pass'.
 * - text: the sentence for the Brain page. Descriptive only: an alarm is a flag for a person, never a switch.
 */
export function fadeView(m) {
  const d = m?.decay;
  if (!d || num(d.slope) == null) return null;
  const c = m.cusum;
  const slope = Number(d.slope), t = num(d.t_nw) ?? 0, clear = Math.abs(t) >= 2;
  const half = num(d.half_life);
  let trend;
  if (clear && slope < 0) {
    trend = `that's a real downward trend, not just noise (t ${t.toFixed(1)}, overlap counted)`
      + (half != null ? `; at that pace the lead halves in about ${half < 1 ? `${Math.max(1, Math.round(half * 12))} months` : `${half.toFixed(1)} years`}` : '');
  } else if (clear) {
    trend = `a real upward trend (t ${t.toFixed(1)}, overlap counted)`;
  } else {
    trend = `not yet clear from noise (t ${t.toFixed(1)}, overlap counted; a trend needs 2)`;
  }
  let text = `A straight line through it runs from ${pts(d.start)} pts (${monYr(d.from)}) to ${pts(d.now)} pts (${monYr(d.to)}), ${pts(slope)} pts a year: ${trend}.`;
  let alarm = null;
  if (c && num(c.h) != null) {
    const fr = num(c.false_rate);
    const chance = fr != null ? ` A steady lead would set it off by chance in about ${Math.round(fr * 100)}% of tests this long.` : '';
    const yrs = num(c.arl_years) ?? 7;
    const what = ` An early-warning check (a CUSUM: a running total of each test day's shortfall below half the lead, ${pts(c.k)} pts, that goes off at a depth a steady lead would reach only about once in ${yrs} years)`;
    if (!c.alarm_date) {
      alarm = 'never';
      text += `${what} never went off over the ${Number(c.n_dates).toLocaleString()} test days.${chance}`;
    } else if (c.alarm) {
      alarm = 'on';
      text += `${what} went off on ${longDate(c.alarm_date)} and is still on: on the latest test calls the lead looks gone.${chance}`;
    } else {
      alarm = 'cleared';
      text += `${what} went off on ${longDate(c.alarm_date)}, then the lead came back.${chance}`;
    }
  }
  const mark = (clear && slope < 0) || alarm === 'on' ? 'fail' : slope < 0 || alarm === 'cleared' ? 'mixed' : 'pass';
  const value = `trend ${pts(slope)} pts a year (t ${t.toFixed(1)})`
    + (alarm === 'never' ? '; alarm never went off' : alarm === 'on' ? `; alarm on since ${monYr(c.alarm_date)}` : alarm === 'cleared' ? `; alarm went off ${monYr(c.alarm_date)}, then cleared` : '');
  return { mark, value, text };
}

/**
 * The honest scorecard's two headline tiles, so the first big number on the page is the one we stand behind:
 * - 'ranker': today's #1 comes from a research rule or retrained ranker alone (ranker.active, mix false). The tiles are
 *   its score on research's test calls it never saw (ranker.oos), the same calls and numbers as its box further down.
 *   Before this, the tiles fell back to the stored graded picks once a ranker took over, i.e. the old way's numbers
 *   with the peek, which the page itself calls too generous.
 * - 'nopeek': the old way picks the #1 (or a ranker only mixes in) and the #1 as stored flatters (practice calls scored
 *   each stock with results that came later): the no-peek rebuild on research's test calls.
 * - 'stored': otherwise, the graded #1 picks as stored.
 * The stored numbers ride along for the "with the peek" aside.
 * Returns {basis: 'ranker'|'nopeek'|'stored', n, beat, avg, edge, edge_t, clears, stored, pit} with beat/avg/edge as
 * fractions (pit: the no-peek rebuild when it flatters less than stored, else null).
 */
export function scoreHeadline(sk) {
  const top = sk?.top;
  if (!top) return null;
  const rest = sk.rest || { beat_rate: 0, avg_excess: 0, n: 0 };
  const L = sk.luck || {}, bar = num(L.bar_ever) ?? 3.3;
  const stored = { n: top.n, beat: top.beat_rate, avg: top.avg_excess, edge: (top.avg_excess || 0) - (rest.avg_excess || 0),
    restBeat: rest.n > 0 ? rest.beat_rate : null };
  const r = sk.ranker || {};
  const pit0 = r.old_pit, old = r.old;
  const pit = pit0?.n > 0 && num(pit0.beat) != null && num(pit0.avg) != null && old && (old.lift || 0) > (pit0.lift || 0) + 0.002 ? pit0 : null;
  const o = r.oos;
  if (r.active && r.mix === false && o?.n > 0 && num(o.beat) != null && num(o.avg) != null && num(o.lift) != null) {
    const t = num(o.lift_t_nw) ?? num(o.lift_t);
    return { basis: 'ranker', n: o.n, beat: o.beat, base: num(o.base_beat), avg: o.avg, edge: o.lift, edge_t: t, clears: t != null && t >= bar, stored, pit };
  }
  if (pit) {
    const t = num(pit.lift_t_nw) ?? num(pit.lift_t);
    return {
      basis: 'nopeek', n: pit.n, beat: pit.beat, base: num(pit.base_beat), avg: pit.avg, edge: num(pit.lift) ?? 0, edge_t: t,
      clears: t != null && t >= bar, stored, pit,
    };
  }
  // As stored: clear of luck unless the luck check says overlapping calls, counted honestly, don't clear it.
  const clears = !(L.app_t_nw != null && !L.app_clears_nw);
  return { basis: 'stored', ...stored, edge_t: num(L.app_t_nw) ?? num(L.app_t), clears, stored, pit: null };
}

/**
 * The yardstick beside the #1's beat rate: "53%" alone can't be read, since a single stock beats the S&P about half the
 * time anyway. On research's test calls (basis ranker / nopeek) it is base_beat, how often the average idea for the
 * same beliefs beat the S&P; on the stored picks, the beat rate of the other graded ideas. null when not known yet.
 * Returns {pct, text} with the rounded percentages as shown, so "53% vs 51%" reads the same as the tiles.
 */
export function beatBase(H) {
  if (!H) return null;
  const v = H.basis === 'stored' ? num(H.restBeat) : num(H.base);
  if (v == null || !(v > 0 && v < 1)) return null;
  const pct = Math.round(v * 100);
  return { pct, text: H.basis === 'stored' ? `the other ideas: ${pct}%` : `ideas on average: ${pct}%` };
}

/**
 * The scorecard's plain-words sentence under its two tiles: {lead, which}. `lead` says whether the #1 shown in the tiles
 * is ahead and clear of luck, with its own t beside the bar when overlap counting is what fails it. `which` says which
 * #1 the tiles describe when that isn't today's #1: the graded picks as stored were chosen the old way, while the
 * luck check's at-a-glance box (luckSubject) grades the retrained ranker (or research rule) once it picks the #1, so
 * without this the page read "the luck check below can't rule out luck" right above a box marking that check passed.
 */
export function scorecardNote(sk) {
  const H = scoreHeadline(sk);
  if (!H) return null;
  const L = sk.luck || {}, r = sk.ranker || {};
  const bar = num(L.bar_ever) ?? 3.3;
  const edge = H.edge * 100;
  const tNw = num(L.app_t_nw);
  let lead;
  if (edge <= 0.5) {
    lead = "Not there yet: the #1 pick isn't reliably beating our average idea. That gap is what the brain and the strategists below are working to open.";
  } else if (H.clears) {
    lead = 'The #1 pick is beating our average idea: that gap is the skill the brain has learned so far.';
  } else if (H.basis === 'stored' && tNw != null) {
    lead = `The #1 pick is ahead of our average idea so far, but once calls made close together are counted as the same bet (they ride the same market), that lead isn't clear of luck yet: t ${fmtT(tNw, bar)}${num(L.n) ? ` on ${Number(L.n).toLocaleString('en-US')} past test calls` : ''}, needs ${fmtBar(bar)}.`;
  } else if ((H.basis === 'nopeek' || H.basis === 'ranker') && num(H.edge_t) != null) {
    lead = `The #1 pick is ahead of our average idea so far, but once calls made close together are counted as the same bet (they ride the same market), that lead isn't clear of luck yet: t ${fmtT(H.edge_t, bar)}, needs ${fmtBar(bar)}.`;
  } else {
    lead = "The #1 pick is ahead of our average idea so far, but the luck check below can't yet rule out luck once overlapping calls are counted honestly.";
  }
  let which = null;
  if (H.basis === 'ranker') {
    const RW = rankerWho(r);
    const tries = num(L.tries_ever);
    which = `These are today's #1 picks, chosen by ${RW.name}`
      + (tries ? `; it was picked out of the ${tries} ways we tested, which is why the bar is ${fmtBar(bar)}, not 2.` : '.');
  } else if (r.active && r.oos?.n > 0) {
    const RW = rankerWho(r);
    const asWas = H.basis === 'nopeek' ? 'chosen the old way, rebuilt without the peek' : 'as they were chosen at the time';
    if (r.mix !== false) {
      which = `These are our #1 picks ${asWas}; today's #1 also mixes in ${RW.short} below, which the luck check grades.`;
    } else {
      const t = num(r.oos.lift_t_nw) ?? num(r.oos.lift_t);
      const n = Number(r.oos.n).toLocaleString('en-US');
      which = `These are our #1 picks ${H.basis === 'nopeek' ? asWas : `${asWas}, the old way`}. Today's #1 comes from ${RW.short} below`
        + (t == null ? ', graded in the luck check.'
          : t >= bar ? `, which does clear that bar on ${n} past calls it never saw (t ${fmtT(t, bar)}).`
            : `, which doesn't clear that bar yet either (t ${fmtT(t, bar)} on ${n} past calls it never saw).`);
    }
  }
  return { lead, which };
}

/**
 * "Does it hold up in real time?" (research.realtime_store, reporting only). Every research number comes from practice
 * calls, written with hindsight on companies still trading today; real-time calls have neither problem.
 * `rt` is /v4/brain's skill.realtime. Returns null when no checkpoint has been scored yet, else
 * {main, horizons, rows, sameSign, verdict, survivor, next90}. Rows: the ways that cleared the luck bar on practice
 * calls (fixed rules only: learned models are never fitted on real-time calls), then our #1 as shown, then the
 * strongest other ways by practice t, up to `max`.
 */
export function realtimeView(rt, max = 5, fwd = null) {
  const by = rt?.by_days || {};
  const horizons = Object.entries(by)
    .map(([d, r]) => ({ d: Number(d), ...r }))
    .filter((h) => h.rules && Object.keys(h.rules).length)
    .sort((a, b) => a.d - b.d);
  if (!horizons.length) return null;
  const main = horizons[horizons.length - 1];
  const R = main.rules;
  const names = [];
  const add = (n) => { if (R[n] && !names.includes(n) && names.length < max) names.push(n); };
  (rt.practice_clear || []).forEach(add);
  add('app (current #1)');
  Object.entries(R)
    .filter(([, r]) => num(r.practice_t) != null)
    .sort((a, b) => Number(b[1].practice_t) - Number(a[1].practice_t))
    .forEach(([n]) => add(n));
  const clear = new Set(rt.practice_clear || []);
  const rows = names.map((n) => ({
    name: n,
    label: n === 'app (current #1)' ? 'Our #1 as shown' : realtimeLabel(n),
    // our #1's practice yardstick is the one rebuilt without the peek (live calls can't peek): its badge follows that one
    cleared: clear.has(n === 'app (current #1)' && R[n].practice_basis === 'no look-ahead' ? 'app, no look-ahead' : n),
    practice: num(R[n].practice_lift),
    practiceT: num(R[n].practice_t),
    missing: R[n].verdict === 'inputs_missing',
    byDays: Object.fromEntries(horizons.map((h) => {
      const r = h.rules[n] || {};
      return [h.d, { lift: num(r.lift), t: num(r.t ?? r.lift_t), n: num(r.n), notDir: num(r.not_dir), verdict: r.verdict || null, missing: r.verdict === 'inputs_missing', floored: rtFloored(r) }];
    })),
  }));
  const withSign = Object.values(R).filter((r) => r.sign_holds != null);
  const sameSign = { k: withSign.filter((r) => r.sign_holds).length, m: withSign.length };
  const vd = Number(rt.verdict_dates || 20);
  const next90 = main.d < Number(rt.practice_days || 90) && main.from ? addDays(main.from, Number(rt.practice_days || 90) + 1) : null;  // graded the day after day 90 (grader: entry + 90 < today), as the forward test's date says
  let verdict;
  if (main.status === 'ok') {
    const c = { holds: 0, unclear: 0, reversed: 0 };
    Object.values(R).forEach((r) => { if (c[r.verdict] != null) c[r.verdict] += 1; });
    verdict = `After ${main.d} days, ${c.holds} of ${c.holds + c.unclear + c.reversed} ways held up (t 2 or more), ${c.unclear} are unclear and ${c.reversed} reversed.`;
  } else {
    const q = num(R['app (current #1)']?.im_q);
    const where = q === 1 ? `all inside one ${main.d}-day stretch of market` : q > 1 ? `in only ${q} separate ${main.d}-day stretches of market` : 'mostly in one stretch of market';
    verdict = `Too early to judge: these calls were made on ${main.dates} ${main.dates === 1 ? 'day' : 'days'}, ${where}, and we judge a way only once it has ${vd}+ call days graded 30 days or more on.`
      + (next90 ? ` The 90-day grades that match the practice test start around ${next90}.` : '');
  }
  const sv = rt.survivorship || {};
  const P = sv.practice || {};
  let survivor = null;
  if (num(P.due) > 0) {
    survivor = P.missing === 0
      ? `Of ${Number(P.due).toLocaleString()} practice picks old enough for a ${sv.days || 90}-day grade, all were graded: not one company was bought out, delisted or went bust first. That only happens when the list was picked after the fact.`
      : `Of ${Number(P.due).toLocaleString()} practice picks old enough for a ${sv.days || 90}-day grade, ${Number(P.missing).toLocaleString()} were never graded.`;
  }
  // Real-time picks can vanish: a company bought out or delisted is graded at its last close (as if sold for cash then,
  // the S&P running on to the checkpoint), not left out. Read at the checkpoint with the most picks due (7 days).
  const RT = Object.entries(sv.realtime || {}).map(([d, x]) => ({ d: Number(d), ...x }))
    .filter((x) => num(x.due) > 0).sort((a, b) => b.due - a.due)[0];
  if (RT && (num(RT.stopped) > 0 || num(RT.missing) > 0)) {
    const st = num(RT.stopped) || 0;
    const mi = num(RT.missing) || 0;
    const parts = [];
    if (st > 0) parts.push(`${st.toLocaleString()} ${st === 1 ? 'was a company' : 'were companies'} that stopped trading (bought out or delisted), graded at the last price as if sold for cash then, while the S&P ran on`);
    if (mi > 0) parts.push(`${mi.toLocaleString()} still can't be graded (no price under that ticker, e.g. after a name change)`);
    const rtLine = `Real-time calls can't dodge this: of ${Number(RT.due).toLocaleString()} real-time picks old enough for a ${RT.d}-day grade, ${parts.join(', and ')}.`;
    survivor = survivor ? `${survivor} ${rtLine}` : rtLine;
  }
  const missing = Object.values(R).filter((r) => r.verdict === 'inputs_missing').length;
  // "Our #1 as shown" is scored only on calls whose #1 was an up/down idea (a ↕ #1 is graded on the size of the move,
  // not comparable): the same calls as the live forward test, so the page can say so and the counts match.
  const app = R['app (current #1)'];
  const notes = [];
  // This table is rescored once a day (the evening grading job); the live forward test below is read every hour, so
  // after a new day of calls reaches a checkpoint it counts more calls (Dec 4: 634 at 30 days vs this table's 495).
  // Then the two can't be "the same calls": say which is newer instead of claiming they match.
  const ahead = horizons
    .map((h) => ({ d: h.d, mine: num(h.rules?.['app (current #1)']?.n), live: num(fwd?.[h.d]?.beliefs) }))
    .filter((x) => x.mine != null && x.live != null && x.live > x.mine)
    .sort((a, b) => b.d - a.d);
  if (app?.practice_basis === 'no look-ahead') notes.push("Our #1's practice score is the one rebuilt without the peek, since a call made in real time can't peek.");
  if (app && num(app.not_dir) > 0 && num(app.n) != null) {
    // Every checkpoint shown, so each column's count matches the forward test's (499 → 495 at 30 days, 3,553 → 3,528 at 7).
    const others = horizons.filter((h) => h.d !== main.d && num(h.rules?.['app (current #1)']?.n) != null && num(h.n) != null)
      .reverse();
    const also = others.map((h) => `, and ${Number(h.rules['app (current #1)'].n).toLocaleString()} of ${Number(h.n).toLocaleString()} (${h.d} days)`).join('');
    const rest = others.length
      ? `On the rest (${[main, ...others].map((h) => `${Number(num(h.rules['app (current #1)'].not_dir) ?? (h.n - h.rules['app (current #1)'].n)).toLocaleString()} at ${h.d} days`).join(', ')})`
      : `On the other ${Number(app.not_dir).toLocaleString()}`;
    notes.push(`Our #1 as shown counts the ${Number(app.n).toLocaleString()} of these ${Number(main.n).toLocaleString()} calls (${main.d} days)${also} whose #1 was an up-or-down idea${ahead.length ? '' : ', the same calls as the live forward test below'}. ${rest} the #1 was a ↕ idea, graded on the size of the move, so it can't be compared.`);
  }
  if (ahead.length) {
    notes.push(`This table is rescored once a day, in the evening after the close. The live forward test below is updated every hour and has since graded more calls (${ahead.map((x) => `${x.live.toLocaleString()} at ${x.d} days`).join(', ')}), so its counts run ahead of these until then.`);
  }
  const shown = notes.length ? notes.join(' ') : null;
  const floored = rows.some((r) => Object.values(r.byDays).some((x) => x.floored && x.lift != null && !x.missing));
  return { main, horizons, rows, sameSign, verdict, survivor, next90, missing, shown, floored, total: Object.keys(R).length };
}

export function realtimeLabel(name) {
  return String(name).replace(/\s*\((?:-?z_|vp|rvol|frog)[^)]*\)\s*$/, '');
}

function addDays(iso, d) {
  const t = new Date(`${String(iso).slice(0, 10)}T12:00:00Z`);
  if (Number.isNaN(t.getTime())) return null;
  t.setUTCDate(t.getUTCDate() + d);
  return t.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC' });
}

// Plain names for the price-based inputs (research.MARKET_KEYS), for "Same inputs as in testing?".
const INPUT_LABEL = {
  mom20: 'the past month\'s return', mom60: 'the 3-month return', mom250: 'the past year\'s return',
  rs60: 'the 3-month return vs the S&P', dist_high: 'distance from the 52-week high', vol20: 'the past month\'s swings',
  vol60: '3-month swings', log_price: 'the share price', vp_poc_dist: 'distance from the most-traded price',
  vp_vah_dist: 'distance from the top of the value area', vp_val_dist: 'distance from the bottom of the value area',
  vp_above_value: 'above the value area', vp_below_value: 'below the value area', rvol: 'today\'s volume vs normal',
  mom_12_1: 'the 12-1 month return', fip_id: 'how steady the year\'s move was', resid_mom: 'the return the S&P can\'t explain',
  beta: 'beta', max5: 'the 5 biggest daily jumps', mom_12_7: 'the 12-7 month return', mad: '21- vs 200-day average',
  amihud: 'price impact per dollar traded', co: 'signed volume over a year', seas: 'same-season returns',
  dbeta: 'downside beta', ivol: 'stock-specific swings', ltr: 'the 3-to-1-year return', delay: 'how late it follows the S&P',
  rskew: 'right-skew of daily returns', coskew: 'coskewness', cvvol: 'how uneven its trading is',
  hi_age: 'days since the 52-week high', ldvol: 'dollars traded a day', vov: 'how much its swings swing',
  rmom: 'risk-adjusted momentum', eslope: 'trend slope', ear: 'the move around its last report', acc: 'return acceleration',
  corr: 'correlation with the S&P', st: 'eye-catching up days', mu_dist: 'distance from the trend line',
  mu_slope: 'the trend line\'s slope', mu_up: 'the trend line\'s direction', mu_age: 'days since the trend line turned',
  mu_flips: 'how choppy the trend line is', atv: 'last month\'s trading volume vs its usual',
  ltail: 'its worst days over the past year', cgo: 'its price vs what holders paid', list_age: 'how long it has been listed',
  dvol: 'how much its trading has picked up in ~2 years',
  vxb: 'how it moves when market fear jumps',
  srev: 'last month\'s move beyond the market\'s',
  dyld: 'its dividend yield',
  // Same names as the market-mood box on this page (backend "trending" / "crisis" / "calm").
  reg_trend: 'the market mood (steady climb)', reg_crisis: 'the market mood (turbulent)',
  reg_calm: 'the market mood (in between)',
};

/** Plain name of a research input ("rskew" -> "right-skew of daily returns"); the key itself when unnamed. */
export function inputLabel(k) {
  return INPUT_LABEL[k] || String(k || '');
}

/**
 * "Same inputs as in testing?" (research.skew_store, reporting only): a sample of recent real-time calls with their
 * price-based inputs re-computed the way practice calls get them (from a finished day's close). `s` is
 * /v4/brain's skill.skew. Returns null until a run has checked any ideas, else {intro, result, session, top1}.
 */
export function skewView(s) {
  if (!s || !(s.picks > 0) || !s.all) return null;
  const pc = (x) => `${Math.round(x * 100)}%`;
  const label = (k) => INPUT_LABEL[k] || k;
  const intro = 'Practice calls read each stock\'s numbers at a finished day\'s close. A real-time call reads them the moment it is made, and while the market is open that includes the day so far, read as if it had closed.';
  const result = `We re-computed the inputs of ${Number(s.picks).toLocaleString()} ideas from ${s.calls} real-time calls of the last ${s.days || 14} days the practice way: ${pc(1 - s.all.share)} of ideas matched on every input.`;
  let session = '';
  const S = s.session || {};
  if (S.picks > 0) {
    const sc = `${s.session_calls} call${s.session_calls === 1 ? '' : 's'}`;
    // "Most often" by how many in-session ideas differed: the backend ranks by share of ideas that have the input, and
    // live 2026-12-11 listed atv first at 5 of 5 (most ideas lack it) ahead of delay at 53 of 65.
    const ds = (k) => s.worst_detail?.[k]?.differ_session || 0;
    const w = (s.worst || []).filter((k) => ds(k) > 0).map((k, i) => [k, i]).sort((a, b) => ds(b[0]) - ds(a[0]) || a[1] - b[1]).map(([k]) => k);
    session = S.differ > 0
      ? ` On the ${sc} made while the market was open, ${S.differ} of ${S.picks} ideas had an input that differed${w.length ? `, most often ${w.slice(0, 2).map(label).join(' and ')}` : ''}.`
      : ` On the ${sc} made while the market was open, every input matched.`;
    const O = s.outside || {};
    if (O.picks > 0) session += O.differ > 0 ? ` Outside market hours, ${O.differ} of ${O.picks} differed.` : ' Outside market hours, all matched.';
  } else {
    session = ' None of the sampled calls were made while the market was open, so this run can\'t say how much the unfinished day moves them.';
  }
  let top1 = '';
  const T = s.top1;
  if (T && T.n > 0) {
    top1 = `Read the practice way, today's #1 would have been the same idea on ${T.same} of ${T.n} calls (${pc(T.same / T.n)})`;
    top1 += T.session_n > 0 ? `, and on ${T.session_same} of the ${T.session_n} made while the market was open.` : '.';
  }
  return { intro, result, session, top1 };
}

// "Same yardstick?" (research._tr_lift, docs/feature_ideas.md 2026-12-06): practice calls are graded from a history
// adjusted for dividends (total return, stock and S&P alike); real-time calls start from a live price, so their grades
// are price change only. Each real-time grade is now also stored with dividends counted; this says, on the SAME calls,
// how much that moves our #1's lead and hit rate, and the most it moves any way shown above. Reporting only.
export const TR_MIN_N = 30;
export function yardstickView(rt, names = []) {
  const by = rt?.by_days || {};
  const hs = Object.entries(by)
    .map(([d, r]) => ({ d: Number(d), ...r }))
    .filter((h) => h.rules && Object.keys(h.rules).length)
    .sort((a, b) => b.d - a.d);  // longest first
  if (!hs.length) return null;
  const pc = (x) => `${Math.round(Number(x) * 100)}%`;
  const intro = 'Practice calls are graded with dividends counted, for the stock and for the S&P (total return). Calls made in real time start from a live price, so their grades above are price change only. Grades are against the S&P, and leads against our average idea, so this shifts a lead only by how much more (or less) the #1 pays in dividends than the other ideas: 2% a year more is about 0.04 pts over 7 days, 0.16 pts over 30 and 0.5 pts over 90.';
  const ok = (r) => r?.tr && num(r.tr.n) >= TR_MIN_N && num(r.tr.lift_tr) != null;
  const h = hs.find((x) => ok(x.rules['app (current #1)']));
  if (!h) {
    // the columns exist (rt has run) but no total-return grades yet: say they are coming, don't show a number
    if (!hs.some((x) => x.tr_calls != null)) return null;
    return { intro, result: 'Each real-time grade is now also stored with dividends counted; older grades fill in a few hundred stocks a night, and the comparison shows here once enough calls have both.', spread: null, fill: null };
  }
  const t = h.rules['app (current #1)'].tr;
  // The #1 row counts only calls whose #1 was an up-or-down idea (a ↕ #1 can't be compared), so its count can sit a
  // little below the "N of M calls have both grades" line; say why rather than show two different counts unexplained.
  const trCalls = num(h.tr_calls);
  const which = trCalls != null && num(t.n) < trCalls ? 'have both grades and an up-or-down #1' : 'have both';
  const result = `Re-graded with dividends counted, on the ${Number(t.n).toLocaleString()} real-time calls graded ${h.d} days on that ${which}: our #1 as shown led our average idea by ${pts(t.lift_px)} pts on price only and ${pts(t.lift_tr)} pts with dividends, and beat the S&P ${pc(t.beat_px)} vs ${pc(t.beat_tr)} of the time.`;
  const gaps = names
    .filter((n) => n !== 'app (current #1)' && ok(h.rules[n]))
    .map((n) => Math.abs(h.rules[n].tr.lift_tr - h.rules[n].tr.lift_px));
  // Gaps are usually a few hundredths of a point: one decimal would read "at most 0.0 pts".
  const maxGap = gaps.length ? Math.max(...gaps) * 100 : 0;
  const gapText = maxGap < 0.005 ? 'less than 0.01' : maxGap < 0.1 ? `at most ${maxGap.toFixed(2)}` : `at most ${maxGap.toFixed(1)}`;
  const spread = gaps.length
    ? `For ${gaps.length === 1 ? 'the one other way' : `the other ${gaps.length} ways`} in the table, counting dividends moves the lead by ${gapText} pts.`
    : null;
  const n = num(h.n), f = num(h.tr_calls);
  const fill = n && f != null && f < n * 0.95
    ? `${Number(f).toLocaleString()} of ${Number(n).toLocaleString()} calls have both grades so far; older ones fill in a few hundred stocks a night.`
    : null;
  return { intro, result, spread, fill, d: h.d };
}

/**
 * "How good is it?" second row: the live forward test's latest checkpoint (brain._forward, the same numbers as the
 * "Live forward test" boxes in the full scorecard), so the headline shows the no-hindsight record beside the practice
 * one instead of only in small print. The #1 graded is the one each call showed when it was made. Returns null while
 * nothing is graded. verdict: 'stretch' (every call inside one grading window: too early to tell, whatever the t, as
 * stretchView says), 'sure' (overlap-honest t 2 or more, overlap measured), else 'luck'. Display only.
 */
export function realtimeHeadline(forward) {
  const by = forward?.by_days || {};
  const days = Object.keys(by).map(Number).filter((k) => Number.isFinite(k) && k > 0).sort((a, b) => b - a)[0];
  if (!days) return null;
  const r = by[String(days)] || {};
  const n = num(r.beliefs), beat = num(r.top_beat), lift = num(r.lift);
  if (!n || beat == null || lift == null) return null;
  const t = num(r.lift_t_nw ?? r.lift_t);
  const q = num(r.im_q);
  const verdict = q != null && q < 2 ? 'stretch' : t != null && Math.abs(t) >= 2 && !r.overlap_floor ? 'sure' : 'luck';
  const note = verdict === 'stretch' ? 'too early to tell' : verdict === 'sure' ? 'unlikely to be luck' : 'could still be luck';
  return {
    days, n, beat, lift, dates: num(r.days), verdict,
    beatText: `of the #1 picks shown then beat the S&P 500 (${n.toLocaleString('en-US')} calls)`,
    liftText: `#1 vs its average idea (${note})`,
  };
}
