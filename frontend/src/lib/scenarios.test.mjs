import assert from 'node:assert/strict';
import { scenarioRows, scenarioSummary, scenarioHeads, scenarioVolLine, scenarioNote } from './scenarios.js';

const sc = {
  rows: [
    { move: -0.3, price: 70, now: -812.4, expiry: -1000 },
    { move: -0.15, price: 85, now: -520.6, expiry: -1000 },
    { move: -0.05, price: 95, now: -150.2, expiry: -310 },
    { move: 0, price: 100, now: 12.49, expiry: 190 },
    { move: 0.05, price: 105, now: 190.5, expiry: 690 },
    { move: 0.15, price: 115, now: 640, expiry: 1500 },
    { move: 0.3, price: 130, now: 1310, expiry: 1500 },
  ],
  expiration: '2027-02-12', days: 60, sd: 0.1214, now: 12.49, vol_shift: 0.05, vol_up: 61.2, vol_down: -58.7,
  mixed_expiry: false, later_divs: 0,
};

const rows = scenarioRows(sc);
assert.equal(rows.length, 7);
assert.deepEqual(rows.map((r) => r.move), ['−30%', '−15%', '−5%', 'Now', '+5%', '+15%', '+30%']);
assert.equal(rows[3].here, true);
assert.equal(rows[3].now, '+$12');
assert.equal(rows[0].expiry, '−$1,000');
assert.equal(rows[0].price, '$70.00');
assert.equal(scenarioRows(null), null);

assert.equal(scenarioSummary(sc), '−15% −$521 · +15% +$640');
assert.equal(scenarioHeads(sc, 'NVDA').expiry, 'At expiry, Feb 12');

assert.match(scenarioVolLine(sc, 'today').replace(/\u2060/g, ''), /rose 5 points today: \+\$61; if it fell 5: −\$59\.$/);
assert.match(scenarioVolLine(sc, 'one_vol'), /won't move with them/);
assert.match(scenarioVolLine(sc, 'today'), /: \+\u2060\$61; .*: −\u2060\$59/);

const note = scenarioNote(sc, 'NVDA');
assert.match(note, /one is about 12\.1%/);
assert.match(note, /to Feb 12, 2027/);
assert.doesNotMatch(note, /dividends its shares/);
assert.match(scenarioNote({ ...sc, later_divs: 50, mixed_expiry: true }, 'KO'), /plus \$50 of dividends.*expire on different days/);

console.log('scenarios ok');
