import assert from 'node:assert/strict';
import { addsToLiveView } from './addsToLive.js';

const live = 'avoid right-skewed stocks (-z_rskew)';
const vxb = { name: 'aggregate volatility risk (-z_vxb)', same_as_live: 0.31, n_diff_live: 1865, lift_diff_live: 0.0062,
  lift_diff_live_t: 2.9, lift_diff_live_t_nw: 2.2, enc_live: 0.0031, enc_live_t: 2.6, enc_live_t_nw: 2.1, enc_same: 0.68 };
const ami = { name: 'illiquidity premium (z_amihud)', same_as_live: 0.22, n_diff_live: 2100, lift_diff_live: -0.0011, lift_diff_live_t: -0.3 };
const V = addsToLiveView({ live, rows: [vxb, ami] });
assert.equal(V.live, 'avoid right-skewed stocks');
assert.equal(V.lead, 'The other way with the surest lead (highest t), \u201caggregate volatility risk\u201d, picks the same #1 as \u201cavoid right-skewed stocks\u201d on 31% of test calls. On the 1,865 calls where they pick differently, its #1 is ahead by 0.6 pts (t 2.2, counting overlap honestly).');
assert.equal(V.blend, ' A plain 50/50 blend of the two, no fitted weights, beats \u201cavoid right-skewed stocks\u201d alone by 0.3 pts (t 2.1; it keeps the rule\'s #1 on 68% of calls).');
assert.match(V.verdict, /first sign a second rule could add/);
assert.equal(V.rest, ' Next strongest: \u201cilliquidity premium\u201d agrees 22% of the time and trails by 0.1 pts where they differ.');
assert.match(V.honest, /hindsight.*Reporting only/);
// ahead where they differ, blend not clearly better
assert.match(addsToLiveView({ live, rows: [{ ...vxb, enc_live_t_nw: 1.2 }] }).verdict, /blending the two doesn\u2019t clearly help yet/);
// mostly the same pick, nothing clear
assert.match(addsToLiveView({ live, rows: [{ ...vxb, same_as_live: 0.8, lift_diff_live_t_nw: 0.4, enc_live_t_nw: 0.3 }] }).verdict, /re-states the live rule/);
assert.match(addsToLiveView({ live, rows: [{ ...vxb, lift_diff_live_t_nw: 0.4, enc_live_t_nw: 0.3 }] }).verdict, /Neither the head-to-head nor the blend/);
// Dec 30 live numbers (coskew): trails where they differ (t -1.5), blend +0.2 (t 0.5): say today's rule is the one ahead
const cosk = { name: 'negative coskewness premium (-z_coskew)', same_as_live: 0.2863, n_diff_live: 1929, lift_diff_live: -0.0086,
  lift_diff_live_t_nw: -1.51, enc_live: 0.0018, enc_live_t_nw: 0.53, enc_same: 0.589, lift_eb: 0.0068 };
assert.match(addsToLiveView({ live, rows: [cosk] }).verdict, /today\u2019s rule is ahead, though not by more than luck/);
assert.match(addsToLiveView({ live, rows: [{ ...cosk, lift_diff_live_t_nw: -2.4 }] }).verdict, /today\u2019s rule does clearly better/);
assert.match(addsToLiveView({ live, rows: [{ ...cosk, enc_live_t_nw: 2.3 }] }).verdict, /blend does beat the rule alone/);
// ranked by likely size (research.vs_live with shrink): say so, with today's rule's likely lead beside it
const L = addsToLiveView({ live, order: 'likely', live_lift_eb: 0.0084, rows: [{ ...vxb, lift_eb: 0.0076 }, cosk] });
assert.equal(L.lead.split(' picks')[0], 'The other way with the biggest lead once luck is allowed for, \u201caggregate volatility risk\u201d (likely about +0.8 pts over the average idea; today\u2019s rule: +0.8),');
assert.match(L.rest, /\u201cnegative coskewness premium\u201d agrees 29% of the time and trails by 0.9 pts where they differ\.$/);
// too few disagreements: no figures, no blend
const few = addsToLiveView({ live, rows: [{ ...vxb, n_diff_live: 40 }] });
assert.match(few.lead, /pick differently on only 40 calls\.$/);
assert.equal(few.blend, '');
assert.equal(few.verdict, ' Too few disagreements to judge yet.');
// nothing to show
assert.equal(addsToLiveView({}), null);
assert.equal(addsToLiveView({ live, rows: [] }), null);
assert.equal(addsToLiveView(null), null);
// a blend within 0.05 pts reads "level", not "trails by 0.0 pts"
assert.equal(addsToLiveView({ live, rows: [{ ...cosk, enc_live: -0.0004, enc_live_t_nw: -0.07 }] }).blend, ' A plain 50/50 blend of the two, no fitted weights, is level with \u201cavoid right-skewed stocks\u201d alone (under 0.05 pts apart, t -0.1; it keeps the rule\'s #1 on 59% of calls).');
console.log('addsToLive ok');
