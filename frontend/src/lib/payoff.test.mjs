// Run: node frontend/src/lib/payoff.test.mjs
import assert from 'node:assert/strict';
import { bsPrice, divWords, optionValue, buildModel, unitPnl, summarize, sizePosition, scenarios, money } from './payoff.js';

const today = new Date('2026-10-27T15:00:00Z');
const near = (a, b, tol) => assert.ok(Math.abs(a - b) <= tol, `${a} !~ ${b} (±${tol})`);

// Black-Scholes sanity: put-call parity
const S = 100, K = 100, T = 0.5, v = 0.3;
near(bsPrice(S, K, T, v, 'call') - bsPrice(S, K, T, v, 'put'), S - K * Math.exp(-0.04 * T), 1e-3);
assert.equal(bsPrice(120, 100, 0, v, 'call'), 20);

// Bull call spread 205/230, debit 14.2 - 5.1 = 9.1
const bcs = buildModel({ type: 'Bull Call Spread', vol: 0.3, trade_legs: [
  { action: 'Buy', option_type: 'Call', strike_price: 205, est_premium: 14.2, quantity: 1, expiration: '2027-02-19', instrument: 'option' },
  { action: 'Sell', option_type: 'Call', strike_price: 230, est_premium: 5.1, quantity: 1, expiration: '2027-02-19', instrument: 'option' },
] }, 204.6, today);
assert.equal(bcs.kind, 'options');
near(bcs.capitalPerUnit, 910, 0.01);
near(unitPnl(bcs, 150), -910, 0.01);          // below both strikes at expiry: lose the debit
near(unitPnl(bcs, 300), 2500 - 910, 0.01);    // above both: width - debit
const sb = summarize(bcs);
near(sb.maxProfit, 1590, 1); near(sb.maxLoss, -910, 1);
assert.equal(sb.breakevens.length, 1); near(sb.breakevens[0], 214.1, 0.3);
assert.equal(sb.unlimitedUp, false);
// before expiry the curve is smoother: value at the money is between the extremes
const mid = unitPnl(bcs, 214.1, 30);
assert.ok(mid > -910 && mid < 1590);

// Sizing: $500 < one contract -> 1 contract with a note; $5000 -> 5 contracts
assert.equal(sizePosition(bcs, 500).units, 1);
assert.match(sizePosition(bcs, 500).note, /One contract/);
assert.equal(sizePosition(bcs, 5000).units, 5);
const sc = scenarios(bcs, 5000);
assert.equal(sc.length, 3);
near(sc[0].pnl, -4550, 1);                     // falls 20% -> lose 5 x 910

// Long call: unlimited upside
const lc = buildModel({ type: 'Long Call', vol: 0.3, trade_legs: [
  { action: 'Buy', option_type: 'Call', strike_price: 100, est_premium: 8, quantity: 1, expiration: '2027-01-15', instrument: 'option' }] }, 100, today);
assert.equal(summarize(lc).unlimitedUp, true);
assert.equal(money(summarize(lc).maxProfit), 'Unlimited');

// Iron condor: credit trade, capital = wing - credit
const ic = buildModel({ type: 'Iron Condor', vol: 0.25, trade_legs: [
  { action: 'Buy', option_type: 'Put', strike_price: 80, est_premium: 0.5, instrument: 'option', expiration: '2027-01-15' },
  { action: 'Sell', option_type: 'Put', strike_price: 90, est_premium: 1.5, instrument: 'option', expiration: '2027-01-15' },
  { action: 'Sell', option_type: 'Call', strike_price: 110, est_premium: 1.5, instrument: 'option', expiration: '2027-01-15' },
  { action: 'Buy', option_type: 'Call', strike_price: 120, est_premium: 0.5, instrument: 'option', expiration: '2027-01-15' }] }, 100, today);
near(ic.netPremium, -2, 1e-9);
near(ic.capitalPerUnit, 800, 0.01);
near(unitPnl(ic, 100), 200, 0.01);
near(unitPnl(ic, 50), -800, 0.01);
assert.equal(summarize(ic).breakevens.length, 2);

