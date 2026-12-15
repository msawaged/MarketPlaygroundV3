import assert from 'node:assert/strict';
import { explainRows, explainSummary, explainNote, explainTitle } from './pnlExplain.js';

const e = { time: -41.25, stock: 152.5, vol: 12.1, dividends: 0, rest: 0, total: 123.35, days: 28, open_spot: 100, spot: 104.2 };

// marked at today's vols: a volatility row, and the rows add up to the total
let rows = explainRows(e, 'XYZ', 'today');
assert.deepEqual(rows.map((r) => r.k), ['stock', 'time', 'vol']);
assert.equal(rows[0].label, 'XYZ up from $100.00 to $104.20');
assert.equal(rows[0].text, '+$152.50');
assert.equal(rows[1].text, '−$41.25');
assert.equal(rows[1].label, 'Time: 28 days closer to expiry');
assert.ok(Math.abs(rows.reduce((a, r) => a + r.v, 0) - e.total) < 0.005);

// opening vols: no volatility row, and the note says why
rows = explainRows({ ...e, vol: 0, total: 111.25 }, 'XYZ', 'one_vol');
assert.deepEqual(rows.map((r) => r.k), ['stock', 'time']);
assert.match(explainNote(e, 'one_vol'), /no step for volatility/);
assert.match(explainNote(e, 'today'), /first 28 days passing at the opening price \(\$100\.00\)/);

// dividends and the rest only when they're there
rows = explainRows({ ...e, dividends: 82, rest: 0.01 }, 'XYZ', 'opened');
assert.deepEqual(rows.map((r) => r.k), ['stock', 'time', 'dividends', 'rest']);

// opened today, stock down
rows = explainRows({ ...e, days: 0, time: 0, spot: 98 }, 'XYZ', 'opened');
assert.equal(rows[0].label, 'XYZ down from $100.00 to $98.00');
assert.equal(rows[1].label, 'Time (opened today)');
assert.equal(explainSummary({ ...e, time: 0 }), 'stock\u00a0+$153');
assert.equal(explainSummary(e), 'stock\u00a0+$153 · time\u00a0−$41');
assert.match(explainNote({ ...e, days: 0 }, 'opened'), /^Re-priced in steps with the same model as the trade's value: the stock's move from \$100\.00 to \$104\.20, with no step/);

// just opened, stock unchanged: no "move from $100.00 to $100.00", and a neutral title while it's even
const flat = { time: 0, stock: 0, vol: 0, dividends: 0, rest: 0, total: 0, days: 0, open_spot: 100, spot: 100 };
assert.equal(explainRows(flat, 'XYZ', 'today')[0].label, 'XYZ unchanged at $100.00');
assert.match(explainNote(flat, 'today'), /the stock's move \(none yet: still at its opening price, \$100\.00\), then each strike/);
assert.doesNotMatch(explainNote(flat, 'today'), /from \$100\.00 to \$100\.00/);
assert.match(explainNote({ ...flat, days: 3 }, 'today'), /then the stock's move \(none: still \$100\.00\), then/);
assert.equal(explainTitle(flat), 'Where a gain or loss would come from');
assert.equal(explainTitle(e), 'Where the gain came from');
assert.equal(explainTitle({ ...e, total: -5 }), 'Where the loss came from');

assert.equal(explainRows(null, 'XYZ', 'today'), null);
console.log('pnlExplain tests passed');
