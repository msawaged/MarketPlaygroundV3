import assert from 'node:assert/strict';
import { addsToLiveView } from './addsToLive.js';

const live = 'avoid right-skewed stocks (-z_rskew)';
const vxb = { name: 'aggregate volatility risk (-z_vxb)', same_as_live: 0.31, n_diff_live: 1865, lift_diff_live: 0.0062,
  lift_diff_live_t: 2.9, lift_diff_live_t_nw: 2.2, enc_live: 0.0031, enc_live_t: 2.6, enc_live_t_nw: 2.1, enc_same: 0.68 };
const ami = { name: 'illiquidity premium (z_amihud)', same_as_live: 0.22, n_diff_live: 2100, lift_diff_live: -0.0011, lift_diff_live_t: -0.3 };
const V = addsToLiveView({ live, rows: [vxb, ami] });
assert.equal(V.live, 'avoid right-skewed stocks');
assert.equal(V.lead, 'The strongest other way we tested, \u201caggregate volatility risk\u201d, picks the same #1 as \u201cavoid right-skewed stocks\u201d on 31% of test calls. On the 1,865 calls where they pick differently, its #1 is ahead by 0.6 pts (t 2.2, counting overlap honestly).');
assert.equal(V.blend, ' A plain 50/50 blend of the two, no fitted weights, beats \u201cavoid right-skewed stocks\u201d alone by 0.3 pts (t 2.1; it keeps the rule\'s #1 on 68% of calls).');
assert.match(V.verdict, /first sign a second rule could add/);
assert.equal(V.rest, ' Next strongest: \u201cilliquidity premium\u201d agrees 22% of the time, \u22120.1 pts where it differs.');
assert.match(V.honest, /hindsight.*Reporting only/);
// ahead where they differ, blend not clearly better
assert.match(addsToLiveView({ live, rows: [{ ...vxb, enc_live_t_nw: 1.2 }] }).verdict, /blending the two doesn\u2019t clearly help yet/);
// mostly the same pick, nothing clear
assert.match(addsToLiveView({ live, rows: [{ ...vxb, same_as_live: 0.8, lift_diff_live_t_nw: 0.4, enc_live_t_nw: 0.3 }] }).verdict, /re-states the live rule/);
assert.match(addsToLiveView({ live, rows: [{ ...vxb, lift_diff_live_t_nw: -0.4, enc_live_t_nw: 0.3 }] }).verdict, /doesn\u2019t add to the live rule/);
// too few disagreements: no figures, no blend
const few = addsToLiveView({ live, rows: [{ ...vxb, n_diff_live: 40 }] });
assert.match(few.lead, /pick differently on only 40 calls\.$/);
assert.equal(few.blend, '');
assert.equal(few.verdict, ' Too few disagreements to judge yet.');
// nothing to show
assert.equal(addsToLiveView({}), null);
assert.equal(addsToLiveView({ live, rows: [] }), null);
assert.equal(addsToLiveView(null), null);
console.log('addsToLive ok');
