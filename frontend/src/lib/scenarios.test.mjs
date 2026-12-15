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
assert.equal(scenarioHeads(sc, 'NVDA', new Date('2027-01-05T12:00:00')).expiry, 'At expiry, Feb 12');
// a different year keeps its year: on Dec 15, 2026, a Dec 17, 2027 expiry must not read as two days away
assert.equal(scenarioHeads({ ...sc, expiration: '2027-12-17' }, 'AMD', new Date('2026-12-15T12:00:00')).expiry, 'At expiry, Dec 17, 2027');
assert.equal(scenarioHeads(sc, 'NVDA', new Date('2026-12-15T12:00:00')).expiry, 'At expiry, Feb 12, 2027');

assert.match(scenarioVolLine(sc, 'today').replace(/\u2060/g, ''), /rose 5 points today: \+\$61; if it fell 5: −\$59\.$/);
assert.match(scenarioVolLine(sc, 'one_vol'), /won't move with them/);
assert.match(scenarioVolLine(sc, 'today'), /: \+\u2060\$61; .*: −\u2060\$59/);

const note = scenarioNote(sc, 'NVDA');
assert.match(note, /one is about 12\.1%/);
assert.match(note, /to Feb 12, 2027/);
assert.doesNotMatch(note, /dividends its shares/);
assert.match(scenarioNote({ ...sc, later_divs: 50, mixed_expiry: true }, 'KO'), /plus \$50 of dividends.*expire on different days/);
// a calendar: the expiry column doesn't claim every option is at its exercise value
assert.match(scenarioNote({ ...sc, mixed_expiry: true }, 'CMG'), /each option expiring that day is worth what exercising pays at that close, and the later ones are still priced by the model/);
assert.doesNotMatch(scenarioNote({ ...sc, mixed_expiry: true }, 'CMG'), /"At expiry": each option is worth/);

console.log('scenarios ok');
