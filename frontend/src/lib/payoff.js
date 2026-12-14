// frontend/src/lib/payoff.js
// Real profit/loss math for a v4 trade (stock, single options, spreads, iron condor).
// Option values before expiration use Black-Scholes with the trade's volatility (a put never below its exercise value)
// estimate, matching how the backend grades strategies. Results are estimates.

const RISK_FREE = 0.04;
const CONTRACT = 100;

function ncdf(x) {
  // Abramowitz & Stegun 7.1.26
  const t = 1 / (1 + 0.3275911 * Math.abs(x) / Math.SQRT2);
  const y = 1 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * Math.exp(-(x * x) / 2);
  return x >= 0 ? 0.5 * (1 + y) : 0.5 * (1 - y);
}

// div: present value of the cash dividends due before expiry (escrowed-dividend model, backend strategy.bs_price):
// priced on the stock price less them. 0 = no dividends.
export function bsPrice(spot, strike, years, vol, kind, div = 0) {
  if (years <= 0 || vol <= 0 || spot <= 0) {
    return kind === 'call' ? Math.max(0, spot - strike) : Math.max(0, strike - spot);
  }
  const s = div > 0 && div < spot ? spot - div : spot;
  const sq = vol * Math.sqrt(years);
  const d1 = (Math.log(s / strike) + (RISK_FREE + 0.5 * vol * vol) * years) / sq;
  const d2 = d1 - sq;
  const disc = Math.exp(-RISK_FREE * years);
  return kind === 'call'
    ? s * ncdf(d1) - strike * disc * ncdf(d2)
    : strike * disc * ncdf(-d2) - s * ncdf(-d1);
}

// What a listed (American) option is worth by the app's estimate, the backend's strategy.option_value: Black-Scholes,
// but never below what exercising it today pays (a put: strike - stock price; a call before a dividend: the reverse).
export function optionValue(spot, strike, years, vol, kind, div = 0) {
  const p = bsPrice(spot, strike, years, vol, kind, div);
  return kind === 'put' ? Math.max(p, strike - spot) : Math.max(p, spot - strike);
}

const DAY_MS = 86400000;

// Plain words for the dividends an option trade's prices allow for (each leg's "divs", backend
// strategy.price_with_dividends / practice_options.with_divs): "the $0.27 dividend expected Feb 9" or "the 2 dividends
// expected before expiration ($0.54 a share)". '' when none (the price then has no dividends in it). "expected", not
// "due": the legs don't say which ex-dates are declared and which projected (the card's note says "about Feb 9").
export function divWords(legs) {
  const seen = new Map();
  for (const l of legs || []) {
    if (l?.instrument !== 'option' && l?.instrument != null) continue;
    for (const d of l?.divs || []) if (d?.ex_date && Number(d.rate) > 0) seen.set(d.ex_date, Number(d.rate));
  }
  if (!seen.size) return '';
  const total = [...seen.values()].reduce((a, b) => a + b, 0);
  const cents = (x) => `$${x.toFixed(2)}`;
  if (seen.size === 1) {
    const [day] = seen.keys();
    return `the ${cents(total)} dividend expected ${new Date(`${day}T12:00:00Z`).toLocaleDateString('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' })}`;
  }
  return `the ${seen.size} dividends expected before expiration (${cents(total)} a share)`;
}

// Share counts: two decimals under 100 shares (17.24, not 17, so it matches the dollar amount), no trailing zeros.
export function shareCount(n) {
  // Thousands get a comma ("1,724"), like the "buys 1,724.1379 shares" line beside it.
  return n < 100 ? String(Number(n.toFixed(2))) : Math.round(n).toLocaleString('en-US');
}

// Calendar days from today (New York date) to the expiration date, the way a trader counts them and the server prices
// them. Rounding the raw hours to 4pm on expiry put "186 days" on a 185-day option before noon.
function nyDay(d) {
  try { return d.toLocaleDateString('en-CA', { timeZone: 'America/New_York' }); } catch { return d.toISOString().slice(0, 10); }
}

export function daysToExpiry(expiration, today = new Date()) {
  const a = Date.parse(`${nyDay(today)}T00:00:00Z`), b = Date.parse(`${String(expiration).slice(0, 10)}T00:00:00Z`);
  return Number.isNaN(a) || Number.isNaN(b) ? 90 : Math.max(0, Math.round((b - a) / DAY_MS));
}

/**
 * Turn a trade (as returned by the v4 engine) into a model we can price.
 * trade: { type, trade_legs, expiration, net_cost, vol? }
 */
