// Run: node frontend/src/lib/sizing.test.mjs
import assert from 'node:assert/strict';
import { parseAmount, toDollars, buyPlan, contractsFor, overCash, sellPlan, weightTxt, optionTicket, heldForOrders, niceUp, contractPicks, fillNote } from './sizing.js';

assert.equal(parseAmount('$2,500'), 2500);
assert.equal(parseAmount('12.5'), 12.5);
assert.equal(parseAmount(''), 0);
assert.equal(parseAmount('-3'), 3); // the minus sign is stripped: amounts are sizes, never negative
// a decimal comma (iPhone keypad outside the US) is a decimal point, never a 10x size; thousands commas still work
assert.equal(parseAmount('2,5'), 2.5);
assert.equal(parseAmount('12,75'), 12.75);
assert.equal(parseAmount('0,5'), 0.5);
assert.equal(parseAmount('1,000,000'), 1000000);
assert.equal(parseAmount('2,500.50'), 2500.5);
assert.equal(toDollars('pct', '2,5', 100000), 2500);

// 2.5% of a $102,000 account is $2,550; percent above 100 is capped
assert.equal(toDollars('pct', '2.5', 102000), 2550);
assert.equal(toDollars('pct', '150', 1000), 1000);
assert.equal(toDollars('usd', '750', 102000), 750);
assert.equal(toDollars('pct', '5', 0), 0);

// $2,550 of a $182.40 stock: 13.9802 shares, ~2.5% of the account, cash left, adding to 10 shares held
const b = buyPlan(2550, 182.4, { accountValue: 102000, cash: 40000, held: 10 });
assert.equal(b.shares, 13.9802);
assert.ok(Math.abs(b.weight - 2.5) < 0.01);
assert.ok(Math.abs(b.weightAfter - ((23.9802 * 182.4) / 102000) * 100) < 1e-9);
assert.ok(Math.abs(b.cashLeft - (40000 - 13.9802 * 182.4)) < 1e-6);
assert.equal(b.over, false);
assert.equal(buyPlan(50000, 100, { accountValue: 100000, cash: 40000 }).over, true);

// contracts that fit: $1,000 at $230 a contract is 4; $100 buys none; capped at the server's 1,000
assert.equal(contractsFor(1000, 230), 4);
assert.equal(contractsFor(100, 230), 0);
assert.equal(contractsFor(1e9, 1), 1000);
assert.equal(contractsFor(460, 230), 2); // exact fit counts

// a contract count typed by hand can cost more than the cash (Close Call, 1,000 contracts = 557% of the account)
assert.equal(overCash(1000, 556.58, 100000), true);
assert.equal(overCash(179, 556.58, 100000), false);
assert.equal(overCash(2, 500, 1000), false);          // exactly the cash fits
assert.equal(overCash(1000, 556.58, null), false);    // cash not loaded yet: don't block
assert.equal(overCash(0, 556.58, 100), false);

// selling: any %, any dollars; nearly everything sells everything
const pos = { quantity: 13.7061, current_price: 182.4 };
const s33 = sellPlan(pos, 'pct', '33');
assert.equal(s33.qty, 4.523);
assert.equal(s33.all, false);
assert.ok(Math.abs(s33.left - 9.1831) < 1e-9);
assert.equal(sellPlan(pos, 'pct', '100').all, true);
assert.equal(sellPlan(pos, 'pct', '120').tooMuch, true);
const s1k = sellPlan(pos, 'usd', '1000');
assert.equal(s1k.qty, 5.4824);
assert.equal(sellPlan(pos, 'usd', '2499.50').all, true);   // would leave 49 cents
assert.equal(sellPlan(pos, 'usd', '9999').tooMuch, true);
assert.equal(sellPlan(pos, 'usd', '').qty, 0);

