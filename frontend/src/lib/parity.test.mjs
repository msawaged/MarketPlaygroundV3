import assert from 'node:assert/strict';
import { pairText } from './parity.js';

const t = pairText({ total: 998.69, payout_today: 998.69, payout: 1000, rate: 0.04 }, 'SPY', 'Fri, Jan 8');
assert.ok(t.startsWith('YES + NO cost $998.69 together, not $1,000.'), t);
assert.ok(t.includes('Wherever SPY closes on Fri, Jan 8, the two spreads pay $1,000 between them'), t);
assert.ok(t.includes('valued today at the 4% a year'), t);
assert.ok(t.includes('put-call parity'), t);
assert.equal(pairText(null, 'SPY', 'Fri, Jan 8'), '');
assert.equal(pairText({ total: 0, payout: 1000, rate: 0.04 }, 'SPY'), '');
const u = pairText({ total: 498.2, payout_today: 498.2, payout: 500, rate: 0.04 }, 'NVDA');
assert.ok(u.includes('$498.20 together, not $500.') && u.includes('Wherever NVDA closes, the'), u);
console.log('parity ok');