export function buildModel(trade, entryPrice, today = new Date()) {
  const type = trade?.type || '';
  const legs = (trade?.trade_legs || []).filter((l) => l && l.instrument === 'option' && l.strike_price);
  // shares held inside an options strategy (covered call, protective put, collar)
  const stockShares = (trade?.trade_legs || []).filter((l) => l && l.instrument === 'stock' && l.action === 'Buy' && Number(l.quantity) > 1)
    .reduce((s, l) => s + Number(l.quantity), 0);
  const vol = Number(trade?.vol) > 0 ? Number(trade.vol) : 0.35;
  if (type === 'Sell / Avoid') return { kind: 'avoid', type };
  if (!legs.length) {
    return { kind: 'stock', type, entry: Number(entryPrice), direction: type === 'Buy Stock' ? 1 : -1 };
  }
  const daysToExp = legs[0].expiration ? daysToExpiry(legs[0].expiration, today) : 90;
  const parsed = legs.map((l) => ({
    sign: l.action === 'Sell' ? -1 : 1,
    kind: String(l.option_type || '').toLowerCase() === 'put' ? 'put' : 'call',
    strike: Number(l.strike_price),
    premium: Number(l.est_premium) || 0,
    qty: Number(l.quantity) || 1,
    // the leg's own vol when the card priced each strike at its own implied vol, and the dividends it allowed for
    vol: Number(l.vol) > 0 ? Number(l.vol) : vol,
    divs: Array.isArray(l.divs) ? l.divs : [],
    divDays: [],
  }));
  for (const l of parsed) l.divDays = l.divs.map((d) => ({ day: daysToExpiry(d.ex_date, today), rate: Number(d.rate) || 0 }));
  const netPremium = parsed.reduce((s, l) => s + l.sign * l.premium * l.qty, 0); // >0 debit, <0 credit
  const model = {
    kind: 'options', type, legs: parsed, vol, entry: Number(entryPrice), stockShares,
    expiration: legs[0].expiration, daysToExp, netPremium, capitalPerUnit: 0,
  };
  // Money needed for one unit: the shares plus the net premium when shares are involved;
  // otherwise the most it can lose (debit for long options, width minus credit for credit
  // spreads, strike minus credit for a cash-secured put).
  if (stockShares) {
    model.capitalPerUnit = Math.max(1, stockShares * model.entry + netPremium * CONTRACT);
  } else {
    let worst = 0;
    for (const S of kinks(model).xs) worst = Math.min(worst, unitPnl(model, S));
    model.capitalPerUnit = Math.max(1, -worst);
  }
  return model;
}

/** P&L of one unit (1 contract set, or 1 share) at underlying price S with `daysFromNow` elapsed. */
export function unitPnl(model, S, daysFromNow = null) {
  if (!model || model.kind === 'avoid') return 0;
  if (model.kind === 'stock') return model.direction * (S - model.entry);
  const left = daysFromNow == null ? 0 : Math.max(0, model.daysToExp - daysFromNow);
  const years = left / 365;
  let value = 0;
  const at = model.daysToExp - left; // days from today
  for (const l of model.legs) {
    let div = 0; // the dividends still to come at that day, valued then
    for (const d of l.divDays || []) {
      if (d.day > at && d.day <= model.daysToExp) div += d.rate * Math.exp(-RISK_FREE * (d.day - at) / 365);
    }
    value += l.sign * l.qty * optionValue(S, l.strike, years, l.vol || model.vol, l.kind, years > 0 ? div : 0);
  }
  return (value - model.netPremium) * CONTRACT + (model.stockShares || 0) * (S - model.entry);
}

/** How many units an investment buys, and what it actually costs. */
export function sizePosition(model, amount) {
  amount = Number(amount) || 0;
  if (!model || model.kind === 'avoid' || amount <= 0) return { units: 0, cost: 0, note: null };
  if (model.kind === 'stock') {
    const units = amount / model.entry;
    return { units, cost: amount, note: `${shareCount(units)} shares` };
  }
  const per = model.capitalPerUnit;
  const units = Math.max(1, Math.floor(amount / per + 1e-9)); // + 1e-9: $250.00000000000006 a contract still fits 4 in $1,000
  const note = amount < per
    ? `One contract needs about $${Math.round(per).toLocaleString()}, so this shows 1 contract`
    : `${units} contract${units > 1 ? 's' : ''} at about $${Math.round(per).toLocaleString()} each`;
  return { units, cost: units * per, note, over: amount < per, per };
}

