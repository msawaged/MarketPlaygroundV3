import assert from 'node:assert/strict';
import { afterCostsView } from './afterCosts.js';

const net = { calls: 2400, cover: 0.97, cost: 0.0016, cost_med: 0.0005, cost_avg: 0.0011, gross_avg: 0.0083, gross_lift: 0.0039,
  top_avg: 0.0067, lift: 0.0034, lift_t: 2.4, lift_t_nw: 1.31, overlap_floor: false, spy: 0.0000015 };
const by = { 30: { beliefs: 2470, net }, 7: { beliefs: 5404, net: { ...net, lift: -0.0002, gross_lift: 0.0003, cover: 0.999 } } };
const V = afterCostsView(by);
assert.deepEqual(V.rows[1], { days: 30, cost: '0.16%', costAvg: '0.11%', before: '+0.39', after: '+0.34' });
assert.equal(V.rows[0].after, '−\u20600.02');
assert.match(V.verdict, /After 30 days and costs, the #1 leads our average idea by 0\.34 pts, which could still be luck \(t 1\.3\)\. Against the S&P it did \+0\.67% \(\+0\.83% before costs\)/);
assert.match(V.typical, /Half of those #1s cost 0\.05% or less; SPY, the most traded fund, costs under 0\.01%/);
assert.match(V.cover, /\(2,400 of 2,470 after 30 days\)/);
assert.match(afterCostsView({ 7: by[7] }).cover, /2,400 of 5,404 after 7 days/);
assert.equal(afterCostsView({ 7: { ...by[7], beliefs: 2400 } }).cover, '');  // every call counted: no note
const one = (o) => afterCostsView({ 30: { net: { ...net, ...o } } }).verdict;
assert.match(one({ lift: -0.0034, lift_t_nw: -2.4 }), /trails our average idea by 0\.34 pts, which is unlikely to be luck \(t -2\.4\)/);
assert.match(one({ lift_t_nw: 2.4, overlap_floor: true }), /could still be luck \(t 2\.4 if every call were independent\)/);
assert.match(one({ lift: 0.00001 }), /nothing is left of the lead/);
assert.equal(afterCostsView({ 7: { net: { calls: 10, cover: 0.4 } } }), null);  // still measuring: no figure
assert.equal(afterCostsView({ 7: { beliefs: 5 } }), null);
assert.equal(afterCostsView(undefined), null);
console.log('afterCosts ok');
