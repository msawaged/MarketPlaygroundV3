import assert from 'node:assert/strict';
import { longsShortsView } from './longsShorts.js';

const side = (n, lift, t) => ({ n, lift, lift_t_nw: t, thin: n < 500 });
// long-side edge: says so, with both sides' numbers
let v = longsShortsView({ min_calls: 500, live: { name: 'x', bull: side(1400, 0.012, 3.1), bear: side(1300, -0.001, -0.2), dir_gap: 0.013, dir_gap_t_nw: 2.4 } });
assert.match(v.text, /1,400 bullish calls its #1 led the average idea by \+1\.2 pts \(t 3\.1\)/);
assert.match(v.text, /1,300 bearish calls its #1 led the average idea by \u22120\.1 pts \(t -0\.2\)/);
assert.match(v.text, /mostly on the long \(bullish\) side \(1\.3 pts apart, t 2\.4\)/);
assert.doesNotMatch(v.text, /read it loosely/);
// no clear gap, thin short side
v = longsShortsView({ min_calls: 500, live: { name: 'x', bull: side(900, 0.006, 1.5), bear: side(300, 0.004, 0.6), dir_gap: 0.002, dir_gap_t_nw: 0.3 } });
assert.match(v.text, /not clearly different \(0\.2 pts apart, t 0\.3\)/);
assert.match(v.text, /The bearish side has under 500 calls/);
// short-side edge
v = longsShortsView({ live: { bull: side(800, 0.0, 0), bear: side(800, 0.02, 3), dir_gap: -0.02, dir_gap_t_nw: -2.5 } });
assert.match(v.text, /short \(bearish\) side/);
// nothing to say
assert.equal(longsShortsView(null), null);
assert.equal(longsShortsView({ live: null, top: [] }), null);
assert.equal(longsShortsView({ live: { bull: { n: 10 }, bear: side(800, 0.01, 2) } }), null);
console.log('longsShorts ok');