/**
 * The prices where the expiry payoff can turn: $0, every strike and a far point. At expiration the P&L is a straight
 * line between strikes, so its max, min and breakevens are exact when read at these points (same method as backend
 * library.economics). 2026-11-16: replaced a 1,200-point grid that started at 1% of the price and stepped over
 * strikes, so a long put's max gain read (strike - premium - 1% of price) and disagreed with the breakeven beside it.
 */
function kinks(model) {
  const ks = model.kind === 'options' ? model.legs.map((l) => l.strike).filter((k) => k > 0) : [];
  const hi = Math.max(model.entry * 3, ...ks.map((k) => k * 1.5));
  return { xs: [...new Set([0, ...ks, hi])].sort((a, b) => a - b), hi };
}

/** Summary at expiration over a wide price range: breakevens, max profit, max loss (per unit). */
export function summarize(model) {
  if (!model || model.kind === 'avoid') return null;
  const lo = model.entry * 0.01;
  const { xs, hi } = kinks(model);
  let maxP = -Infinity, maxL = Infinity, prev = null;
  const breakevens = [];
  for (const S of xs) {
    const v = unitPnl(model, S);
    maxP = Math.max(maxP, v);
    maxL = Math.min(maxL, v);
    if (prev && Math.sign(prev.v) !== Math.sign(v) && v !== 0) {
      const t = prev.v / (prev.v - v);
      breakevens.push(prev.S + t * (S - prev.S));
    }
    prev = { S, v };
  }
  const rising = unitPnl(model, hi) > unitPnl(model, hi * 0.95) + 1e-6;
  const falling = unitPnl(model, lo) > unitPnl(model, lo * 1.05) + 1e-6;
  const unlimitedUp = model.kind === 'stock' ? model.direction > 0 : rising;
  return {
    breakevens,
    maxProfit: unlimitedUp ? Infinity : maxP,
    maxLoss: model.kind === 'stock' && model.direction < 0 ? -Infinity : maxL,
    unlimitedUp,
    falling,
  };
}

/** Bear / flat / bull outcomes for an investment, at expiration (options) or after the horizon (stock). */
export function scenarios(model, amount, movePct = 0.2) {
  if (!model || model.kind === 'avoid') return [];
  const { units, cost } = sizePosition(model, amount);
  const at = (mult) => unitPnl(model, model.entry * mult) * units;
  return [
    { label: `Falls ${Math.round(movePct * 100)}%`, pnl: at(1 - movePct), cost },
    { label: 'Stays flat', pnl: at(1), cost },
    { label: `Rises ${Math.round(movePct * 100)}%`, pnl: at(1 + movePct), cost },
  ];
}

export function money(v, { sign = false } = {}) {
  if (v === Infinity) return 'Unlimited';
  if (v === -Infinity) return 'Unlimited';
  if (v == null || Number.isNaN(v)) return '—';
  const r = Math.round(v);
  const s = `$${Math.abs(r).toLocaleString()}`;
  if (r < 0) return `-${s}`;
  return sign && r > 0 ? `+${s}` : s;
}

// ---------------- plain English ----------------

export function niceDate(iso) {
  if (!iso) return '';
  const d = new Date(iso + 'T12:00:00Z');
  return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC' });
}

const $ = (v) => {
  const n = Number(v);
  const whole = Math.abs(n - Math.round(n)) < 0.005;
  return `$${n.toLocaleString('en-US', { minimumFractionDigits: whole ? 0 : 2, maximumFractionDigits: whole ? 0 : 2 })}`;
};

/**
 * Protective Put / Collar are "insurance for shares I have": the card prices them with the 100 shares included, so
 * say what is new money for someone who already owns them (the options alone; a collar's call can pay for the put).
 */
function ownedNote(model, n, ticker) {
  const opt = Math.round(model.netPremium * CONTRACT * n);
  const sh = `${(model.stockShares || 100) * n} ${ticker} shares`;
  if (model.type === 'Protective Put') return `Already own ${sh}? Then only the put is new money: about ${$(opt)}.`;
  if (Math.abs(opt) < 5) return `Already own ${sh}? Then the call you sell roughly pays for the put: close to $0 of new money.`;
  return opt > 0
    ? `Already own ${sh}? Then only the options are new money: about ${$(opt)} (the put, less what the call pays you).`
    : `Already own ${sh}? Then the options pay you about ${$(-opt)} up front (the call pays more than the put costs).`;
}

/**
 * The trade in three or four plain sentences: what you pay, best case, worst case, breakeven.
 * Returns [{ tone: 'neutral'|'good'|'bad'|'warn', text }].
 */
