// Run: node frontend/src/lib/luck.test.mjs
import assert from 'node:assert/strict';
import { luckGlance, luckSize, luckSubject, fadeView, rankerWho, ruleLabel, ruleRealtime, forwardWho } from './luck.js';

// Live numbers from Nov 23: the stored #1 looks better than its no-peek rebuild, so the glance judges the rebuild.
const sk = {
  ranker: {
    active: false,
    old: { n: 2703, lift: 0.0149, lift_t: 4.54, lift_t_nw: 1.91, lift_w: 0.0124, top10_share: 0.27, pos_blocks: 3, n_blocks: 4, last_block_lift: -0.0074 },
    old_pit: { n: 2703, lift: 0.0053, lift_t: 1.71, lift_t_nw: 0.99, lift_w: 0.0042, top10_share: 0.731, pos_blocks: 3, n_blocks: 4, last_block_lift: -0.0165 },
    oos: { n: 2703, lift: 0.0098, lift_t: 2.99, lift_t_nw: 1.83 },
  },
  luck: { bar_ever: 3.3, tries_ever: 51, clear_nw: [], steady_min: 3, pbo: { pbo: 0.343 }, app_lift: 0.0149 },
};
const fwd = { by_days: { 7: { beliefs: 1955, lift: 0.0015, lift_t: 1.04, lift_t_nw: 0.71 } } };

