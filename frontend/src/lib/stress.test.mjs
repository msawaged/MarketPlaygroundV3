import assert from 'node:assert/strict';
import { stressWhen, stressPct, stressUsd, stressRows, stressNote, stressByBeta } from './stress.js';

const list = [
  { key: 'tariffs-2025', label: '2025 tariff sell-off', start: '2025-02-19', end: '2025-04-08', spy_pct: -18.7, usd: -4210, pct: -4.2, options_usd: -900, by_beta: [] },
  { key: 'bear-2022', label: '2022 bear market', start: '2022-01-03', end: '2022-10-12', spy_pct: -24.5, usd: 315, pct: 0.3, options_usd: 0, by_beta: ['CRWV'] },
];
assert.equal(stressWhen('2025-02-19', '2025-04-08'), 'Feb 19 – Apr 8, 2025');
assert.equal(stressWhen('2021-12-01', '2022-01-05'), 'Dec 1, 2021 – Jan 5, 2022');
assert.equal(stressPct(-18.7), '−⁠18.7%');
assert.equal(stressPct(0), '0.0%');
assert.equal(stressUsd(-4210), '−⁠$4,210');
assert.equal(stressUsd(315), '+⁠$315');
const rows = stressRows(list);
assert.equal(rows[0].when, 'Feb 19 – Apr 8, 2025');
assert.equal(rows[0].tone, 'down');
assert.equal(rows[1].tone, 'up');
assert.deepEqual(stressByBeta(list), ['CRWV']);
assert.match(stressNote(list, true), /except CRWV, which didn't trade then/);
assert.match(stressNote(list, true), /volatility usually jumps/);
assert.doesNotMatch(stressNote(list, false), /volatilit/);
assert.equal(stressNote([], true), null);
console.log('stress ok');