export function plainEnglish(model, sum, units, ticker, amount) {
  if (!model || model.kind === 'avoid' || !sum) return [];
  if (model.kind === 'stock') {
    const ten = Math.round(amount * 0.1);
    const up = model.direction > 0;
    return [
      { tone: 'neutral', text: `You ${up ? 'buy' : 'short'} about ${$(amount)} of ${ticker} (${shareCount(amount / model.entry)} shares).` },
      { tone: 'good', text: `Every 10% ${ticker} ${up ? 'rises' : 'falls'}, you make about ${$(ten)}.` },
      { tone: 'bad', text: `Every 10% it ${up ? 'falls' : 'rises'}, you lose about ${$(ten)}. You can sell any time.` },
    ];
  }
  const n = Math.max(1, units || 1);
  const strikes = model.legs.map((l) => l.strike).sort((a, b) => a - b);
  const date = niceDate(model.expiration);
  const lo = strikes[0], hi = strikes[strikes.length - 1];
  const cost = model.capitalPerUnit * n;
  const best = Number.isFinite(sum.maxProfit) ? sum.maxProfit * n : null;
  const worst = Math.abs(sum.maxLoss) * n;
  const be = sum.breakevens.map((b) => $(b.toFixed(2))).join(' or ');
  const credit = model.netPremium < 0;
  const lines = [];
  lines.push(credit
    ? { tone: 'neutral', text: `You collect about ${$(Math.round(-model.netPremium * 100 * n))} today and set aside ${$(Math.round(cost))} as the most you could lose.` }
    : { tone: 'neutral', text: `You pay about ${$(Math.round(cost))} today${n > 1 ? ` for ${n} contracts` : ''}. That's the most you can lose.` });
  switch (model.type) {
    case 'Bull Call Spread':
      lines.push({ tone: 'good', text: `Best case: +${$(Math.round(best))} if ${ticker} is at or above ${$(hi)} on ${date}.` });
      lines.push({ tone: 'bad', text: `Worst case: −${$(Math.round(worst))} if it's at or below ${$(lo)} on ${date}.` });
      break;
    case 'Bear Put Spread':
      lines.push({ tone: 'good', text: `Best case: +${$(Math.round(best))} if ${ticker} is at or below ${$(lo)} on ${date}.` });
      lines.push({ tone: 'bad', text: `Worst case: −${$(Math.round(worst))} if it's at or above ${$(hi)} on ${date}.` });
      break;
    case 'Long Call':
      lines.push({ tone: 'good', text: `Best case: no cap. The higher ${ticker} goes above ${be} by ${date}, the more you make.` });
      lines.push({ tone: 'bad', text: `Worst case: −${$(Math.round(worst))} if it's at or below ${$(lo)} on ${date}.` });
      break;
    case 'Long Put':
      lines.push({ tone: 'good', text: `Best case: +${$(Math.round(best))} if ${ticker} drops toward zero; you profit below ${be} by ${date}.` });
      lines.push({ tone: 'bad', text: `Worst case: −${$(Math.round(worst))} if it's at or above ${$(hi)} on ${date}.` });
      break;
    case 'Long Straddle':
    case 'Long Strangle': {
      const mid = model.type === 'Long Straddle' ? `exactly ${$(lo)}` : `between ${$(lo)} and ${$(hi)}`;
      lines.push({ tone: 'good', text: `Best case: no cap. The further ${ticker} moves past ${be} by ${date}, up or down, the more you make.` });
      lines.push({ tone: 'bad', text: `Worst case: −${$(Math.round(worst))} if it ends ${mid} on ${date}. You need a big move.` });
      return lines;  // breakevens already named in the best case
    }
    case 'Bull Put Spread':
      lines[0] = { tone: 'neutral', text: `You collect about ${$(Math.round(-model.netPremium * 100 * n))} today. The most you can lose is ${$(Math.round(worst))}.` };
      lines.push({ tone: 'good', text: `Best case: keep the +${$(Math.round(best))} if ${ticker} is at or above ${$(hi)} on ${date}.` });
      lines.push({ tone: 'bad', text: `Worst case: −${$(Math.round(worst))} if it's at or below ${$(lo)} on ${date}.` });
      break;
    case 'Bear Call Spread':
      lines[0] = { tone: 'neutral', text: `You collect about ${$(Math.round(-model.netPremium * 100 * n))} today. The most you can lose is ${$(Math.round(worst))}.` };
      lines.push({ tone: 'good', text: `Best case: keep the +${$(Math.round(best))} if ${ticker} is at or below ${$(lo)} on ${date}.` });
      lines.push({ tone: 'bad', text: `Worst case: −${$(Math.round(worst))} if it's at or above ${$(hi)} on ${date}.` });
      break;
    case 'Cash-Secured Put':
      // The set-aside is the strike's cash minus the premium collected, so name both or the sum looks wrong
      // ($13,784 doesn't buy 100 shares at $147.50; $13,784 + the $966 collected does).
      lines[0] = { tone: 'neutral', text: `You collect about ${$(Math.round(-model.netPremium * 100 * n))} now and set aside ${$(Math.round(cost))} of your own cash. Together that's the ${$(Math.round(lo * 100 * n))} to buy ${(100 * n).toLocaleString('en-US')} shares at ${$(lo)} if you have to.` };
      lines.push({ tone: 'good', text: `Best case: keep the +${$(Math.round(best))} if ${ticker} is at or above ${$(lo)} on ${date}.` });
      lines.push({ tone: 'bad', text: `If it's below ${$(lo)} on ${date}, you buy the shares at that price (cheaper than today). You lose money only if it keeps falling past ${be}.` });
      return lines;
    case 'Covered Call':
      lines[0] = { tone: 'neutral', text: `You buy ${100 * n} shares (about ${$(Math.round(cost))} after the call income) and sell a call that pays you about ${$(Math.round(-model.netPremium * 100 * n))} now.` };
      lines.push({ tone: 'good', text: `Best case: +${$(Math.round(best))} if ${ticker} is at or above ${$(hi)} on ${date}; above that, your shares get sold at ${$(hi)}.` });
      lines.push({ tone: 'bad', text: `Below ${be}, you lose like owning the shares, cushioned by the income.` });
      return lines;
    case 'Protective Put':
      lines[0] = { tone: 'neutral', text: `You buy ${100 * n} shares plus a put for insurance: about ${$(Math.round(cost))} in total.` };
      lines.push({ tone: 'good', text: `Best case: no cap. You make what the shares make above ${be}.` });
      lines.push({ tone: 'bad', text: `Worst case: −${$(Math.round(worst))}, no matter how far it falls, until ${date}.` });
      lines.push({ tone: 'neutral', text: ownedNote(model, n, ticker) });
      return lines;
    case 'Collar':
      lines[0] = { tone: 'neutral', text: `You buy ${100 * n} shares, buy a put at ${$(lo)} and sell a call at ${$(hi)}: about ${$(Math.round(cost))} in total.` };
      lines.push({ tone: 'good', text: `Best case: +${$(Math.round(best))} if ${ticker} is at or above ${$(hi)} on ${date}.` });
      lines.push({ tone: 'bad', text: `Worst case: −${$(Math.round(worst))} if it's at or below ${$(lo)} on ${date}. That's your floor.` });
      lines.push({ tone: 'neutral', text: ownedNote(model, n, ticker) });
      break;
    case 'Long Call Butterfly': {
      const mid = model.legs.find((l) => l.qty === 2)?.strike ?? (lo + hi) / 2;
      lines.push({ tone: 'good', text: `Best case: +${$(Math.round(best))} if ${ticker} ends right at ${$(mid)} on ${date}.` });
      lines.push({ tone: 'bad', text: `Worst case: −${$(Math.round(worst))} if it ends at or below ${$(lo)} or at or above ${$(hi)} on ${date}.` });
      break;
    }
    case 'Iron Butterfly': {
      const mid = model.legs.find((l) => l.sign < 0)?.strike ?? model.entry;
      lines.push({ tone: 'good', text: `Best case: keep +${$(Math.round(best))} if ${ticker} ends right at ${$(mid)} on ${date}.` });
      lines.push({ tone: 'bad', text: `Worst case: −${$(Math.round(worst))} if it ends at or below ${$(lo)} or at or above ${$(hi)} on ${date}.` });
      break;
    }
    case 'Iron Condor': {
      const inner = strikes.length >= 4 ? [strikes[1], strikes[2]] : [lo, hi];
      lines.push({ tone: 'good', text: `Best case: keep +${$(Math.round(best))} if ${ticker} ends between ${$(inner[0])} and ${$(inner[1])} on ${date}.` });
      lines.push({ tone: 'bad', text: `Worst case: −${$(Math.round(worst))} if it ends at or below ${$(lo)} or at or above ${$(hi)} on ${date}.` });
      break;
    }
    default:
      if (best != null) lines.push({ tone: 'good', text: `Best case: +${$(Math.round(best))} by ${date}.` });
      lines.push({ tone: 'bad', text: `Worst case: −${$(Math.round(worst))}.` });
  }
  if (be) lines.push({ tone: 'warn', text: `You break even if ${ticker} is at ${be} on ${date}.` });
  return lines;
}