// Quick picks scaled to one contract (live Close Calls, Dec 7: SPY $433.59/$365.45, TSLA $886.24/$1,111.35)
assert.equal(niceUp(433.59), 500);
assert.equal(niceUp(1111.35), 1500);
assert.equal(niceUp(0.4336), 0.5);
assert.equal(niceUp(2222.7), 2500);
assert.equal(niceUp(1000), 1000);
assert.deepEqual(contractPicks(433.59, { accountValue: 100000 }), { usd: [500, 1000, 1500, 2500], pct: [0.5, 1, 1.5, 2.5] });
const ts = contractPicks(1111.35, { accountValue: 100000 });
assert.deepEqual(ts.usd, [1500, 2500, 4000, 6000]);
assert.ok(ts.usd.every((u, i) => contractsFor(u, 1111.35) >= [1, 2, 3, 5][i])); // each pick buys what it promises
assert.ok(ts.pct.every((p, i) => contractsFor(toDollars('pct', String(p), 100000), 1111.35) >= [1, 2, 3, 5][i]));
const fb = { usd: [100, 250], pct: [1, 2] };
assert.equal(contractPicks(null, { fallback: fb }), fb);                 // no price yet: the fixed picks
assert.deepEqual(contractPicks(200, { fallback: fb }).pct, [1, 2]);      // account not loaded: fixed % picks
assert.ok(contractPicks(60000, { accountValue: 100000 }).pct.every((p) => p <= 100));
// a $19,118 protective put, $100k account, $95k spare cash: no "$100,000" / "100%" pick the ticket would refuse
const ppPicks = contractPicks(19118, { accountValue: 100000, cash: 95000 });
assert.deepEqual(ppPicks, { usd: [20000, 40000, 60000], pct: [20, 40, 60] });
assert.deepEqual(contractPicks(19118, { accountValue: 100000 }).usd, [20000, 40000, 60000, 100000]); // cash unknown
assert.deepEqual(contractPicks(19118, { accountValue: 100000, cash: 100000 }).usd, [20000, 40000, 60000, 100000]);
assert.deepEqual(contractPicks(19118, { accountValue: 100000, cash: 5000 }), { usd: [20000], pct: [20] }); // first stays
assert.deepEqual(contractPicks(433.59, { accountValue: 100000, cash: 95000 }).usd, [500, 1000, 1500, 2500]); // untouched


// weights on a ticket: a $32 Close Call on a $100k account isn't "0.0% of account"; part of a position isn't "100%"
assert.equal(weightTxt((32.14 / 100000) * 100), 'under 0.1%');
assert.equal(weightTxt(0.05), '0.1%');
assert.equal(weightTxt(0), '0.0%');
assert.equal(weightTxt(2.54), '2.5%');
assert.equal(weightTxt(12.6), '13%');
assert.equal(weightTxt(99.7), 'over 99%');
assert.equal(weightTxt(100), '100%');
assert.equal(weightTxt(NaN), '');

// Options ticket: each % sits next to its own number. Protective put: 100 NVDA @ $185 + a $3.95 put ties up $18,895
// (19% of $100,000) but can lose only $1,645 (1.6%).
const pp = optionTicket(1, 18895, -1645, 100000);
assert.equal(pp.total, 18895);
assert.equal(pp.worst, 1645);
assert.equal(pp.totalPct, '19%');
assert.equal(pp.worstPct, '1.6%');
// a $649 debit spread x 3: worst case is the debit
const sp = optionTicket(3, 649, 649, 100000);
assert.equal(sp.total, 1947);
assert.equal(sp.worstPct, '1.9%');
assert.equal(optionTicket(2, 649, 649, 0).totalPct, ''); // no account loaded: no %

// Cash held for share buys waiting for the open
assert.equal(heldForOrders({ cash_balance: 100000, buying_power: 96500.0071 }), 100000 - 96500.0071);
assert.equal(heldForOrders({ cash_balance: 100000, buying_power: 100000 }), 0);
assert.equal(heldForOrders({ cash_balance: 50000, buying_power: 49999.8 }), 0); // rounding dust isn't "held"
assert.equal(heldForOrders(null), 0);
assert.equal(heldForOrders({ cash_balance: 100000, buying_power: 99750, short_margin: 250 }), 0); // short margin isn't an order
assert.equal(heldForOrders({ cash_balance: 100000, buying_power: 98750, short_margin: 250 }), 1000);

// A practice options trade that fills at a different price than the card showed says so (card $4,044, filled $4,180).
assert.equal(fillNote(4044, 4180), "That's $136 more than the card's $4,044: prices are re-read from the latest quotes when you trade.");
assert.equal(fillNote(4044, 3900), "That's $144 less than the card's $4,044: prices are re-read from the latest quotes when you trade.");
assert.equal(fillNote(4044, 4050), ''); // within 0.5%
assert.equal(fillNote(250, 250.6), ''); // within $1
assert.equal(fillNote(0, 4180), '');
assert.equal(fillNote(4044, undefined), '');
console.log('sizing tests passed');