// Stock
const st = buildModel({ type: 'Buy Stock', trade_legs: [{ action: 'Buy', instrument: 'stock' }] }, 50, today);
assert.equal(st.kind, 'stock');
near(unitPnl(st, 60), 10, 1e-9);
near(scenarios(st, 1000)[2].pnl, 200, 1e-6);   // +20% on $1000

assert.equal(buildModel({ type: 'Sell / Avoid', trade_legs: [] }, 10).kind, 'avoid');
assert.equal(money(-1234.4), '-$1,234');
assert.equal(money(50, { sign: true }), '+$50');
console.log('payoff tests passed');

// plain English
{
  const { buildModel, summarize, plainEnglish } = await import('./payoff.js');
  const trade = { type: 'Bull Call Spread', vol: 0.3, trade_legs: [
    { instrument: 'option', action: 'Buy', option_type: 'call', strike_price: 230, est_premium: 19.19, expiration: '2027-05-21' },
    { instrument: 'option', action: 'Sell', option_type: 'call', strike_price: 262.5, est_premium: 7.56, expiration: '2027-05-21' },
  ] };
  const m = buildModel(trade, 229.36, new Date('2026-10-27T12:00:00Z'));
  const lines = plainEnglish(m, summarize(m), 1, 'FERG', 1000);
  const txt = lines.map((l) => l.text).join(' | ');
  if (!/\$1,163 today/.test(txt)) throw new Error('cost line: ' + txt);
  if (!/\+\$2,087 if FERG is at or above \$262\.50 on May 21, 2027/.test(txt)) throw new Error('best line: ' + txt);
  if (!/−\$1,163 if it's at or below \$230/.test(txt)) throw new Error('worst line: ' + txt);
  if (!/break even if FERG is at \$241\.6/.test(txt)) throw new Error('breakeven: ' + txt);
  const s = buildModel({ type: 'Buy Stock', trade_legs: [] }, 100);
  const sl = plainEnglish(s, summarize(s), 10, 'XYZ', 1000).map((l) => l.text).join(' | ');
  if (!/10 shares/.test(sl) || !/make about \$100/.test(sl)) throw new Error('stock: ' + sl);
  console.log('plain English ok');
}

// straddle
{
  const { buildModel, summarize, plainEnglish } = await import('./payoff.js');
  const trade = { type: 'Long Straddle', vol: 0.4, trade_legs: [
    { instrument: 'option', action: 'Buy', option_type: 'Call', strike_price: 100, est_premium: 6, expiration: '2027-01-15' },
    { instrument: 'option', action: 'Buy', option_type: 'Put', strike_price: 100, est_premium: 5, expiration: '2027-01-15' },
  ] };
  const m = buildModel(trade, 100, new Date('2026-10-27T12:00:00Z'));
  const s = summarize(m);
  if (s.breakevens.length !== 2 || Math.abs(s.breakevens[0] - 89) > 0.5 || Math.abs(s.breakevens[1] - 111) > 0.5) throw new Error('straddle breakevens ' + s.breakevens);
  if (Math.abs(s.maxLoss + 1100) > 15) throw new Error('straddle max loss ' + s.maxLoss);
  const txt = plainEnglish(m, s, 1, 'XYZ', 1000).map((l) => l.text).join(' | ');
  if (!/up or down/.test(txt) || !/exactly \$100/.test(txt)) throw new Error('straddle text: ' + txt);
  console.log('straddle ok');
}

// shares + options, income strategies
{
  const { buildModel, summarize, plainEnglish, sizePosition } = await import('./payoff.js');
  const exp = '2027-01-15', T = new Date('2026-10-27T12:00:00Z');
  const cc = buildModel({ type: 'Covered Call', vol: 0.3, trade_legs: [
    { instrument: 'stock', action: 'Buy', quantity: 100, ticker: 'X' },
    { instrument: 'option', action: 'Sell', option_type: 'Call', strike_price: 110, est_premium: 3, expiration: exp }] }, 100, T);
  const s1 = summarize(cc);
  if (Math.abs(cc.capitalPerUnit - 9700) > 1) throw new Error('covered call capital ' + cc.capitalPerUnit);
  if (s1.unlimitedUp || Math.abs(s1.maxProfit - 1300) > 5) throw new Error('covered call max profit ' + s1.maxProfit);
  if (Math.abs(s1.breakevens[0] - 97) > 0.5) throw new Error('covered call breakeven ' + s1.breakevens);
  const csp = buildModel({ type: 'Cash-Secured Put', vol: 0.3, trade_legs: [
    { instrument: 'option', action: 'Sell', option_type: 'Put', strike_price: 90, est_premium: 2, expiration: exp }] }, 100, T);
  if (Math.abs(csp.capitalPerUnit - 8800) > 20) throw new Error('csp capital ' + csp.capitalPerUnit);
  if (sizePosition(csp, 1000).note.indexOf('needs about') < 0) throw new Error('csp sizing note');
  const t1 = plainEnglish(csp, summarize(csp), 1, 'X', 1000).map((l) => l.text).join(' | ');
  if (!/set aside/.test(t1) || !/buy the shares at that price/.test(t1)) throw new Error('csp text ' + t1);
  // the set-aside plus the premium is the strike's cash, and the line says so (8,800 alone doesn't buy 100 at $90)
  if (!/collect about \$200 now and set aside \$8,800 of your own cash\. Together that's the \$9,000 to buy 100 shares at \$90/.test(t1)) throw new Error('csp sum ' + t1);
  const pp = buildModel({ type: 'Protective Put', vol: 0.3, trade_legs: [
    { instrument: 'stock', action: 'Buy', quantity: 100, ticker: 'X' },
    { instrument: 'option', action: 'Buy', option_type: 'Put', strike_price: 90, est_premium: 2, expiration: exp }] }, 100, T);
  const s3 = summarize(pp);
  if (!s3.unlimitedUp || Math.abs(s3.maxLoss + 1200) > 5) throw new Error('protective put ' + s3.maxLoss);
  console.log('income + protection ok');
}

// Exact extremes (2026-11-16): a long put's max gain is (strike - premium) x 100, the same number as its breakeven,
// and a butterfly's peak sits exactly on its middle strike. The old grid started at 1% of the price and stepped over
// strikes: CMG $39 put at $2.01 on a $38 stock read $3,661 next to a $36.99 breakeven.
{
  const lp = buildModel({ type: 'Long Put', vol: 0.33, trade_legs: [
    { action: 'Buy', option_type: 'Put', strike_price: 39, est_premium: 2.01, quantity: 1, expiration: '2026-12-18', instrument: 'option' }] }, 38, today);
  const s = summarize(lp);
  near(s.maxProfit, 3699, 0.01); near(s.maxLoss, -201, 0.01); near(s.breakevens[0], 36.99, 0.001);
  near(lp.capitalPerUnit, 201, 0.01);
  const fly = buildModel({ type: 'Long Call Butterfly', vol: 0.3, trade_legs: [
    { action: 'Buy', option_type: 'Call', strike_price: 95, est_premium: 7.3, quantity: 1, expiration: '2027-01-15', instrument: 'option' },
    { action: 'Sell', option_type: 'Call', strike_price: 100.5, est_premium: 4.4, quantity: 2, expiration: '2027-01-15', instrument: 'option' },
    { action: 'Buy', option_type: 'Call', strike_price: 106, est_premium: 2.6, quantity: 1, expiration: '2027-01-15', instrument: 'option' }] }, 100, today);
  const f = summarize(fly);
  near(f.maxProfit, (5.5 - 1.1) * 100, 0.01); near(f.maxLoss, -110, 0.01);
  console.log('exact extremes ok');
}

// share counts match the dollar amount (no '17 shares' beside 'about 17.24 shares')
{
  const { shareCount } = await import('./payoff.js');
  if (shareCount(1000 / 58) !== '17.24' || shareCount(10) !== '10' || shareCount(250.4) !== '250' || shareCount(100000 / 58) !== '1,724') throw new Error('shareCount');
}

// Protective Put / Collar: say what is new money for someone who already owns the shares (the options alone)
{
  const { buildModel, summarize, plainEnglish } = await import('./payoff.js');
  const legs = (extra) => [{ action: 'Buy', instrument: 'stock', quantity: 100, ticker: 'NVDA' },
    { action: 'Buy', option_type: 'Put', strike_price: 177.5, est_premium: 2.1, quantity: 1, expiration: '2026-12-18', instrument: 'option' }, ...extra];
  const pp = buildModel({ type: 'Protective Put', vol: 0.24, trade_legs: legs([]) }, 185, today);
  const t = plainEnglish(pp, summarize(pp), 1, 'NVDA', 5000).map((l) => l.text).join(' | ');
  if (!t.includes('Already own 100 NVDA shares? Then only the put is new money: about $210.')) throw new Error('pp owned: ' + t);
  const co = buildModel({ type: 'Collar', vol: 0.24, trade_legs: legs([{ action: 'Sell', option_type: 'Call', strike_price: 200, est_premium: 1.4, quantity: 1, expiration: '2026-12-18', instrument: 'option' }]) }, 185, today);
  const c = plainEnglish(co, summarize(co), 1, 'NVDA', 5000).map((l) => l.text).join(' | ');
  if (!c.includes('only the options are new money: about $70 (the put, less what the call pays you)')) throw new Error('collar owned: ' + c);
}

// Days to expiry are New York calendar days: a 185-day option reads 185 at 1:40 AM ET and at 5 PM ET, not 186 or 184
{
  const { daysToExpiry } = await import('./payoff.js');
  assert.equal(daysToExpiry('2027-05-21', new Date('2026-11-17T06:40:00Z')), 185);
  assert.equal(daysToExpiry('2027-05-21', new Date('2026-11-17T22:00:00Z')), 185);
  assert.equal(daysToExpiry('2027-05-21', new Date('2026-11-18T03:00:00Z')), 185); // 10 PM ET on Nov 17
  assert.equal(daysToExpiry('2026-11-20', new Date('2026-11-20T18:00:00Z')), 0);
}

// Credit trades describe the payoff at expiration, with the date, like debit trades (2026-11-17): "stays above $56
// until Feb 19" read as if a dip in between lost the credit, and the worst case had no date at all.
{
  const { buildModel, summarize, plainEnglish } = await import('./payoff.js');
  const exp = '2027-02-19', T = new Date('2026-11-17T12:00:00Z');
  const opt = (action, option_type, strike_price, est_premium) => ({ instrument: 'option', action, option_type, strike_price, est_premium, quantity: 1, expiration: exp });
  const bps = buildModel({ type: 'Bull Put Spread', vol: 0.28, trade_legs: [opt('Sell', 'Put', 56, 2.06), opt('Buy', 'Put', 52, 0.84)] }, 58, T);
  const t = plainEnglish(bps, summarize(bps), 3, 'DAL', 1000).map((l) => l.text);
  assert.ok(t.includes('Best case: keep the +$366 if DAL is at or above $56 on Feb 19, 2027.'), t.join(' | '));
  assert.ok(t.includes("Worst case: −$834 if it's at or below $52 on Feb 19, 2027."), t.join(' | '));
  assert.ok(t.includes('You break even if DAL is at $54.78 on Feb 19, 2027.'), t.join(' | '));
  const bcs2 = buildModel({ type: 'Bear Call Spread', vol: 0.28, trade_legs: [opt('Sell', 'Call', 60, 1.5), opt('Buy', 'Call', 64, 0.5)] }, 58, T);
  const b = plainEnglish(bcs2, summarize(bcs2), 1, 'DAL', 1000).map((l) => l.text).join(' | ');
  assert.ok(b.includes('keep the +$100 if DAL is at or below $60 on Feb 19, 2027.') && b.includes("−$300 if it's at or above $64 on Feb 19, 2027."), b);
  assert.ok(!/stays (above|below)|until Feb/.test(t.join(' ') + b));
  console.log('credit spreads at expiration ok');
}

// An American put never reads below what exercising it pays; above that floor it is Black-Scholes, calls unchanged.
assert.ok(bsPrice(60, 100, 1, 0.4, 'put') < 40);
assert.equal(optionValue(60, 100, 1, 0.4, 'put'), 40);
assert.equal(optionValue(95, 100, 0.25, 0.3, 'put'), bsPrice(95, 100, 0.25, 0.3, 'put'));
assert.equal(optionValue(140, 100, 1, 0.4, 'call'), bsPrice(140, 100, 1, 0.4, 'call'));

// $4.15 - $1.65 is $250.00000000000006 a contract in floating point: $1,000 still buys 4, not 3 (2026-12-07).
{
  const leg = (action, k, p) => ({ action, option_type: 'Call', strike_price: k, est_premium: p, quantity: 1, expiration: '2027-03-19', instrument: 'option' });
  const m = buildModel({ type: 'Bull Call Spread', vol: 0.3, trade_legs: [leg('Buy', 58, 4.15), leg('Sell', 65, 1.65)] }, 58, today);
  assert.ok(m.capitalPerUnit > 250, 'float error present, so the test means something');
  assert.equal(sizePosition(m, 1000).units, 4);
  assert.equal(sizePosition(m, 3 * m.capitalPerUnit).units, 3);
  console.log('float-safe contract count ok');
}

// Dividends (2026-12-11): a card priced with its dividends ("divs" on each leg) and each strike's own vol starts the
// "today" curve at zero at the entry price, and parity holds on the stock price less the dividends.
{
  const D = 2 * Math.exp(-0.04 * 30 / 365);
  near(bsPrice(100, 100, 0.5, 0.3, 'call', D) - bsPrice(100, 100, 0.5, 0.3, 'put', D), 100 - D - 100 * Math.exp(-0.02), 1e-3);
  assert.equal(optionValue(150, 80, 0.25, 0.2, 'call', 20), 70); // American call: exercise before a big dividend
  const d0 = new Date('2026-12-04T15:00:00Z');
  const divs = [{ ex_date: '2027-01-03', rate: 2 }];
  const t = 196 / 365; // Dec 4 -> Jun 18
  const pd = (k, vol) => Math.round(bsPrice(100, k, t, vol, 'call', D) * 100) / 100;
  const m = buildModel({ type: 'Bull Call Spread', vol: 0.3, trade_legs: [
    { action: 'Buy', option_type: 'Call', strike_price: 100, est_premium: pd(100, 0.32), vol: 0.32, divs, quantity: 1, expiration: '2027-06-18', instrument: 'option' },
    { action: 'Sell', option_type: 'Call', strike_price: 120, est_premium: pd(120, 0.27), vol: 0.27, divs, quantity: 1, expiration: '2027-06-18', instrument: 'option' },
  ] }, 100, d0);
  near(unitPnl(m, 100, 0), 0, 1); // within cent rounding of the two premiums
  // without the dividends the same premiums would read as an instant gain
  const noDiv = buildModel({ type: 'Bull Call Spread', vol: 0.3, trade_legs: m.legs.map((l) => ({
    action: l.sign > 0 ? 'Buy' : 'Sell', option_type: 'Call', strike_price: l.strike, est_premium: l.premium, vol: l.vol,
    quantity: 1, expiration: '2027-06-18', instrument: 'option' })) }, 100, d0);
  assert.ok(unitPnl(noDiv, 100, 0) > 20);
}
assert.equal(divWords([{ instrument: 'option', divs: [{ ex_date: '2027-02-09', rate: 0.27 }] }, { instrument: 'option', divs: [{ ex_date: '2027-02-09', rate: 0.27 }] }]), 'the $0.27 dividend expected Feb 9');
assert.equal(divWords([{ instrument: 'option', divs: [{ ex_date: '2027-02-09', rate: 0.27 }, { ex_date: '2027-05-10', rate: 0.27 }] }]), 'the 2 dividends expected before expiration ($0.54 a share)');
assert.equal(divWords([{ instrument: 'option' }, { instrument: 'stock', quantity: 100 }]), '');
console.log('payoff dividends ok');