const g = luckGlance(sk, fwd);
assert.equal(g.who, 'our #1 rebuilt without the peek');
const by = Object.fromEntries(g.rows.map((r) => [r.key, r]));
assert.equal(by.lead.mark, 'pass');
assert.equal(by.lead.value, '+0.5 pts on 2,703 test calls');
assert.equal(by.plain.mark, 'fail');            // t 1.7 < 3.3: the stored version's t 4.5 must not leak in
assert.match(by.plain.value, /^t 1\.7 /);
assert.equal(by.overlap.mark, 'fail');
assert.match(by.overlap.value, /0 of 51 ways/);
assert.equal(by.extremes.mark, 'mixed');        // capped lead holds (0.42 vs 0.53) but 10 calls are 73% of it
assert.match(by.extremes.value, /73% of the lead/);
assert.equal(by.time.mark, 'mixed');            // 3 of 4, latest stretch behind
assert.equal(by.pbo.mark, 'mixed');
assert.equal(by.live.mark, 'early');
assert.match(g.verdict, /isn't clear of luck yet/);

// The stored version is judged only when it isn't the flattering one.
const sk2 = JSON.parse(JSON.stringify(sk));
sk2.ranker.old_pit.lift = 0.0145;
assert.equal(luckSubject(sk2).who, 'our #1 pick');
// A live ranker is judged on its own out-of-sample numbers.
const sk3 = JSON.parse(JSON.stringify(sk));
sk3.ranker.active = true;
assert.equal(luckSubject(sk3).who, 'the retrained ranker');

// Clears every bar: plain pass and the verdict says so.
const sk4 = { ranker: { active: false, old: { n: 900, lift: 0.02, lift_t: 4, lift_t_nw: 3.5, lift_w: 0.019, top10_share: 0.2, pos_blocks: 4, n_blocks: 4, last_block_lift: 0.01 } },
  luck: { bar_ever: 3.3, tries_ever: 10, clear_nw: ['a'], pbo: { pbo: 0.05 } } };
const g4 = luckGlance(sk4, null);
assert.ok(g4.rows.every((r) => r.mark === 'pass'));
assert.match(g4.verdict, /clears the luck bar/);
assert.equal(g4.rows.find((r) => r.key === 'live'), undefined);

// Not ahead: no extremes row, verdict says so.
const sk5 = { ranker: { old: { n: 500, lift: -0.003, lift_t: -0.5, lift_w: -0.002 } }, luck: { bar_ever: 3, tries_ever: 5 } };
const g5 = luckGlance(sk5);
assert.equal(g5.rows.find((r) => r.key === 'extremes'), undefined);
assert.match(g5.verdict, /isn't ahead/);
assert.deepEqual(luckGlance({}).rows, []);

// Scorecard headline: the no-peek rebuild leads when the stored #1 flatters; the stored numbers become the aside.
{
  const { scoreHeadline } = await import('./luck.js');
  const s = JSON.parse(JSON.stringify(sk));
  s.top = { n: 4398, beat_rate: 0.534, avg_excess: 0.0229 };
  s.rest = { n: 18881, beat_rate: 0.513, avg_excess: 0.011 };
  Object.assign(s.ranker.old_pit, { beat: 0.5224, avg: 0.0147 });
  s.luck.app_t_nw = 1.91; s.luck.app_clears_nw = false;
  const h = scoreHeadline(s);
  assert.equal(h.basis, 'nopeek');
  assert.equal(h.n, 2703);
  assert.equal(h.beat, 0.5224);
  assert.equal(h.edge, 0.0053);
  assert.equal(h.clears, false);                  // t 0.99 counting overlap, bar 3.3
  assert.equal(h.stored.n, 4398);
  assert.ok(Math.abs(h.stored.edge - 0.0119) < 1e-9);
  // No flattering peek: the stored graded picks stay the headline, and they aren't green while the luck check fails.
  const s2 = JSON.parse(JSON.stringify(s));
  s2.ranker.old_pit.lift = 0.0145;
  const h2 = scoreHeadline(s2);
  assert.equal(h2.basis, 'stored');
  assert.equal(h2.n, 4398);
  assert.equal(h2.clears, false);
  s2.luck.app_clears_nw = true;
  assert.equal(scoreHeadline(s2).clears, true);
  // Older output without old_pit.beat falls back to the stored tiles.
  const s3 = JSON.parse(JSON.stringify(s));
  delete s3.ranker.old_pit.beat;
  assert.equal(scoreHeadline(s3).basis, 'stored');
}
{
  const { realtimeView } = await import('./luck.js');
  assert.equal(realtimeView(null), null);
  assert.equal(realtimeView({ by_days: { 30: { n: 10, dates: 2, status: 'too_few' } } }), null);
  const r = (lift, t, pl, pt, extra = {}) => ({ n: 500, lift, lift_t: t, lift_t_nw: t * 0.7, t: t * 0.7, practice_lift: pl, practice_t: pt,
    sign_holds: pl == null ? undefined : (lift > 0) === (pl > 0), verdict: 'too_early', ...extra });
  const rt = {
    verdict_dates: 20, practice_days: 90,
    practice_clear: ['avoid right-skewed stocks (-z_rskew)', 'neural net (learned)', 'app (current #1)', 'illiquidity premium (z_amihud)'],
    survivorship: { days: 90, practice: { due: 23279, graded: 23279, missing: 0 } },
    by_days: {
      7: { n: 3600, dates: 29, status: 'too_early', rules: { 'illiquidity premium (z_amihud)': r(0.002, 0.5, 0.02, 3.5) } },
      30: { n: 508, dates: 6, from: '2026-10-28', to: '2026-11-02', status: 'too_early', rules: {
        'avoid right-skewed stocks (-z_rskew)': r(-0.004, -0.6, 0.012, 3.6),
        'app (current #1)': r(0.003, 0.4, 0.01, 3.4),
        'illiquidity premium (z_amihud)': { n: 0, verdict: 'inputs_missing', filled: 0, practice_lift: 0.02, practice_t: 3.5 },
        'momentum (z_mom60)': r(0.001, 0.1, 0.008, 2.5),
        'low vol (-z_vol60)': r(0.001, 0.1, -0.01, -2.0),
        'high vol (z_vol60)': r(0.002, 0.2, 0.01, 3.0),
      } },
      90: { n: 0, dates: 0, status: 'too_few' },
    },
  };
  const v = realtimeView(rt, 4);
  assert.equal(v.main.d, 30);                                   // the longest checkpoint with scores
  assert.deepEqual(v.horizons.map((h) => h.d), [7, 30]);
  // cleared ways first (the learned net is never scored in real time), our #1, then the best other practice t
  assert.deepEqual(v.rows.map((x) => x.label), ['avoid right-skewed stocks', 'Our #1 as shown', 'illiquidity premium', 'high vol']);
  assert.equal(v.rows[0].cleared, true);
  assert.equal(v.rows[3].cleared, false);
  assert.equal(v.rows[2].missing, true);
  assert.equal(v.rows[2].byDays[30].missing, true);
  assert.equal(v.rows[2].byDays[30].lift, null);
  assert.equal(v.rows[2].practice, 0.02);
  assert.equal(v.missing, 1);
  assert.equal(v.rows[2].byDays[7].lift, 0.002);
  assert.equal(v.rows[0].byDays[7].lift, null);                 // not scored at 7 days in this fixture
  assert.ok(Math.abs(v.rows[0].byDays[30].t - -0.42) < 1e-9);   // overlap-honest t when present
  assert.deepEqual(v.sameSign, { k: 3, m: 5 });                 // rskew and low vol flipped; amihud not scored
  assert.match(v.verdict, /^Too early to judge: these calls were made on 6 days/);
  assert.match(v.verdict, /start around Jan 27, 2027\./);
  assert.match(v.survivor, /23,279 practice picks .* all were graded/);
  assert.doesNotMatch(v.survivor, /Real-time/);                 // nothing stopped or missing: no real-time line
  rt.survivorship.realtime = { 7: { due: 27000, graded: 26997, missing: 3, stopped: 8 }, 30: { due: 5000, graded: 5000, missing: 0, stopped: 2 } };
  const sv2 = realtimeView(rt, 4).survivor;
  assert.match(sv2, /of 27,000 real-time picks old enough for a 7-day grade, 8 were companies that stopped trading .* and 3 still can't be graded/);
  rt.survivorship.realtime = { 7: { due: 27000, graded: 27000, missing: 0, stopped: 1 } };
  assert.match(realtimeView(rt, 4).survivor, /1 was a company that stopped trading[^,]*, graded at the last price as if sold for cash then, while the S&P ran on\.$/);
  delete rt.survivorship.realtime;
  assert.equal(v.shown, null);                                  // every #1 shown was up/down: nothing to explain
  rt.by_days[30].rules['app (current #1)'] = r(0.0004, 0.1, 0.01, 3.4, { n: 495, not_dir: 4 });
  const w = realtimeView(rt, 4);
  assert.equal(w.rows[1].byDays[30].n, 495);
  assert.equal(w.rows[1].cleared, true);                        // stored #1 is on the clear list
  rt.by_days[30].rules['app (current #1)'].practice_basis = 'no look-ahead';
  const x = realtimeView(rt, 4);
  assert.equal(x.rows.find((q) => q.label === 'Our #1 as shown').cleared, false);   // the no-peek #1 didn't clear
  assert.match(x.shown, /^Our #1's practice score is the one rebuilt without the peek, .* Our #1 as shown counts the 495/);
  assert.equal(w.shown, 'Our #1 as shown counts the 495 of these 508 calls (30 days) whose #1 was an up-or-down idea, the same calls as the live forward test below. On the other 4 the #1 was a ↕ idea, graded on the size of the move, so it can\'t be compared.');
  // with our #1 also scored at 7 days, the note names each column's count so 3,553 vs the forward test's 3,528 is explained
  rt.by_days[7].rules['app (current #1)'] = r(0.0025, 1.7, 0.01, 3.4, { n: 3528, not_dir: 25 });
  const y = realtimeView(rt, 4);
  assert.equal(y.shown.split('peek. ')[1], 'Our #1 as shown counts the 495 of these 508 calls (30 days), and 3,528 of 3,600 (7 days) whose #1 was an up-or-down idea, the same calls as the live forward test below. On the rest (4 at 30 days, 25 at 7 days) the #1 was a ↕ idea, graded on the size of the move, so it can\'t be compared.');
  // the forward test (read hourly) already counts a newer day of calls than this table (rescored nightly): no "same calls"
  const fwd = { 7: { beliefs: 3657 }, 30: { beliefs: 634 } };
  const z = realtimeView(rt, 4, fwd);
  assert.ok(!/same calls as the live forward test/.test(z.shown));
  assert.match(z.shown, /3,528 of 3,600 \(7 days\) whose #1 was an up-or-down idea\. On the rest/);
  assert.match(z.shown, /This table is rescored once a day, in the evening after the close\. The live forward test below is updated every hour and has since graded more calls \(634 at 30 days, 3,657 at 7 days\)/);
  assert.equal(realtimeView(rt, 4, { 7: { beliefs: 3528 }, 30: { beliefs: 495 } }).shown, y.shown);   // in step: unchanged
  delete rt.by_days[7].rules['app (current #1)'];
  rt.by_days[30].status = 'ok';
  Object.values(rt.by_days[30].rules).forEach((x, i) => { x.verdict = ['holds', 'unclear', 'reversed'][i % 3]; });
  assert.equal(realtimeView(rt).verdict, 'After 30 days, 2 of 6 ways held up (t 2 or more), 2 are unclear and 2 reversed.');
}
{
  // "Is the edge fading?": trend line + CUSUM alarm (research._decay / _cusum_backtest)
  assert.equal(fadeView({}), null);
  const base = { decay: { slope: -0.012, t_nw: -1.4, start: 0.024, now: 0.005, half_life: null, from: '2024-12-03', to: '2026-07-24' } };
  const a = fadeView({ ...base, cusum: { k: 0.007, h: 0.21, alarm_date: null, alarm: false, n_dates: 429, false_rate: 0.28 } });
  assert.equal(a.mark, 'mixed');
  assert.equal(a.value, 'trend -1.2 pts a year (t -1.4); alarm never went off');
  assert.match(a.text, /^A straight line through it runs from \+2\.4 pts \(Dec '24\) to \+0\.5 pts \(Jul '26\), -1\.2 pts a year: not yet clear from noise/);
  assert.match(a.text, /never went off over the 429 test days\. A steady lead would set it off by chance in about 28% of tests this long\.$/);
  const b = fadeView({ decay: { ...base.decay, t_nw: -2.6, half_life: 0.21 }, cusum: { k: 0.007, h: 0.21, alarm_date: '2026-05-04', alarm: true, n_dates: 429 } });
  assert.equal(b.mark, 'fail');
  assert.match(b.text, /real downward trend, not just noise \(t -2\.6, overlap counted\); at that pace the lead halves in about 3 months/);
  assert.match(b.text, /went off on May 4, 2026 and is still on/);
  assert.equal(fadeView({ decay: { ...base.decay, slope: 0.004, t_nw: 0.5 } }).mark, 'pass');
  // rides into the glance for the subject
  const g2 = luckGlance({ ...sk, ranker: { ...sk.ranker, old_pit: { ...sk.ranker.old_pit, ...base } } });
  const f = g2.rows.find((r) => r.key === 'fade');
  assert.ok(f && f.mark === 'mixed');
}
console.log('luck tests ok');

// A t just under the luck bar never reads as equal to it (prod Dec 5: t 3.25 vs bar 3.33 showed "t 3.3 (needs 3.3)" ✗).
{
  const { fmtT, fmtBar } = await import('./luck.js');
  assert.equal(fmtBar(3.33), '3.33');
  assert.equal(fmtBar(3.3), '3.3');
  assert.equal(fmtT(3.25, 3.33), '3.25');
  assert.equal(fmtT(3.77, 3.33), '3.8');
  assert.equal(fmtT(0.99, 3.33), '1.0');
  assert.equal(fmtT(3.326, 3.33), '3.326');
  assert.equal(fmtT(3.34, 3.33), '3.34');
  const g = luckGlance({ ranker: { active: true, oos: { n: 2703, lift: 0.012, lift_t: 3.77, lift_t_nw: 3.25 } },
    luck: { bar_ever: 3.33, tries_ever: 57, clear_nw: ['x'] } });
  const ov = g.rows.find((r) => r.key === 'overlap');
  assert.equal(ov.mark, 'fail');
  assert.match(ov.value, /^t 3\.25 \(needs 3\.33\)/);
}

// A fixed research rule ordering the live #1 (2026-12-05 brain upgrade) is named as the rule, never "retrained".
{
  const rr = { active: true, kind: 'rule', model: 'rule:avoid right-skewed stocks (-z_rskew)', rule: 'avoid right-skewed stocks (-z_rskew)', oos: { n: 900, lift: 0.0145 } };
  const w = rankerWho(rr);
  assert.equal(w.rule, true);
  assert.equal(w.name, 'the research rule “avoid right-skewed stocks”');
  assert.equal(w.dated, 'last re-checked');
  assert.equal(luckSubject({ ranker: rr }).who, 'the research rule “avoid right-skewed stocks”');
  assert.equal(rankerWho({ kind: 'mlp', model: 'mlp_adj' }).short, 'the retrained model');
  assert.equal(rankerWho({ model: 'rule:x (-z_mom)' }).name, 'the research rule “x”'); // older payload without kind
  assert.equal(ruleLabel('flow (vp_ofi)'), 'flow');
}
console.log('rule ranker naming ok');

// Scorecard sentence (Dec 5 live numbers, older payload: no beat/avg on oos or old_pit): the tiles are the stored #1
// picks (the old way, overlap t 1.91 < 3.33), while today's #1 comes from the retrained model (mix false), which clears
// the bar (overlap t 3.36). The sentence must say which is which, so "can't rule out luck" no longer sits above a luck
// box marked as passing.
{
  const { scorecardNote } = await import('./luck.js');
  const live = {
    top: { n: 4398, beat_rate: 0.534, avg_excess: 0.0229 }, rest: { n: 18881, beat_rate: 0.513, avg_excess: 0.011 },
    luck: { bar_ever: 3.33, tries_ever: 57, n: 2703, app_t: 4.54, app_t_nw: 1.91, app_clears: true, app_clears_nw: false },
    ranker: {
      active: true, mix: false, model: 'mlp', kind: 'mlp',
      oos: { n: 2703, lift: 0.0115, lift_t: 3.66, lift_t_nw: 3.36 },
      old: { n: 2703, lift: 0.0149, lift_t: 4.54, lift_t_nw: 1.91 },
      old_pit: { n: 2703, lift: 0.0053, lift_t: 1.7, lift_t_nw: 0.99 },
    },
  };
  const n = scorecardNote(live);
  assert.match(n.lead, /isn't clear of luck yet: t 1\.9 on 2,703 past test calls, needs 3\.33\./);
  assert.match(n.which, /the old way\. Today's #1 comes from the retrained model below, which does clear that bar on 2,703 past calls it never saw \(t 3\.36\)\./);
  // A ranker that misses the bar says so, with its t near the bar shown on the same scale.
  const miss = JSON.parse(JSON.stringify(live)); miss.ranker.oos.lift_t_nw = 3.25;
  assert.match(scorecardNote(miss).which, /doesn't clear that bar yet either \(t 3\.25 on 2,703/);
  // A research rule is named as the rule; a mixing ranker only "mixes in".
  const rule = JSON.parse(JSON.stringify(live)); Object.assign(rule.ranker, { kind: 'rule', model: 'rule:avoid right-skewed stocks (-z_rskew)' });
  assert.match(scorecardNote(rule).which, /comes from the research rule below/);
  const mix = JSON.parse(JSON.stringify(live)); mix.ranker.mix = true;
  assert.match(scorecardNote(mix).which, /also mixes in the retrained model below/);
  // No active ranker: no "which" line; a clearing stored #1 reads as skill.
  const off = JSON.parse(JSON.stringify(live)); off.ranker.active = false; off.luck.app_clears_nw = true;
  off.ranker.old_pit.lift = 0.0145;
  assert.equal(scorecardNote(off).which, null);
  assert.match(scorecardNote(off).lead, /^The #1 pick is beating/);
  assert.equal(scorecardNote({}), null);
  // Dec 6 live: ranker off, the stored #1 flatters, so the tiles are the no-peek rebuild (+0.5 pts, overlap t 0.99).
  const np = JSON.parse(JSON.stringify(live)); np.ranker.active = false;
  Object.assign(np.ranker.old_pit, { beat: 0.5224, avg: 0.0147 });
  const npn = scorecardNote(np);
  assert.match(npn.lead, /isn't clear of luck yet: t 1\.0, needs 3\.33\./);
  assert.equal(npn.which, null);
}

// Dec 7 live: the research rule "avoid right-skewed stocks" picks the #1 alone. The headline tiles had fallen back to
// the stored graded picks (53% / +1.2 pts, the old way WITH the peek the page calls too generous). Now they are today's
// #1 on the 2,703 test calls it never saw (53% / +1.5 pts, overlap t 2.9 < 3.33: not clear of luck), the same numbers
// as its own box; the old way's numbers stay in the aside and "A catch we found".
{
  const { scoreHeadline, scorecardNote } = await import('./luck.js');
  const live = {
    top: { n: 4398, beat_rate: 0.534, avg_excess: 0.0229 }, rest: { n: 18881, beat_rate: 0.513, avg_excess: 0.011 },
    luck: { bar_ever: 3.33, tries_ever: 58, n: 2703, app_t: 4.52, app_t_nw: 1.91, app_clears: true, app_clears_nw: false },
    ranker: {
      active: true, mix: false, kind: 'rule', rule: 'avoid right-skewed stocks (-z_rskew)',
      oos: { n: 2703, beat: 0.5342, avg: 0.0239, lift: 0.0145, lift_t: 4.96, lift_t_nw: 2.9 },
      old: { n: 2703, beat: 0.5335, avg: 0.0243, lift: 0.0149, lift_t: 4.52, lift_t_nw: 1.91 },
      old_pit: { n: 2703, beat: 0.5224, avg: 0.0147, lift: 0.0053, lift_t: 1.71, lift_t_nw: 0.99 },
    },
  };
  const h = scoreHeadline(live);
  assert.equal(h.basis, 'ranker');
  assert.equal(h.n, 2703);
  assert.equal(h.beat, 0.5342);
  assert.equal(h.edge, 0.0145);
  assert.equal(h.edge_t, 2.9);
  assert.equal(h.clears, false);
  assert.equal(h.pit.lift, 0.0053);
  assert.ok(Math.abs(h.stored.edge - 0.0119) < 1e-9);   // the peek number stays only as the aside
  const n = scorecardNote(live);
  assert.match(n.lead, /isn't clear of luck yet: t 2\.9, needs 3\.33\./);
  assert.equal(n.which, "These are today's #1 picks, chosen by the research rule “avoid right-skewed stocks”; it was picked out of the 58 ways we tested, which is why the bar is 3.33, not 2.");
  // Clearing the bar reads as skill.
  const ok = JSON.parse(JSON.stringify(live)); ok.ranker.oos.lift_t_nw = 3.4;
  assert.equal(scoreHeadline(ok).clears, true);
  assert.match(scorecardNote(ok).lead, /^The #1 pick is beating/);
  // A ranker that only mixes in: the tiles are the old way's no-peek rebuild, and the note says what mixes in.
  const mix = JSON.parse(JSON.stringify(live)); mix.ranker.mix = true;
  assert.equal(scoreHeadline(mix).basis, 'nopeek');
  assert.match(scorecardNote(mix).which, /chosen the old way, rebuilt without the peek; today's #1 also mixes in the research rule below/);
  // Alone but the old way doesn't flatter: no no-peek rebuild to name.
  const fair = JSON.parse(JSON.stringify(live)); fair.ranker.old_pit.lift = 0.0145;
  assert.equal(scoreHeadline(fair).basis, 'ranker');
  assert.equal(scoreHeadline(fair).pit, null);
}
console.log('scorecard headline follows today\'s #1 ok');

// Dec 7 live: the research rule orders the #1, but the glance's real-time row read the forward test's #1 as shown
// (+0.5 pts, the old way's and earlier rankers' picks) under the rule's heading. Its own real-time row is +1.7 pts.
{
  const RULE = 'avoid right-skewed stocks (-z_rskew)';
  const skR = {
    ranker: { active: true, kind: 'rule', model: `rule:${RULE}`, rule: RULE, mix: false,
      oos: { n: 2703, lift: 0.0145, lift_t: 4.96, lift_t_nw: 2.9 } },
    luck: { bar_ever: 3.33, tries_ever: 58, clear_nw: [] },
    realtime: { by_days: {
      7: { n: 3814, dates: 31, rules: { [RULE]: { n: 2792, dates: 31, lift: 0.0053, t: 5.25 } } },
      30: { n: 784, dates: 8, rules: { [RULE]: { n: 784, dates: 8, lift: 0.0166, lift_t: 4.83, lift_t_nw: 13.03, t: 4.83 } } },
    } },
  };
  const fwdR = { by_days: { 7: { beliefs: 3786, lift: 0.003, lift_t_nw: 1.84, ranked: 1150 }, 30: { beliefs: 776, lift: 0.0046, lift_t_nw: 1.32, ranked: 0 } } };
  assert.deepEqual(ruleRealtime(skR), { d: 30, lift: 0.0166, t: 4.83, n: 784, dates: 8, floored: true });
  const live = luckGlance(skR, fwdR).rows.find((r) => r.key === 'live');
  assert.equal(live.mark, 'early');
  assert.equal(live.label, 'Real-time calls, scored after the fact');
  assert.equal(live.value, 'after 30 days: +1.7 pts, t 4.8 (counting every call as independent) on 784 calls made on 8 days; the rule is kept on partly by how it does on these calls, so this has hindsight in it. The 90-day test is what counts');
  assert.equal(forwardWho(skR, fwdR),
    "These grade the #1 each call showed when it was made: at 7 days, 1,150 of 3,786 were ordered by a ranker that was on then, the rest the old way; all 776 at 30 days were the old way's."
    + " Today's #1, the research rule “avoid right-skewed stocks”, scored on the same real-time calls after the fact: +1.7 pts after 30 days (t 4.8 if every call were independent, calls made on 8 days), in the table above."
    + " It is kept on partly by how it does on these calls, so that score has hindsight in it.");
  // A rule whose inputs are still filling in on real-time calls: back to the forward test, labeled as shown.
  const skM = { ...skR, realtime: { by_days: { 30: { rules: { [RULE]: { verdict: 'inputs_missing', n: 0 } } } } } };
  assert.equal(ruleRealtime(skM), null);
  assert.match(luckGlance(skM, fwdR).rows.find((r) => r.key === 'live').value, /^after 30 days: \+0\.5 pts, t 1\.3 \(the #1 each call showed at the time\)/);
  // A trained model on: no rule row, forward row labeled as shown.
  const skT = { ...skR, ranker: { ...skR.ranker, kind: 'mlp', model: 'mlp_adj', rule: null } };
  assert.equal(ruleRealtime(skT), null);
  assert.match(forwardWho(skT, fwdR), /^These grade the #1 each call showed when it was made: at 7 days, 1,150 of 3,786/);
  // Old way on, and every graded call was the old way's: nothing to add. Old payload without `ranked`: nothing.
  assert.equal(forwardWho({ ranker: { active: false } }, { by_days: { 7: { beliefs: 10, ranked: 0 } } }), null);
  assert.equal(forwardWho(skR, { by_days: { 7: { beliefs: 10 } } }), null);
}
console.log('luck forward-who ok');

// "Same inputs as in testing?": shapes from research.serving_skew (test_serving_skew.py's in-session / after-close case)
{
  const { skewView } = await import('./luck.js');
  assert.equal(skewView(null), null);
  assert.equal(skewView({ picks: 0 }), null);
  const v = skewView({
    days: 14, calls: 2, picks: 4, all: { picks: 4, differ: 2, share: 0.5 }, session: { picks: 2, differ: 2, share: 1 },
    outside: { picks: 2, differ: 0, share: 0 }, session_calls: 1, worst: ['rskew', 'mom20'],
    worst_detail: { rskew: { differ_session: 2 }, mom20: { differ_session: 2 } },
    top1: { n: 2, same: 1, session_n: 1, session_same: 0 },
  });
  assert.match(v.result, /4 ideas from 2 real-time calls of the last 14 days the practice way: 50% of ideas matched/);
  assert.match(v.session, /On the 1 call made while the market was open, 2 of 2 ideas had an input that differed, most often right-skew of daily returns and the past month's return\. Outside market hours, all matched\./);
  assert.equal(v.top1, "Read the practice way, today's #1 would have been the same idea on 1 of 2 calls (50%), and on 0 of the 1 made while the market was open.");
  const quiet = skewView({ days: 14, calls: 3, picks: 9, all: { differ: 0, share: 0 }, session: { picks: 0 }, outside: { picks: 9, differ: 0 } });
  assert.match(quiet.session, /None of the sampled calls were made while the market was open/);
  assert.equal(quiet.top1, '');
  // live 2026-12-11: "most often atv and how late it follows the S&P" (a raw research code on the Brain page)
  const atv = skewView({
    days: 14, calls: 60, picks: 298, all: { picks: 298, differ: 59, share: 0.198 }, session: { picks: 65, differ: 55, share: 0.85 },
    outside: { picks: 233, differ: 4, share: 0.017 }, session_calls: 12, worst: ['atv', 'delay', 'reg_calm'],
    worst_detail: { atv: { differ_session: 5 }, delay: { differ_session: 53 }, reg_calm: { differ_session: 1 } },
  });
  assert.match(atv.session, /most often how late it follows the S&P and last month's trading volume vs its usual\./);
  assert.doesNotMatch(atv.session, /\batv\b/);
}
console.log('skewView ok');

// "Same yardstick?": real-time grades are price only, practice ones total return; the box compares on the same calls.
{
  const { yardstickView } = await import('./luck.js');
  assert.equal(yardstickView(null), null);
  // the realtime table ran before total-return grades existed: nothing to say
  assert.equal(yardstickView({ by_days: { 30: { n: 500, rules: { 'app (current #1)': { lift: 0.01 } } } } }), null);
  // columns exist but too few calls have both: say it's coming, no number
  const pend = yardstickView({ by_days: { 30: { n: 500, tr_calls: 10, rules: { 'app (current #1)': { tr: { n: 10 } } } } } });
  assert.match(pend.result, /older grades fill in/);
  assert.equal(pend.spread, null);
  const v = yardstickView({
    by_days: {
      7: { n: 4000, tr_calls: 3990, rules: { 'app (current #1)': { tr: { n: 3900, lift_px: 0.001, lift_tr: 0.0012, beat_px: 0.5, beat_tr: 0.52 } } } },
      30: {
        n: 800, tr_calls: 400,
        rules: {
          'app (current #1)': { tr: { n: 390, lift_px: 0.017, lift_tr: 0.015, beat_px: 0.53, beat_tr: 0.55 } },
          'low volatility': { tr: { n: 400, lift_px: -0.004, lift_tr: 0.002 } },
          'momentum': { tr: { n: 12, lift_px: 0.0, lift_tr: 0.05 } },  // too few: left out
        },
      },
    },
  }, ['app (current #1)', 'low volatility', 'momentum']);
  assert.equal(v.d, 30);
  // 390 < the 400 with both grades: the #1 row skips calls whose #1 was a ↕ idea, and says so
  assert.match(v.result, /on the 390 real-time calls graded 30 days on that have both grades and an up-or-down #1: our #1 as shown led our average idea by \+1\.7 pts on price only and \+1\.5 pts with dividends, and beat the S&P 53% vs 55% of the time\./);
  assert.equal(v.spread, 'For the one other way in the table, counting dividends moves the lead by at most 0.6 pts.');
  assert.match(v.fill, /400 of 800 calls have both grades so far/);
  // live shape, Dec 11: gaps of a few hundredths read "at most 0.04 pts", never "at most 0.0 pts"
  const live = yardstickView({ by_days: { 30: { n: 1419, tr_calls: 1227, rules: {
    'app (current #1)': { tr: { n: 1217, lift_px: 0.0077, lift_tr: 0.0075, beat_px: 0.5053, beat_tr: 0.5094 } },
    'avoid right-skewed stocks (-z_rskew)': { tr: { n: 1227, lift_px: 0.0208, lift_tr: 0.0204 } },
    'illiquidity premium (z_amihud)': { tr: { n: 1227, lift_px: 0.0157, lift_tr: 0.0156 } },
  } } } }, ['app (current #1)', 'avoid right-skewed stocks (-z_rskew)', 'illiquidity premium (z_amihud)']);
  assert.match(live.result, /on the 1,217 real-time calls graded 30 days on that have both grades and an up-or-down #1:/);
  assert.equal(live.spread, 'For the other 2 ways in the table, counting dividends moves the lead by at most 0.04 pts.');
  const tiny = yardstickView({ by_days: { 30: { n: 100, tr_calls: 100, rules: {
    'app (current #1)': { tr: { n: 100, lift_px: 0.01, lift_tr: 0.01, beat_px: 0.5, beat_tr: 0.5 } },
    'x': { tr: { n: 100, lift_px: 0.01, lift_tr: 0.01001 } },
  } } } }, ['app (current #1)', 'x']);
  assert.match(tiny.result, /that have both: our #1/);
  assert.equal(tiny.spread, 'For the one other way in the table, counting dividends moves the lead by less than 0.01 pts.');
}
console.log('yardstickView ok');

// "How much of that lead is likely real?" (research.shrink_lifts): live numbers from Dec 10.
{
  const shrink = { mu: 0.001, tau: 0.0045, n_rules: 42, rules: {
    'avoid right-skewed stocks (-z_rskew)': { lift: 0.0145, se: 0.005, keep: 0.45, lift_eb: 0.007 },
    'app, no look-ahead': { lift: 0.0053, se: 0.0054, keep: 0.41, lift_eb: 0.0028 } } };
  const live = { ranker: { active: true, kind: 'rule', model: 'rule:avoid right-skewed stocks (-z_rskew)',
    rule: 'avoid right-skewed stocks (-z_rskew)', oos: { n: 2703, lift: 0.0145, lift_t: 4.96, lift_t_nw: 2.9 } },
  luck: { bar_ever: 3.33, tries_ever: 58, clear_nw: [], shrink } };
  const z = luckSize(live);
  assert.ok(Math.abs(z.likely - 0.00707) < 1e-4);
  assert.match(z.text, /measured \+1\.5 pts ahead/);
  assert.match(z.text, /expect about \+0\.7 pts\./);
  assert.match(z.text, /42 fixed rules/);
  assert.match(z.text, /about 45%/);
  assert.equal(luckGlance(live).size.text, z.text);
  // the no-peek rebuild uses its own row
  const old = { ...sk, luck: { ...sk.luck, shrink } };
  const z2 = luckSize(old);
  assert.ok(Math.abs(z2.likely - (0.001 + 0.41 * (0.0053 - 0.001))) < 1e-9);
  // a trained model, the stored #1, or no shrink: nothing shown
  assert.equal(luckSize({ ...live, ranker: { ...live.ranker, kind: 'model', model: 'gbm', rule: null } }), null);
  assert.equal(luckSize(sk2), null);
  assert.equal(luckSize(sk), null);
}
// Dec 13 live: "43 fixed rules" sat beside "62 ways we tested" with nothing saying where the other 19 went.
{
  const { leftOutText } = await import('./luck.js');
  const shrink = { mu: 0.0006, tau: 0.0051, n_rules: 43, left_out: { stored: 1, fitted: 15, filling: 1, no_se: 0 }, rules: {
    'avoid right-skewed stocks (-z_rskew)': { lift: 0.0145, se: 0.005, keep: 0.51, lift_eb: 0.008 } } };
  const live = { ranker: { active: true, kind: 'rule', model: 'rule:avoid right-skewed stocks (-z_rskew)',
    rule: 'avoid right-skewed stocks (-z_rskew)', oos: { n: 2703, lift: 0.0145, lift_t: 4.96, lift_t_nw: 2.9 } },
  luck: { bar_ever: 3.35, tries_ever: 62, tests: 60, clear_nw: [], shrink } };
  const z = luckSize(live);
  assert.equal(z.ways, 62);
  assert.match(z.text, /43 fixed rules among the 62 ways we tested/);
  assert.match(z.text, /Of the 62 ways, it leaves out the 15 trained models and blends \(fitted on these same calls, they'd count the same luck twice\), the #1 as stored \(it peeked at later results\), 1 rule whose data is still filling in, and 2 ways no longer tested\.$/);
  // counts that don't add up to the total: say nothing rather than something wrong
  assert.equal(leftOutText({ left_out: { stored: 1, fitted: 3 } }, 43, 62, 60), '');
  // no left_out (older research run): the old sentence, still naming both counts
  assert.equal(leftOutText({}, 43, 62, 60), '');
  // two parts: no serial comma
  assert.equal(leftOutText({ left_out: { stored: 1, fitted: 2 } }, 10, 13, 13),
    " Of the 13 ways, it leaves out the 2 trained models and blends (fitted on these same calls, they'd count the same luck twice) and the #1 as stored (it peeked at later results).");
}
console.log('luck size ok');

// Dec 10 live: on 13 call days the overlap count (t 25.6) came out larger than the plain one (t 7.4), i.e. it couldn't be
// measured; the table showed "t 7.4" as if it were the cautious count. Now flagged (rtFloored) and footnoted.
{
  const { realtimeView, rtFloored } = await import('./luck.js');
  const RULE = 'avoid right-skewed stocks (-z_rskew)';
  assert.equal(rtFloored({ lift_t: 7.4, lift_t_nw: 25.62 }), true);
  assert.equal(rtFloored({ lift_t: 6.98, lift_t_nw: 5.23 }), false);
  assert.equal(rtFloored({ lift_t: 7.4 }), false);
  const rt = { practice_clear: [RULE], verdict_dates: 20, by_days: {
    7: { n: 4453, dates: 36, status: 'too_early', rules: { [RULE]: { n: 4453, dates: 36, lift: 0.0054, lift_t: 6.98, lift_t_nw: 5.23, t: 5.23, practice_lift: 0.0145, practice_t: 4.96 } } },
    30: { n: 1419, dates: 13, status: 'too_early', rules: { [RULE]: { n: 1419, dates: 13, lift: 0.0186, lift_t: 7.4, lift_t_nw: 25.62, t: 7.4, practice_lift: 0.0145, practice_t: 4.96 } } },
  } };
  const v = realtimeView(rt, 4);
  assert.equal(v.floored, true);
  assert.equal(v.rows[0].byDays[30].floored, true);
  assert.equal(v.rows[0].byDays[7].floored, false);
  rt.by_days[30].rules[RULE].lift_t_nw = 3.1;
  rt.by_days[30].rules[RULE].t = 3.1;
  assert.equal(realtimeView(rt, 4).floored, false);
}
console.log('luck real-time floored t ok');

// The research rule's bar: ahead in at least 3 of 4 stretches (research STEADY_MIN), not "every stretch". Live Dec 11.
{
  const { ruleGateText } = await import('./luck.js');
  const o = { lift_t: 4.96, lift_adj_t: 5.43, lift_t_nw: 2.9, pos_blocks: 3, n_blocks: 4, last_block_lift: -0.0039 };
  const g = ruleGateText(o, { bar_ever: 3.34, steady_min: 3 });
  assert.doesNotMatch(g.need, /every stretch/);
  assert.match(g.need, /at least 3 of 4 stretches/);
  assert.match(g.need, /t 3\.34 or more/);
  assert.equal(g.now, "On today's re-check: t 5.0 plain and 5.4 risk-matched, ahead in 3 of 4 stretches (latest -0.4 pts). Counted with calls made close together as one bet, it isn't clear of luck yet (t 2.9); that stricter count isn't part of the bar.");
  assert.match(ruleGateText({ ...o, lift_t_nw: 3.5 }, { bar_ever: 3.34 }).now, /clears the bar too \(t 3\.5\)/);
  const bare = ruleGateText({}, {});
  assert.equal(bare.now, '');
  assert.match(bare.need, /at least 3 of 4 stretches/);
}
console.log('luck rule gate text ok');

// "How many independent stretches back this?" (research._block_t). Dec 11 live numbers: 1,548 30-day real-time calls
// on 14 call days are one stretch; the #1 rule's 90-day test calls span about 7.
{
  const { stretchView, rtFloored, realtimeView } = await import('./luck.js');
  const one = stretchView({ beliefs: 1548, im_q: 1, im_from: '2026-10-28', im_to: '2026-11-10' }, 30);
  assert.equal(one.q, 1);
  assert.equal(one.clears, false);
  assert.match(one.text, /^All 1,548 calls \(Oct 28, 2026 to Nov 10, 2026\) fall within one 30-day stretch/);
  assert.match(one.text, /too early to tell, whatever the t/);
  const seven = stretchView({ n: 2703, im_q: 7, lift_t_im: 2.11, im_need: 2.45, im_lifts: [0.025, 0.0118, 0.0248, -0.0039, 0.01, 0.02, 0.005] }, 90);
  assert.equal(seven.clears, false);
  assert.match(seven.text, /span 7 separate 90-day stretches/);
  assert.match(seven.text, /\+2\.5, \+1\.2, \+2\.5, -0\.4, \+1\.0, \+2\.0, \+0\.5 pts/);
  assert.match(seven.text, /t is 2\.1 across them \(about 2\.5 needed with 7\): not yet clear of luck/);
  assert.doesNotMatch(seven.text, /weak/);
  const three = stretchView({ im_q: 3, lift_t_im: 1.2, im_need: 4.3 }, 90);
  assert.match(three.text, /read it as "not yet", not as a fail/);
  const ok = stretchView({ im_q: 8, lift_t_im: 5.01, im_need: 2.36 }, 90);
  assert.equal(ok.clears, true);
  assert.match(ok.text, /: clear of luck counted this way\.$/);
  assert.equal(stretchView({ lift_t: 3 }), null);
  // floored rows: the stored flag wins (the floored t now equals the plain one)
  assert.equal(rtFloored({ lift_t: 7.38, lift_t_nw: 7.38, overlap_floor: true }), true);
  assert.equal(rtFloored({ lift_t: 7.38, lift_t_nw: 5.1, overlap_floor: false }), false);
  // the real-time "too early" verdict names the stretch count when stored
  const V = realtimeView({ by_days: { 30: { n: 1561, dates: 14, from: '2026-10-28', status: 'too_early', rules: { 'app (current #1)': { n: 1548, lift: 0.0066, lift_t: 2.7, im_q: 1 } } } } });
  assert.match(V.verdict, /made on 14 days, all inside one 30-day stretch of market, and we judge/);
}
console.log('stretch view ok');

// "How good is it?" small print: the tiles read practice calls, so say so, and put the same #1's real-time score beside
// them (live numbers from Dec 13: the rule "avoid right-skewed stocks" orders today's #1).
{
  const { headlineNotes } = await import('./luck.js');
  const live = {"ranker": {"active": true, "mix": false, "kind": "rule", "rule": "avoid right-skewed stocks (-z_rskew)", "oos": {"n": 2703, "beat": 0.5342, "avg": 0.0239, "lift": 0.0145, "lift_t": 4.96, "lift_t_nw": 2.9}}, "luck": {"bar_ever": 3.35}, "rest": {"n": 18881, "beat_rate": 0.513, "avg_excess": 0.011}, "top": {"n": 4398, "beat_rate": 0.534, "avg_excess": 0.0229}, "realtime": {"verdict_dates": 20, "by_days": {"7": {"from": "2026-10-28", "dates": 38, "rules": {"avoid right-skewed stocks (-z_rskew)": {"n": 4715, "dates": 38, "lift": 0.005, "lift_t": 6.64, "t": 4.67}}}, "30": {"from": "2026-10-28", "dates": 15, "rules": {"avoid right-skewed stocks (-z_rskew)": {"n": 1709, "dates": 15, "lift": 0.0172, "lift_t": 7.7, "t": 7.7, "overlap_floor": true}, "app (current #1)": {"n": 1696, "dates": 15, "lift": 0.006, "t": 2.59}}}}}};
  live.realtime.by_days['90'] = { n: 0, status: 'too_few', rules: {} }; // as stored before any 90-day real-time grade
  const N = headlineNotes(live);
  assert.match(N.basis, /^Today's #1, on 2,703 practice calls it never saw\. Practice calls were written in autumn 2026 as of past dates, so hindsight can flatter them\.$/);
  // with a rule on, the no-hindsight number is the #1 each call showed then; the rule's own score is after the fact
  assert.equal(N.realtime, ' On calls made in real time (no hindsight), 30 days on, the #1 each call showed then led its average idea by +0.6 pts on 1,696 calls made on 15 days, too few days to judge yet (we wait for 20). Today\'s rule scores +1.7 pts on the same calls, but it is kept on partly by how it does on them, so that has hindsight in it. The first 90-day grades arrive Jan 27.');
  // enough call days: no "too few" clause; a 90-day row: no "arrive" date
  const later = JSON.parse(JSON.stringify(live));
  later.realtime.by_days['90'] = { from: '2026-10-28', dates: 25, rules: { [live.ranker.rule]: { n: 3000, dates: 25, lift: -0.004, t: -0.8 } } };
  // no as-shown row at that checkpoint: the rule's score alone, still flagged as after the fact
  assert.equal(headlineNotes(later).realtime, ' On calls made in real time, 90 days on, today\'s rule scores -0.4 pts vs its average idea on 3,000 calls made on 25 days, but it is kept on partly by how it does on them, so that has hindsight in it.');
  // the old way's #1 (ranker off): its own real-time row, our #1 as shown
  const off = JSON.parse(JSON.stringify(live));
  off.ranker.active = false;
  const O = headlineNotes(off);
  assert.match(O.basis, /^On 4,398 graded #1 picks, mostly practice calls written in autumn 2026/);
  assert.match(O.realtime, /30 days on: \+0\.6 pts vs its average idea on 1,696 calls made on 15 days/);
  // no real-time rows yet: practice sentence only
  const none = JSON.parse(JSON.stringify(live)); none.realtime = {};
  assert.equal(headlineNotes(none).realtime, '');
  // the boxes above (forward, refreshed after each close) can be ahead of this evening check: say which calls it covers
  const fwd = { by_days: { '30': { beliefs: 1900, days: 17 } } };
  const lagged = JSON.parse(JSON.stringify(live)); lagged.realtime.by_days['30'].to = '2026-11-11';
  assert.match(headlineNotes(lagged, fwd).realtime, /on 1,696 calls made on 15 days, Oct 28 to Nov 11 \(this check is rerun each evening, so it can trail the boxes above, which count 1,900 so far\), too few days/);
  // same count, or no forward: unchanged
  assert.equal(headlineNotes(lagged, { by_days: { '30': { beliefs: 1696 } } }).realtime, N.realtime);
  assert.equal(headlineNotes(lagged).realtime, N.realtime);
  assert.equal(headlineNotes({}), null);
}
console.log('headline notes ok');

// The yardstick beside the #1's beat rate: base_beat on research's test calls, the other ideas' rate on stored picks.
{
  const { beatBase } = await import('./luck.js');
  assert.deepEqual(beatBase({ basis: 'ranker', beat: 0.5342, base: 0.5061 }), { pct: 51, text: 'ideas on average: 51%' });
  assert.deepEqual(beatBase({ basis: 'nopeek', base: 0.4949 }), { pct: 49, text: 'ideas on average: 49%' });
  assert.deepEqual(beatBase({ basis: 'stored', restBeat: 0.513 }), { pct: 51, text: 'the other ideas: 51%' });
  assert.equal(beatBase({ basis: 'ranker', base: null }), null);   // research run from before base_beat existed
  assert.equal(beatBase({ basis: 'ranker' }), null);
  assert.equal(beatBase({ basis: 'stored', restBeat: 0 }), null);  // no other ideas graded
  assert.equal(beatBase(null), null);
}
console.log('beat base ok');

// realtimeHeadline: the live forward test's newest checkpoint, as the Brain page's second headline row (Dec 26 live).
{
  const { realtimeHeadline } = await import('./luck.js');
  assert.equal(realtimeHeadline(null), null);
  assert.equal(realtimeHeadline({ by_days: {} }), null);
  const f = { by_days: {
    7: { beliefs: 6227, top_beat: 0.518, lift: 0.0023, lift_t: 3.42, lift_t_nw: 1.96, overlap_floor: false, im_q: 8, days: 51 },
    30: { beliefs: 3391, top_beat: 0.522, lift: 0.0059, lift_t: 3.86, lift_t_nw: 3.86, overlap_floor: true, im_q: 1, days: 28 },
  } };
  const h = realtimeHeadline(f);
  assert.equal(h.days, 30);                       // the newest checkpoint, like the forward test's own notes
  assert.equal(h.n, 3391);
  assert.equal(h.verdict, 'stretch');             // one 30-day stretch: never "unlikely to be luck", whatever the t
  assert.match(h.beatText, /3,391 calls/);
  assert.match(h.liftText, /too early to tell/);
  // several stretches, overlap measured, t over 2 -> sure; t under 2 -> luck; overlap floored -> luck
  const g = (x) => realtimeHeadline({ by_days: { 30: { beliefs: 900, top_beat: 0.55, lift: 0.004, im_q: 4, ...x } } });
  assert.equal(g({ lift_t_nw: 2.4, overlap_floor: false }).verdict, 'sure');
  assert.equal(g({ lift_t_nw: 1.4, overlap_floor: false }).verdict, 'luck');
  assert.equal(g({ lift_t_nw: 2.4, overlap_floor: true }).verdict, 'luck');
  assert.equal(realtimeHeadline({ by_days: { 30: { beliefs: 10, lift: 0.01 } } }), null);  // no beat rate: nothing shown
}
console.log('realtimeHeadline ok');
