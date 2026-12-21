import assert from 'node:assert/strict';
import { headToHeadView } from './headToHead.js';

const r7 = { ranker_ordered: 2400, no_app0: 1924, n: 476, dates: 12, same: 0.62, gap: 0.0031, t: 1.4, n_diff: 181, gap_diff: 0.0082, ahead: 0.55 };
const r30 = { ranker_ordered: 600, no_app0: 415, n: 40, dates: 3, same: 0.6, gap: -0.004, t: -2.6, n_diff: 16, gap_diff: -0.01, ahead: 0.38 };
const V = headToHeadView({ by_days: { 7: { ranker_vs_app: r7 }, 30: { ranker_vs_app: r30 }, 90: { ranker_vs_app: { ranker_ordered: 0, no_app0: 0, n: 0 } } } });
assert.deepEqual(V.rows[0], { days: 7, calls: '476', same: '62%', gap: '+0.31', differ: '181 · +0.82', ahead: '55%' });
assert.equal(V.rows.length, 2);
assert.equal(V.verdicts[0], "After 7 days the rule's #1 is +0.31 points ahead of the old #1 on the same calls; over 12 call days that could still be luck (t 1.4).");
// few call days: never "unlikely to be luck", even at |t| 2.6
assert.match(V.verdicts[1], /−\u20600\.40 points behind the old #1 .* only 3 days, .* could easily be luck \(t −\u20602\.6\)\. We read it from 10 call days\./);
assert.equal(V.why, " On the 181 calls where they chose different ideas (38% of them), the rule's #1 did better 55% of the time after 7 days.");
assert.match(V.leftText, /1,924 calls the rule ordered before Dec 15, when .* left out \(7 days\)\./);
const sure = headToHeadView({ by_days: { 7: { ranker_vs_app: { ...r7, t: 2.3 } } } });
assert.match(sure.verdicts[0], /over 12 call days that is unlikely to be luck \(t 2\.3\)\.$/);
assert.equal(sure.leftText, ' 1,924 calls the rule ordered before Dec 15, when we began saving the old way\'s pick, are left out.');
// still filling in: a pending line, no figure
const P = headToHeadView({ by_days: { 7: { ranker_vs_app: { ranker_ordered: 1924, no_app0: 1900, n: 24, dates: 1, same: 0.5 } } } });
assert.deepEqual(Object.keys(P), ['pending']);
assert.match(P.pending, /24 of the 30 calls needed are graded 7 days on so far\. We began saving the old way's pick on Dec 15, so the first of them are graded 7 days on from about Dec 23;/);
assert.match(headToHeadView({ by_days: { 7: { ranker_vs_app: { ranker_ordered: 1924, no_app0: 1924, n: 0 } } } }).pending, /no calls are graded/);
assert.equal(headToHeadView({ by_days: { 7: { ranker_vs_app: { error: 'KeyError' } } } }), null);
assert.equal(headToHeadView({ by_days: { 7: { ranker_vs_app: { ranker_ordered: 0, n: 0 } } } }), null);
assert.equal(headToHeadView(undefined), null);
assert.match(headToHeadView({ by_days: { 7: { ranker_vs_app: { ...r7, gap: 0.00002 } } } }).verdicts[0], /is level with the old #1 on the same calls;/);
console.log('headToHead ok');
