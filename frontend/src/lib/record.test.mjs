import assert from 'node:assert/strict';
import { recordView } from './record.js';

const by = {
  30: { beliefs: 2317, open: { beliefs: 2283, top_beat: 0.5107, top_avg: 0.0083, lift: -0.0045 } },
  7: { beliefs: 5273, open: { beliefs: 5230, top_beat: 0.512, top_avg: 0.0017, lift: 0.00001 } },
};
const V = recordView(by);
assert.deepEqual(V.rows.map((r) => r.days), [7, 30]);
assert.deepEqual(V.rows[0], { days: 7, calls: '5,230', beat: '51.2%', avg: '+0.17%', lead: '0.00 pts' });
assert.equal(V.rows[1].lead, '−\u20600.45 pts');
assert.match(V.leftText, /leaves out the 43 calls that came from people/);          // the widest gap, not 43 + 34
assert.equal(recordView({ 7: { beliefs: 5, open: { beliefs: 5, top_beat: 1, top_avg: 0, lift: 0 } } }).leftText, '');
assert.equal(recordView({ 7: { beliefs: 5 } }), null);                     // an older server: nothing shown
assert.equal(recordView(undefined), null);
console.log('record ok');
