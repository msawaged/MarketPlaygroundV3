// Practice portfolio: pretend money, real prices.
import React, { Fragment, useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import { RefreshCw, LineChart } from 'lucide-react';
import Page, { Card } from './ui/Page';
import Term from './ui/Term';
import { getPortfolio, closePosition, cancelQueued, closeOption, paperTrade, optionExitQuote } from '../lib/api';
import { exitQuoteLines } from '../lib/exitQuote';
import SizeInput from './ui/SizeInput';
import { sellPlan, buyPlan, toDollars, parseAmount, weightTxt, heldForOrders } from '../lib/sizing';
import { settleNote } from '../lib/settle';
import { divWords } from '../lib/payoff';
import { marksText } from '../lib/marks';
import { positionEarlyRead } from '../lib/earlyRead';
import { useEarlyRead } from './chat/HowSure';
import { regularHours } from '../lib/marketHours.js';
import { greeksRows, bookGreeks, bookGreeksText } from '../lib/greeks';
import { explainRows, explainSummary, explainNote, explainMoney, explainTitle } from '../lib/pnlExplain';
import { scenarioRows, scenarioSummary, scenarioHeads, scenarioVolLine, scenarioNote } from '../lib/scenarios';
import { badDaysLine, badDaysNote } from '../lib/badDays';
import { stressRows, stressNote } from '../lib/stress';

const shares = (q) => { const n = Number(q || 0); return `${n.toLocaleString('en-US', { maximumFractionDigits: 4 })} share${n === 1 ? '' : 's'}`; };
const usd = (v, d = 0) => `${v < 0 ? '−' : ''}$${Math.abs(Number(v || 0)).toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d })}`;
// A value that rounds to zero at the shown precision reads "+$0.00", never "−$0.00".
const signed = (v, d = 2) => { const r = Number((Number(v) || 0).toFixed(d)); return `${r >= 0 ? '+' : '−'}$${Math.abs(r).toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d })}`; };

// Gain green, loss red, and a gain that rounds to zero neutral (a green "+$0.00" reads as a win).
const tone = (v, g, r, z) => (Math.abs(Number(v) || 0) < 0.005 ? z : Number(v) > 0 ? g : r);

// "+1.23%"; tiny moves read "<0.01%" instead of a misleading "-0.00%".
function fmtPct(v) {
  // Float dust (a sale at the buy price leaves ~1e-14) is zero, not "+<0.01%".
  const x = Math.abs(Number(v) || 0) < 1e-6 ? 0 : Number(v);
  if (x !== 0 && Math.abs(x) < 0.005) return `${x > 0 ? '+' : '−'}<0.01%`;
  return `${x >= 0 ? '+' : '−'}${Math.abs(x).toFixed(2)}%`;
}

// "Buy $180 call · Sell $210 call": an options row is unreadable without its strikes.
function strikeText(k) { const n = Number(k); return Number.isInteger(n) ? `$${n}` : `$${n.toFixed(2)}`; }
function legsText(legs) {
  if (!Array.isArray(legs) || !legs.length) return '';
  return legs.map((l) => {
    if (l.instrument === 'stock') return `${l.action === 'Sell' ? 'Short' : 'Own'} ${l.quantity || 100} shares`;
    if (l.strike_price == null) return '';
    // After an uneven split (3-for-2, or a reverse 1-for-10) a contract delivers other than 100 shares
    const q = Number(l.quantity ?? 1), each = q !== 1 && q > 0 ? ` (${(100 * q).toLocaleString('en-US', { maximumFractionDigits: 2 })} shares each)` : '';
    return `${l.action} ${strikeText(l.strike_price)} ${String(l.option_type || '').toLowerCase()}${each}`.trim();
  }).filter(Boolean).join(' · ');
}

const shortDate = (iso) => {
  if (!iso) return '';
  const d = new Date(String(iso).length === 10 ? `${iso}T12:00:00` : iso);
  return Number.isNaN(d.getTime()) ? '' : d.toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: d.getFullYear() === new Date().getFullYear() ? undefined : 'numeric' });
};

// Under 50 cents apart rounds to "$0": say "even" rather than a red "Behind by $0".
const isEven = (ahead) => Math.abs(Number(ahead) || 0) < 0.5;

// "S&P 500 same days: +$30 (+3.0%)": what the same money would have done in the index over the same days.
// An options trade is compared with the S&P amount that moved like it when it opened (`matched`), not its cash.
// Dividends on a share position (backend paper_trading._credit_dividends): paid into cash on the pay date for shares
// held into the ex-date, charged on a short; kept out of the position's gain, which is price only.
function DividendLine({ p }) {
  const paid = Number(p.dividends) || 0;
  const up = p.dividends_upcoming || [];
  const short = p.position_type === 'short';
  if (Math.abs(paid) < 0.005 && !up.length) return null;
  return (
    <div className="mt-1 text-xs text-slate-400">
      {Math.abs(paid) >= 0.005 && (
        <div>
          {short ? 'Dividends charged while short' : 'Dividends paid'}: <span className={short ? 'text-red-300' : 'text-green-300'}>{signed(paid)}</span>
          {short ? ', taken from your cash' : ', in your cash'} (not in the {short ? 'result' : 'gain'} above).
        </div>
      )}
      {up.map((u) => (
        <div key={`${u.ex_date}-${u.side}`}>
          {short
            ? <>{signed(u.amount)} dividend due {shortDate(u.pay_date)}: you were short {shares(u.quantity)} on its {shortDate(u.ex_date)} ex-date.</>
            : <>{signed(u.amount)} dividend coming {shortDate(u.pay_date)} for the {shares(u.quantity)} you held into {shortDate(u.ex_date)}.</>}
        </div>
      ))}
    </div>
  );
}

// Stock splits on a share position (backend paper_trading._apply_splits): shares held into the ex-date x the ratio,
// same total cost, so the cost per share above is already on the new scale. Without this a 2-for-1 read as -50%.
const ratioNum = (x) => Number(x.toFixed(2)).toLocaleString('en-US', { maximumFractionDigits: 2 });
function splitName(r) {
  // the way splits are named: 3-for-2 (not 1.5-for-1), 1-for-10
  for (let d = 1; d <= 10; d += 1) {
    const n = r * d;
    if (Math.abs(n - Math.round(n)) < 1e-6 && Math.round(n) >= 1) return `${Math.round(n)}-for-${d}${r < 1 ? ' reverse' : ''} split`;
  }
  return r >= 1 ? `${ratioNum(r)}-for-1 split` : `1-for-${ratioNum(1 / r)} reverse split`;
}
function SplitLine({ p }) {
  const list = (p.splits || []).filter((x) => Number(x.ratio) > 0 && Number(x.ratio) !== 1);
  if (!list.length) return null;
  return (
    <div className="mt-1 text-xs text-slate-400">
      {list.map((x) => {
        const r = Number(x.ratio);
        const before = x.before != null ? Number(x.before) : Math.abs(Number(x.added) / (r - 1));
        const after = x.after != null ? Number(x.after) : before * r;
        return (
          <div key={`${x.ex_date}-${r}`}>
            {p.ticker} {splitName(r)} on {shortDate(x.ex_date)}: your {shares(before)} became {shares(after)}.
            Same total cost, so no gain or loss from it.
          </div>
        );
      })}
    </div>
  );
}

// Stock splits on a practice options trade (backend practice_options.apply_split), the way the options exchange adjusts
// listed contracts: a whole-number split gives `ratio` contracts per contract at strike / ratio; any other split keeps
// the contracts and changes the shares each one delivers. Same value at the new price, so no gain or loss.
function OptionSplitLine({ o }) {
  const list = (o.splits || []).filter((x) => Number(x.ratio) > 0 && Number(x.ratio) !== 1);
  if (!list.length) return null;
  const ks = (a) => (a || []).map(strikeText).join(' / ');
  return (
    <div className="mt-1 text-xs text-slate-400">
      {list.map((x) => {
        const r = Number(x.ratio), n0 = Number(x.contracts_before), n1 = Number(x.contracts_after);
        const what = n1 !== n0
          ? <>your {n0} contract{n0 === 1 ? '' : 's'} became {n1} at {ks(x.strikes_after)} (was {ks(x.strikes_before)})</>
          : <>each contract now covers {Number(x.shares_each).toLocaleString('en-US', { maximumFractionDigits: 2 })} shares at {ks(x.strikes_after)} a share (was 100 at {ks(x.strikes_before)})</>;
        return (
          <div key={`${x.ex_date}-${r}`}>
            {o.ticker} {splitName(r)} on {shortDate(x.ex_date)}: {what}, the way the options exchange adjusts contracts.
            Same value, so no gain or loss from it.
          </div>
        );
      })}
    </div>
  );
}

// A split between placing an order and the open it fills at (backend paper_trading._order_splits): the order is
// adjusted the way a broker adjusts open orders, so it keeps its meaning. A sale sells the shares yours became; a buy
// keeps its dollar amount, so it gets more shares at the new, lower price (fewer after a reverse split).
function QueuedSplitLine({ o }) {
  const list = (o.splits || []).filter((x) => Number(x.ratio) > 0 && Number(x.ratio) !== 1);
  if (!list.length || o.fill_quantity == null) return null;
  const names = list.map((x) => `${splitName(Number(x.ratio))} on ${shortDate(x.ex_date)}`).join(', then ');
  return (
    <div className="mt-1 text-xs text-amber-200/90">
      {o.ticker} {names}: {o.side === 'sell'
        ? <>this sells the {shares(o.fill_quantity)} your {shares(o.quantity)} became.</>
        : <>this fills as about {shares(o.fill_quantity)} at about {usd(o.fill_est_price, 2)} (was {shares(o.quantity)} at {usd(o.est_price, 2)}), the same money.</>}
      {' '}Brokers adjust open orders the same way.
    </div>
  );
}

// Under a share position held under 90 days: how often calls the same way that were going the wrong (or right) way
// after a week or a month ended the other way at the 90-day check (baserate flips). Both directions, no advice.
function PositionEarlyRead({ p }) {
  const r = positionEarlyRead(p);
  const line = useEarlyRead(r?.direction, r?.early, r?.own, r?.rightNow ?? null);
  if (!r || !line) return null;
  return (
    <div className="mt-1 text-[11px] leading-snug text-slate-500">
      {line} Mostly the app's practice calls; a {p.position_type === 'short' ? 'short counts as a bearish' : 'long counts as a bullish'} call, read at the usual 90-day check.
    </div>
  );
}

function SpyLine({ v, ticker }) {
  if (!v) return null;
  const m = v.matched;
  const ahead = isEven(v.ahead)
    ? <span className="whitespace-nowrap text-slate-400">even with it</span>
    : <span className={`whitespace-nowrap ${v.ahead >= 0 ? 'text-green-400/80' : 'text-red-400/80'}`}>{v.ahead >= 0 ? 'ahead' : 'behind'} by {usd(Math.abs(v.ahead))}</span>;
  if (m) {
    const amt = Number(m.amount) || 0;
    return (
      <div className="text-[11px] text-slate-500">
        <div>
          Moved like {amt < 0 ? <>a {usd(Math.abs(amt))} short in</> : <>{usd(amt)} of</>} the S&amp;P 500 when it opened.
          That much S&amp;P since: {signed(v.spy_gain)} ({amt < 0 ? 'S&P ' : ''}{fmtPct(v.spy_ret)}) · {ahead}
        </div>
        <div className="text-slate-600">{Math.abs(m.delta) < 0.05 ? 'About 0' : `${m.delta < 0 ? '−' : ''}${Math.abs(m.delta).toFixed(1)}`} shares of {ticker || 'the stock'} at {usd(m.spot, 2)} (its <Term k="delta">delta</Term> then) × <Term k="beta">beta</Term> {Number(m.beta).toFixed(2)}</div>
      </div>
    );
  }
  const hasBeta = v.ahead_beta != null && v.beta != null && Math.abs(Number(v.beta) - 1) >= 0.005;  // SPY itself: same line
  return (
    <div className="text-[11px] text-slate-500">
      <div>Same money in the S&amp;P 500: {signed(v.spy_gain)} ({fmtPct(v.spy_ret)}) · {ahead}</div>
      {hasBeta && (
        <div className="text-slate-600">
          Allowing for its <Term k="beta">beta</Term> {betaText(v.beta)}: {Number(v.beta_amount) < 0 ? <>a {usd(Math.abs(Number(v.beta_amount)))} short in</> : <>{usd(v.beta_amount)} of</>} the S&amp;P: {signed(v.spy_gain_beta)} · <AheadText ahead={v.ahead_beta} />
        </div>
      )}
    </div>
  );
}

// "1.25", or "−0.97" with a real minus sign (a stock that has tended to move against the S&P).
const betaText = (b) => `${Number(b) < 0 ? '−' : ''}${Math.abs(Number(b)).toFixed(2)}`;

// "0 of 1 beat the index" on a trade opened a minute ago reads like a loss: name the ones still level with it.
const evenTail = (x) => (!x.even ? '' : ` (${x.even === x.trades ? (x.trades === 1 ? "it's" : `all ${x.trades}`) : x.even} level so far)`);
// A total that rounds to $0 is neither a gain nor a loss: grey, not green.
const zeroTone = (v) => (Math.abs(Number(v) || 0) < 0.5 ? 'text-slate-200' : Number(v) > 0 ? 'text-green-300' : 'text-red-300');

function AheadText({ ahead }) {
  if (isEven(ahead)) return <span className="whitespace-nowrap text-slate-400">even with it</span>;
  return <span className={`whitespace-nowrap ${ahead >= 0 ? 'text-green-400/70' : 'text-red-400/70'}`}>{ahead >= 0 ? 'ahead' : 'behind'} by {usd(Math.abs(ahead))}</span>;
}

// The whole practice record next to the S&P 500. Shares: dollar for dollar. Options: the S&P amount that moved like
// them when they opened. Cash left uninvested isn't counted.
function BenchmarkCard({ b }) {
  if (!b) return null;
  const ahead = b.ahead >= 0;
  const opts = b.options_matched || 0;
  const unmatched = b.options_unmatched || 0;
  // Where the other trades' S&P leg starts: shares, and options trades opened before Dec 14 2026 (no live SPY price
  // was recorded then), use SPY rebuilt at that moment. Only say so when there are such trades.
  const shares = Math.max(0, (b.trades || 0) - opts), rebuilt = b.options_rebuilt || 0;
  const older = `options trade${rebuilt === 1 ? '' : 's'} opened before Dec 14, 2026`;
  const rebuiltFor = !opts ? '' : shares && rebuilt ? `For shares, and ${older}` : shares ? 'For shares' : rebuilt ? `For ${older}` : '';
  return (
    <Card className="mt-4">
      <div className="text-xs text-slate-400 font-semibold">You vs the S&amp;P 500</div>
      <div className="mt-2 grid grid-cols-2 gap-3">
        <div>
          <div className="text-[11px] text-slate-400">Your trades</div>
          <div className={`text-xl font-extrabold tabular-nums ${zeroTone(b.gain)}`}>{signed(b.gain, 0)}</div>
        </div>
        <div>
          <div className="text-[11px] text-slate-400">{opts ? 'The S&P 500 instead' : 'Same money in the S&P 500'}</div>
          <div className={`text-xl font-extrabold tabular-nums ${zeroTone(b.spy_gain)}`}>{signed(b.spy_gain, 0)}</div>
        </div>
      </div>
      <p className="mt-2 text-sm">
        {isEven(b.ahead)
          ? <b className="text-slate-200">Even with the S&amp;P 500</b>
          : <b className={ahead ? 'text-green-300' : 'text-red-300'}>{ahead ? 'Ahead' : 'Behind'} by {usd(Math.abs(b.ahead))}</b>}
        <span className="text-slate-300"> on {usd(b.money)} put to work in {b.trades} trade{b.trades === 1 ? '' : 's'}{b.open ? ` (${b.open} still open)` : ''}. {b.beat} of {b.trades} beat the index{evenTail(b)}.</span>
      </p>
      <p className="mt-1.5 text-[11px] text-slate-500">
        {opts
          ? <>{shares ? <>Shares are compared with the same money in {b.symbol}, an S&amp;P 500 fund. </> : <>{b.symbol} is an S&amp;P 500 fund. </>}An options trade moves like more (or less) stock than the cash it ties up, so {opts === 1 ? 'your options trade' : `each of your ${opts} options trades`} is compared with the amount of {b.symbol} that moved like it when it opened: the shares it acted like then (its <Term k="delta">delta</Term>) × the stock's price × the stock's <Term k="beta">beta</Term>. {opts === 1 ? 'Its' : 'Each one\'s'} delta changes as the stock moves and time passes, so that's a match at the start, not for the whole trade. </>
          : <>Each trade's money is compared with {b.symbol}, an S&amp;P 500 fund, </>}
        {opts ? 'Each comparison runs ' : ''}from {b.symbol}'s price when the trade opened to its price when it closed (or now).
        {' '}{opts ? <>Options trades record {b.symbol}'s live price the moment they open, so a new one starts level with the S&amp;P at any hour. </> : ''}
        {rebuiltFor ? `${rebuiltFor}, during` : opts ? '' : 'During'}{rebuiltFor || !opts ? <> market hours that's {b.symbol}'s price within 5 minutes of the trade; while the market is closed, its last close. </> : ''}Cash you didn't invest isn't counted{b.skipped_short ? '; shorts are left out' : ''}{unmatched ? `; ${unmatched} options trade${unmatched === 1 ? ' is' : 's are'} left out (its stock has under 6 months of prices to measure a beta, or its opening price isn't known)` : ''}. Both sides are price changes only: dividends, yours or {b.symbol}'s, aren't counted.
      </p>
      {b.risk && <RiskAllowed r={b.risk} symbol={b.symbol} />}
    </Card>
  );
}

// Jensen's alpha in dollars: each share trade held against beta x its money in SPY (options are already matched),
// so a high-beta stock doesn't count as beating the index in a rising market just for carrying more market risk.
function RiskAllowed({ r, symbol }) {
  const left = r.shares_unmeasured || 0;
  return (
    <div className="mt-3 pt-3 border-t border-slate-800">
      <div className="text-[11px] text-slate-400">Allowing for risk (each stock's <Term k="beta">beta</Term>)</div>
      <p className="mt-1 text-sm">
        {isEven(r.ahead)
          ? <b className="text-slate-200">Even with the S&amp;P 500</b>
          : <b className={r.ahead >= 0 ? 'text-green-300' : 'text-red-300'}>{r.ahead >= 0 ? 'Ahead' : 'Behind'} by {usd(Math.abs(r.ahead))}</b>}
        <span className="text-slate-300">: {signed(r.gain, 0)} vs {signed(r.spy_gain, 0)} in the S&amp;P. {r.beat} of {r.trades} beat it{evenTail(r)}.</span>
      </p>
      <p className="mt-1.5 text-[11px] text-slate-500">
        A stock that has tended to move 2% for each 1% the S&amp;P moves carries twice the market's risk, so it should gain about twice as much in a rising market just for that (and lose twice as much in a falling one). Here each share trade is compared with its money × its stock's beta in {symbol} instead{r.trades > r.shares ? '; options trades are already matched this way' : ''}. What's left is what your picks made beyond the market risk they carried (Jensen's alpha, in dollars; interest on cash is left out).{left ? ` ${left} share trade${left === 1 ? ' is' : 's are'} left out here (no beta measured, usually under 6 months of prices).` : ''}
      </p>
    </div>
  );
}

// "+6.1%" with one decimal; a move that rounds to zero reads "0.0%", never "−0.0%".
const pct1 = (v) => { const r = Number((Number(v) || 0).toFixed(1)); return r === 0 ? '0.0%' : `${r > 0 ? '+' : '−'}${Math.abs(r).toFixed(1)}%`; };
const pts1 = (v) => { const r = Number((Number(v) || 0).toFixed(1)); return r === 0 ? '0.0 pts' : `${r > 0 ? '+' : '−'}${Math.abs(r).toFixed(1)} pts`; };
const dayCount = (n) => `${n} day${n === 1 ? '' : 's'}`;

// What the stock did after the sale, beside the S&P 500 over the same days. A look back, not a grade or advice.
function AfterLine({ t }) {
  const a = t.after;
  if (!a) return null;
  const verb = t.position_type === 'short' ? 'covered' : 'sold';
  const head = a.final ? `90 days after you ${verb}` : `Since you ${verb} (${dayCount(a.days)})`;
  return (
    <div className="text-[11px] text-slate-500">
      {head}: {t.ticker} <span className="text-slate-300">{pct1(a.stock_pct)}</span>, <span className="whitespace-nowrap">S&amp;P 500 {pct1(a.spy_pct)}</span>
      {t.position_type === 'short'
        ? <span className="text-slate-500"> (a short gains when the stock falls)</span>
        : <span className="whitespace-nowrap"> · {pts1(a.vs_spy)} vs the S&amp;P</span>}
    </div>
  );
}

// Sold at a gain vs at a loss, and what each group did next (the disposition effect, described, not diagnosed).
function AfterSaleCard({ a }) {
  if (!a || a.sold < 3) return null;
  const n = (k, w) => `${k} ${w}${k === 1 ? '' : 's'}`;
  const both = a.winners_after != null && a.losers_after != null;
  return (
    <Card className="mt-2">
      <div className="text-xs text-slate-400 font-semibold">After you sold</div>
      <p className="mt-1.5 text-sm text-slate-200">
        Of your {n(a.sold, 'sale')}, {a.sold_gain} {a.sold_gain === 1 ? 'was' : 'were'} at a gain and {a.sold_loss} at a loss{a.even ? ` (${a.even} about even)` : ''}.
        {(a.open_gain + a.open_loss) > 0 && <> You're holding {a.open_gain} at a gain and {a.open_loss} at a loss right now.</>}
      </p>
      {both ? (
        <p className="mt-1 text-sm text-slate-300">
          After the sale, the ones you sold at a gain went <b className="text-slate-100">{pts1(a.winners_after)}</b> vs the S&amp;P 500 on average ({n(a.winners_n, 'sale')});
          the ones sold at a loss, <b className="text-slate-100">{pts1(a.losers_after)}</b> ({n(a.losers_n, 'sale')}).
        </p>
      ) : (
        <p className="mt-1 text-sm text-slate-300">
          Each sale below shows what the stock did next. {a.measured < a.min_tally
            ? `${a.measured} of your sales can be measured so far: too few to see a habit. At ${a.min_tally} this compares the two groups.`
            : 'Too few sales on one side to compare the two groups yet.'}
        </p>
      )}
      <p className="mt-1.5 text-[11px] text-slate-500">
        Many investors sell winners quickly and hold on to losers (the disposition effect). Measured from the stock's close on the day you sold
        to its latest close, for up to 90 days, beside the S&amp;P 500 over the same days. Shorts and older sales with no recorded cost are left out. A look back, not advice.
      </p>
    </Card>
  );
}

// What's held now, measured like a portfolio manager would: beta, the size of a 10% market fall, swings, concentration.
function RiskCard({ r }) {
  if (!r || !r.rows?.length) return null;
  const n = (k, w) => `${k} ${w}${k === 1 ? '' : 's'}`;
  const b2 = (v) => Number(v).toFixed(2);
  const p1 = (v) => `${Number(v).toFixed(1)}%`;
  const signedBeta = (v) => (Math.abs(v) < 0.005 ? '0.00' : `${v < 0 ? '−' : '+'}${Math.abs(v).toFixed(2)}`);
  // Name the strategy ("NVDA bull call spread"), so two options trades on one stock can be told apart.
  const optLabel = (st) => (st ? String(st).toLowerCase() : 'options');
  const stocks = r.rows.filter((x) => x.kind !== 'options');
  const left = [];
  if (r.unmeasured?.length) left.push(`${r.unmeasured.join(', ')} ${r.unmeasured.length === 1 ? "doesn't" : "don't"} have 6 months of prices yet`);
  if (r.options_unmeasured_pct > 0) left.push(`options on ${(r.unmeasured_options || []).join(', ') || 'some stocks'} (${p1(r.options_unmeasured_pct)} of the account) aren't included, since their stock can't be measured yet`);
  const optsIn = r.options_measured > 0 && r.shock_options_usd != null;
  const shockPct = r.shock_usd != null ? (r.shock_usd / r.account) * 100 : null;
  return (
    <Card className="mt-6">
      <div className="text-xs text-slate-400 font-semibold">How much risk you hold</div>
      {r.beta != null ? (
        <p className="mt-1.5 text-sm text-slate-200">
          When the S&amp;P 500 moves 1%, {optsIn ? "today's holdings would tend to move your account" : 'your account has tended to move'} about{' '}
          <b className="text-slate-50">{Math.abs(r.beta).toFixed(2)}%</b>{r.beta < 0 ? ' the other way' : ''} (its <Term k="beta">beta</Term>, {b2(r.beta)}).
          {' '}If the S&amp;P 500 fell 10%, that's roughly{' '}
          <b className={r.shock_usd < 0 ? 'text-red-300' : r.shock_usd > 0 ? 'text-green-300' : 'text-slate-200'}>{signed(r.shock_usd, 0)}</b> ({pct1(shockPct)} of your account){!optsIn ? '.'
            : r.measured_pct > r.options_pct - r.options_unmeasured_pct + 0.05
              ? <>, of which <b className="text-slate-100">{signed(r.shock_options_usd, 0)}</b> on your options, repriced at the lower stock price.</>
              : <>, from repricing your options at the lower stock price.</>}
        </p>
      ) : stocks.length > 0 ? (
        <p className="mt-1.5 text-sm text-slate-300">Your stocks don't have enough price history to measure how they move with the S&amp;P 500 yet.</p>
      ) : null}
      {r.beta != null && left.length > 0 && <p className="mt-1 text-xs text-slate-400">That covers the {p1(r.measured_pct)} of your account we could measure; {left.join('; ')}.</p>}
      {r.vol != null && (
        <p className="mt-1.5 text-sm text-slate-300">
          Today's mix, replayed over the past year, swung about <b className="text-slate-100">{p1(r.vol)}</b> a year (<Term k="volatility">volatility</Term>), vs {p1(r.spy_vol)} for the S&amp;P 500 over the same days.
        </p>
      )}
      {r.bad_days && (
        <p className="mt-1.5 text-sm text-slate-300">{badDaysLine(r.bad_days)}</p>
      )}
      {r.stress?.length > 0 && (
        <div className="mt-2.5">
          <div className="text-xs text-slate-400">Past market falls, on what you hold now</div>
          <table className="mt-1 w-full text-xs tabular-nums">
            <thead>
              <tr className="text-slate-500 text-left">
                <th className="font-semibold pb-1">Period</th>
                <th className="font-semibold pb-1 text-right">S&amp;P 500 (SPY)</th>
                <th className="font-semibold pb-1 text-right">Your account</th>
              </tr>
            </thead>
            <tbody className="text-slate-300">
              {stressRows(r.stress).map((x) => (
                <tr key={x.key} className="border-t border-slate-800 align-top">
                  <td className="py-1"><span className="text-slate-100">{x.label}</span><span className="block text-[11px] text-slate-500">{x.when}</span></td>
                  <td className="py-1 text-right">{x.spy}</td>
                  <td className={`py-1 text-right font-semibold ${x.tone === 'down' ? 'text-red-300' : x.tone === 'up' ? 'text-green-300' : 'text-slate-200'}`}>
                    {x.usd}<span className="block text-[11px] font-normal text-slate-400">{x.pct} of account</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="mt-1.5 text-sm text-slate-300">
        Largest holding: <b className="text-slate-100">{r.largest.ticker}{r.largest.kind === 'options' ? ` ${optLabel(r.largest.structure)}` : r.largest.kind === 'short' ? ' (short)' : ''}</b>, {p1(r.largest.pct)} of your account. Cash: {p1(r.cash_pct)}.
        {r.holdings > 1 && r.effective_n != null && <> Your {n(r.holdings, 'holding')} are sized like about {r.effective_n.toFixed(1)} equal ones.</>}
      </p>
      <table className="mt-3 w-full text-xs tabular-nums">
        <thead>
          <tr className="text-slate-500 text-left">
            <th className="font-semibold pb-1">Holding</th>
            <th className="font-semibold pb-1 text-right">Of account</th>
            <th className="font-semibold pb-1 text-right">Beta</th>
            <th className="font-semibold pb-1 text-right">Swings a year</th>
          </tr>
        </thead>
        <tbody className="text-slate-300">
          {r.rows.map((x, i) => (
            <Fragment key={`${x.ticker}-${x.kind}-${i}`}>
              <tr className="border-t border-slate-800">
                <td className="py-1 font-bold text-slate-100">{x.ticker}{x.kind === 'options' ? <span className="font-normal text-slate-400"> {optLabel(x.structure)}</span> : x.kind === 'short' ? <span className="font-normal text-slate-400"> short</span> : null}</td>
                <td className="py-1 text-right">{p1(Math.abs(x.weight))}</td>
                <td className="py-1 text-right">{x.beta != null ? b2(x.beta) : '—'}</td>
                <td className="py-1 text-right">{x.vol != null ? p1(x.vol) : '—'}</td>
              </tr>
              {x.kind === 'options' && x.delta != null && (
                <tr><td colSpan={4} className="pb-1.5 text-[11px] leading-snug text-slate-400">
                  {Math.abs(x.delta) < 0.05
                    ? 'No stock exposure right now.'
                    : <>Acts like {x.delta < 0 ? 'a short of ' : ''}<b className="text-slate-200">{Math.abs(x.delta) >= 10 ? `about ${shares(Math.round(Math.abs(x.delta)))}` : shares(Math.abs(x.delta))}</b> of {x.ticker} today ({usd(Math.abs(x.exposure))}, {p1(Math.abs(x.exposure_pct))} of your account{x.delta < 0 ? ', against the market' : ''}){x.beta != null && x.exposure_pct != null ? <> · counts {signedBeta(x.exposure_pct / 100 * x.beta)} toward the account's beta ({x.exposure_pct < 0 ? '−' : ''}{p1(Math.abs(x.exposure_pct))} × {b2(x.beta)})</> : null}{x.shock_usd != null ? <> · if the S&amp;P 500 fell 10%: <span className={x.shock_usd < 0 ? 'text-red-300' : x.shock_usd > 0 ? 'text-green-300' : ''}>{signed(x.shock_usd, 0)}</span></> : null}.</>}
                </td></tr>
              )}
            </Fragment>
          ))}
        </tbody>
      </table>
      <p className="mt-2 text-[11px] text-slate-500">
        From each stock's daily closes over the past year beside the S&amp;P 500 ({r.symbol || 'SPY'}). The account's beta is each holding's beta times its share of the account (for options, the stock they act like, not what they cost), added up; cash counts as 0 and shorts count against.
        Stocks also move on their own news, which beta doesn't capture, so this is a guide to how the account has moved with the market, not a forecast. {optsIn
          ? <> Options count at the shares they act like today (their <Term k="delta">delta</Term>): that exposure times the stock's beta goes into the account's beta and swings. That exposure changes as the stock moves, so for the 10% fall each options trade is repriced at the price the stock would reach (its beta times 10% lower), with the same estimated prices as above{r.shock_options_linear_usd != null && Math.abs(r.shock_options_linear_usd - r.shock_options_usd) >= 1 ? `; a straight-line delta estimate would have said ${signed(r.shock_options_linear_usd, 0)} on them` : ''}.</>
          : r.options_pct > 0 ? ' Options count in the sizes; their stock exposure needs 6 months of prices for that stock.' : ''}{r.bad_days ? ` ${badDaysNote(r.bad_days, optsIn)}` : ''}{r.stress?.length ? ` ${stressNote(r.stress, optsIn)}` : ''} A description, not advice.
      </p>
    </Card>
  );
}

// One sold / closed / expired trade: what it cost, what came back, the gain. These are the numbers that moved the cash.
// Risk-neutral chances for an open options trade, from today's price to expiration (strategy.position_odds), measured
// against what it cost to open: the same reading as the idea card's odds panel, so a reviewer can follow one trade.
function OpenOdds({ o }) {
  const d = o.odds;
  if (!d) return null;
  const pc = (v) => (v < 1 && v > 0 ? '<1%' : v > 99 && v < 100 ? '>99%' : `${Math.round(v)}%`);
  const k = (x) => `$${Number(x).toLocaleString('en-US', { minimumFractionDigits: Number.isInteger(x) ? 0 : 2, maximumFractionDigits: 2 })}`;
  const tiles = [
    { k: 'Ends with a gain', v: d.gain, t: 'text-green-300' },
    d.full_gain != null && d.full_gain > 0 && { k: `Max gain, ${usd(d.max_gain_usd)}`, v: d.full_gain, t: 'text-green-300' },
    d.full_loss != null && d.full_loss > 0 && { k: `Max loss, ${usd(d.max_loss_usd)}`, v: d.full_loss, t: 'text-red-300' },
  ].filter(Boolean);
  const be = d.break_even || [];
  const where = be.length === 1 && d.gain_side === 'above' ? `above ${k(be[0])}`
    : be.length === 1 && d.gain_side === 'below' ? `below ${k(be[0])}`
    : be.length === 2 && d.gain_side === 'between' ? `between ${k(be[0])} and ${k(be[1])}`
    : be.length === 2 && d.gain_side === 'outside' ? `below ${k(be[0])} or above ${k(be[1])}` : '';
  const src = d.per_leg_vols ? "each strike's own volatility, as this trade is marked" : 'the same volatility this trade is marked at';
  return (
    <div className="mt-2 rounded-lg border border-slate-700 bg-slate-800/40 px-3 py-2">
      <div className="text-[11px] font-semibold text-slate-300">Chances from here, at expiration ({d.days} day{d.days === 1 ? '' : 's'} left)</div>
      <div className={`mt-1.5 grid gap-1.5 ${tiles.length === 3 ? 'grid-cols-3' : tiles.length === 2 ? 'grid-cols-2' : 'grid-cols-1'}`}>
        {tiles.map((x) => (
          <div key={x.k} className="rounded-md bg-slate-900/50 px-1.5 py-1.5 text-center">
            <div className={`text-sm font-bold tabular-nums ${x.t}`}>{pc(x.v)}</div>
            <div className="text-[10px] leading-snug text-slate-400">{x.k}</div>
          </div>
        ))}
      </div>
      <p className="mt-1.5 text-[10.5px] leading-snug text-slate-500">
        {where ? `A gain needs ${o.ticker} ${where} at the close on expiration day, counting what the trade cost (or paid you) to open.` : 'A gain means ending ahead of what the trade cost (or paid you) to open.'}{' '}
        Risk-neutral odds read from {src} and {o.ticker} at {usd(o.spot, 2)} now, not our forecast;{' '}
        {o.divs_ahead?.length ? `allowing for ${divWords([{ instrument: 'option', divs: o.divs_ahead }])}` : 'no dividends'}, held to the end.
      </p>
    </div>
  );
}

// Where an open options trade's gain came from (practice_options.pnl_explain): the gain since the open re-priced in
// steps (time, the stock's move, volatility) plus dividends on its shares; the rows add up to the gain shown above.
function OpenExplain({ o }) {
  const e = o.explain;
  const src = o.marks?.source;
  const rows = explainRows(e, o.ticker, src);
  if (!rows) return null;
  const sum = explainSummary(e);
  return (
    <details className="group mt-2 rounded-lg border border-slate-700 bg-slate-800/40 px-3 py-2">
      <summary className="cursor-pointer list-none flex items-center justify-between gap-2 text-[11px] font-semibold text-slate-300">
        <span>{explainTitle(e)}{sum && <span className="font-normal text-slate-400">{sum.split(' · ').map((x) => <Fragment key={x}> · <span className="whitespace-nowrap">{x}</span></Fragment>)}</span>}</span>
        <span className="text-slate-500 group-open:rotate-180 transition-transform" aria-hidden>▾</span>
      </summary>
      <div className="mt-2 rounded-md bg-slate-900/50 px-2.5 py-1.5 text-[11.5px]">
        {rows.map((r) => (
          <div key={r.k} className="flex items-baseline justify-between gap-3 py-0.5">
            <span className="text-slate-300 min-w-0">{r.label}</span>
            <span className={`shrink-0 font-semibold tabular-nums ${r.v > 0.004 ? 'text-green-300' : r.v < -0.004 ? 'text-red-300' : 'text-slate-400'}`}>{r.text}</span>
          </div>
        ))}
        <div className="mt-1 flex items-baseline justify-between gap-3 border-t border-slate-700 pt-1">
          <span className="font-semibold text-slate-200">{o.contracts === 1 ? 'Since it opened' : `Since it opened, all ${o.contracts} contracts`}</span>
          <span className="shrink-0 font-bold tabular-nums text-slate-100">{explainMoney(e.total)}</span>
        </div>
      </div>
      <p className="mt-1.5 text-[10.5px] leading-snug text-slate-500">{explainNote(e, src)}{rows.some((r) => r.k === 'rest') ? ' "The rest" is the opening price against the model at the open (cent rounding).' : ''} Estimates from the model, not quotes.</p>
    </details>
  );
}

// "What if" grid for an open options trade (practice_options.scenarios): the gain since it opened if the stock were at
// a few prices, fully re-priced today and at expiration. Folded; the title carries the ~1 sd moves either way, today.
function OpenScenarios({ o }) {
  const sc = o.scenarios;
  const rows = scenarioRows(sc);
  if (!rows) return null;
  const h = scenarioHeads(sc, o.ticker);
  const tone = (v) => (v > 0.5 ? 'text-green-300' : v < -0.5 ? 'text-red-300' : 'text-slate-300');
  return (
    <details className="group mt-2 rounded-lg border border-slate-700 bg-slate-800/40 px-3 py-2">
      <summary className="cursor-pointer list-none flex items-center justify-between gap-2 text-[11px] font-semibold text-slate-300">
        <span>What if {o.ticker} moves?{' '}<span className="font-normal text-slate-400">{scenarioSummary(sc).split(' · ').map((x, i) => <Fragment key={x}>{i ? ' · ' : '· '}<span className="whitespace-nowrap">{x}</span></Fragment>)}</span></span>
        <span className="text-slate-500 group-open:rotate-180 transition-transform" aria-hidden>▾</span>
      </summary>
      <table className="mt-2 w-full text-[11.5px] tabular-nums">
        <thead>
          <tr className="text-[10px] text-slate-500 text-left">
            <th className="font-semibold pb-1">{h.price}</th>
            <th className="font-semibold pb-1 text-right">{h.now}</th>
            <th className="font-semibold pb-1 text-right">{h.expiry}</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.key} className={`border-t border-slate-800 ${r.here ? 'bg-slate-900/60' : ''}`}>
              <td className="py-1 pr-2 text-slate-300"><span className={r.here ? 'font-semibold text-slate-100' : ''}>{r.move}</span> <span className="text-slate-500">{r.price}</span></td>
              <td className={`py-1 text-right font-semibold ${tone(r.nowV)}`}>{r.now}</td>
              <td className={`py-1 text-right font-semibold ${tone(r.expiryV)}`}>{r.expiry}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mt-1.5 text-[11px] leading-snug text-slate-300">{scenarioVolLine(sc, o.marks?.source)}</p>
      <p className="mt-1 text-[10.5px] leading-snug text-slate-500">{scenarioNote(sc, o.ticker)} Estimates from the model, not quotes.</p>
    </details>
  );
}

// Greeks of an open options trade today (practice_options._greeks), on the same price, vols, dividends and expiry
// its estimated value uses, for the whole trade (all its contracts). Folded by default; the summary carries delta
// and theta, the two a holder watches.
function OpenGreeks({ o }) {
  const g = o.greeks;
  if (!g) return null;
  const rows = greeksRows(g, o.ticker, o.marks?.source !== 'today');
  const vols = g.per_leg_vols ? "each strike's own volatility, as this trade is marked" : `the ${((Number(o.pricing_vol) || 0) * 100).toFixed(1)}% volatility this trade is marked at`;
  return (
    <details className="group mt-2 rounded-lg border border-slate-700 bg-slate-800/40 px-3 py-2">
      <summary className="cursor-pointer list-none flex items-center justify-between gap-2 text-[11px] font-semibold text-slate-300">
        <span>Greeks today <span className="font-normal text-slate-400">· delta {rows[0].v} · theta {rows[2].v}</span></span>
        <span className="text-slate-500 group-open:rotate-180 transition-transform" aria-hidden>▾</span>
      </summary>
      <dl className="mt-2 grid grid-cols-2 gap-1.5">
        {rows.map((r) => (
          <div key={r.k} className="rounded-md bg-slate-900/50 p-2">
            <dt className="text-[10px] text-slate-500">{r.k}</dt>
            <dd className="text-sm font-bold tabular-nums text-slate-100">{r.v}</dd>
            <dd className="text-[10.5px] leading-snug text-slate-400 mt-0.5">{r.t}</dd>
          </div>
        ))}
      </dl>
      <p className="mt-1.5 text-[10.5px] leading-snug text-slate-500">
        {o.contracts === 1 ? 'For 1 contract' : `For all ${o.contracts} contracts`}: Black-Scholes at {vols}, {o.ticker} at {usd(o.spot, 2)}, {g.days} day{g.days === 1 ? '' : 's'} to expiry,
        a {((g.rate ?? 0.04) * 100).toFixed(1)}% risk-free rate and {o.divs_ahead?.length ? `allowing for ${divWords([{ instrument: 'option', divs: o.divs_ahead }])}` : 'no dividends'}: the same model as the trade's estimated value, so they say how that value moves. They change as the price moves and time passes.
      </p>
    </details>
  );
}

// Shown when Close is tapped on an options trade: what the listed quotes would pay for it, beside the practice estimate.
function ExitQuote({ id }) {
  const [q, setQ] = useState(undefined);
  useEffect(() => {
    let live = true;
    optionExitQuote(id).then((r) => live && setQ(r)).catch(() => live && setQ({ available: false }));
    return () => { live = false; };
  }, [id]);
  if (q === undefined) return <p className="mt-2 text-[11px] text-slate-500">Reading the listed quotes…</p>;
  const t = exitQuoteLines(q);
  return (
    <div className="mt-2 rounded-lg border border-slate-700 bg-slate-800/40 px-3 py-2 text-[11px] leading-snug text-slate-400">
      <div className="font-semibold text-slate-300">If you closed this for real</div>
      <p className="mt-1">{t.main}</p>
      {t.why && <p className="mt-1">{t.why}</p>}
      {t.legs && <p className="mt-1 text-slate-500">{t.legs} (per share)</p>}
      {t.source && <p className="mt-1 text-slate-500">{t.source}</p>}
      {t.wide && <p className="mt-1 text-amber-200/90">{t.wide}</p>}
    </div>
  );
}

function ClosedRow({ t }) {
  const known = t.pnl != null;
  const opt = t.kind === 'options';
  const tag = opt ? (t.expired ? 'Expired' : 'Closed') : (t.position_type === 'short' ? 'Covered' : 'Sold');
  return (
    <Card className="py-3">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex items-center gap-2 flex-wrap">
            <span className="text-lg font-extrabold">{t.ticker}</span>
            {opt && <span className="text-[10px] font-bold uppercase rounded-full px-2 py-0.5 bg-blue-500/15 text-blue-200">{t.structure}</span>}
            <span className="text-[10px] font-bold uppercase rounded-full px-2 py-0.5 bg-slate-800 text-slate-300">{tag} {shortDate(t.closed_at)}</span>
          </div>
          {opt ? (
            <>
              {legsText(t.legs) && <div className="text-xs text-slate-300 mt-0.5">{legsText(t.legs)}</div>}
              <div className="text-xs text-slate-400">{t.contracts} contract{t.contracts > 1 ? 's' : ''} · set aside {usd(t.cost)} · got back {usd(t.proceeds)}{t.expired && t.proceeds === 0 ? ' (expired worthless)' : ''}</div>
              {settleNote(t) && <div className="text-xs text-slate-400 mt-0.5">{settleNote(t)}</div>}
              <OptionSplitLine o={t} />
            </>
          ) : known ? (
            <div className="text-xs text-slate-400">{shares(t.quantity)} · bought {usd(t.avg_price, 2)} · sold {usd(t.exit_price, 2)} · got {usd(t.proceeds)}</div>
          ) : (
            <div className="text-xs text-slate-400">{shares(t.quantity)} sold at {usd(t.exit_price, 2)} for {usd(t.proceeds)} · cost not recorded (an older sale)</div>
          )}
        </div>
        {known && (
          <div className="text-right shrink-0">
            <div className={`text-base font-extrabold ${tone(t.pnl, 'text-green-300', 'text-red-300', 'text-slate-300')}`}>{signed(t.pnl)}</div>
            {t.pnl_pct != null && <div className={`text-xs ${tone(t.pnl, 'text-green-400/80', 'text-red-400/80', 'text-slate-400')}`}>{fmtPct(t.pnl_pct)}</div>}
          </div>
        )}
      </div>
      {t.belief && <p className="mt-1.5 text-xs text-slate-400 italic truncate">“{t.belief}”</p>}
      <div className="mt-1"><SpyLine v={t.vs_spy} ticker={t.ticker} /></div>
      {!opt && <AfterLine t={t} />}
    </Card>
  );
}

// Trim or add to an open position, sized like a desk: any % of the position (or dollars) to sell; dollars or any
// % of the account to add. What it comes to is shown before the button; the server works out the same shares
// (fractional, to 4 decimals) and sells all of it when less than $1 would be left.
const pctTxt = weightTxt;

// Closing a short means buying the shares back. Cash moves by the short's gain or loss, not by the buy-back price.
// Outside regular hours. Since Dec 6 2026 US stocks trade 23 hours on weekdays (overnight 9 pm–4 am, pre-market,
// after-hours), but those sessions take limit orders and practice share orders are market orders, so they still
// fill at the 9:30 open. Options aren't part of it. `session` comes from the server (market.session_at).
function MarketSession({ mkt }) {
  const sess = mkt.session;
  const trading = sess === 'overnight' || sess === 'pre' || sess === 'after';
  const head = trading ? `${mkt.session_label}: stocks trade, but thinly and at wider prices.`
    : sess === 'pause' ? `${mkt.session_label}. Overnight trading starts at 9 pm.`
    : mkt.trades_again_text ? `Market closed. Stocks trade again ${mkt.trades_again_text} (overnight session).`
    : 'Market closed.';
  return (
    <div className="mt-4 flex items-start gap-2 text-sm text-slate-400" role="status">
      <span className={`mt-1.5 w-1.5 h-1.5 rounded-full shrink-0 ${trading ? 'bg-sky-300' : 'bg-amber-300'}`} aria-hidden />
      <span>
        {head} Practice share trades fill at the regular open ({mkt.next_open_text}).
        {sess && <span className="block mt-0.5 text-xs text-slate-500">Outside {regularHours()}, brokers usually take only limit orders. Practice share orders are market orders, so they wait for the open. Options trade in regular hours only.</span>}
      </span>
    </div>
  );
}

function CoverSheet({ p, plan, ready, mode, setMode, raw, setRaw, closedMarket, busy, onKeep, onSell }) {
  const gain = ready ? (Number(p.avg_price) - Number(p.current_price)) * plan.qty : 0;
  return (
    <div className="mt-3 rounded-xl border border-slate-700 bg-slate-950/50 p-3">
      <SizeInput title="Buy back" modes={['pos', 'usd']} mode={mode} onMode={(m) => { setMode(m); setRaw(''); }} raw={raw} onRaw={setRaw}
        picks={{ pos: [25, 33, 50, 100] }} accent="red">
        {!ready ? `You're short ${shares(p.quantity)}; buying them all back costs ${usd(p.market_value, 2)} now. Type any % of it or a dollar amount.`
          : `${plan.all ? `All ${shares(plan.qty)}` : `${shares(plan.qty)} (${pctTxt(plan.pctOfPosition)} of the short)`}, about ${usd(plan.value, 2)} to buy back. You sold them at ${usd(p.avg_price, 2)}, so your cash ${gain >= 0 ? 'gains' : 'loses'} about ${usd(Math.abs(gain), 2)} and the margin comes back.${plan.all ? '' : ` You stay short ${shares(plan.left)}.`}`}
        {ready && closedMarket ? ` Outside regular hours (${regularHours()}), so it happens at the opening price, which can be different.` : ''}
      </SizeInput>
      <div className="mt-3 flex gap-2">
        <button onClick={onKeep} className="rounded-xl px-3 py-2 text-xs font-semibold bg-slate-800 border border-slate-700">Cancel</button>
        <button onClick={() => onSell(plan.all ? {} : mode === 'pos' ? { fraction: Math.min(100, parseAmount(raw)) / 100 } : { amount_usd: parseAmount(raw) })}
          disabled={busy || !ready}
          className="flex-1 rounded-xl px-3 py-2 text-xs font-bold bg-red-600 hover:bg-red-500 disabled:opacity-60">
          {busy ? 'Buying back…' : closedMarket ? `Buy back ${plan.all ? 'all' : shares(plan.qty)} at the open` : `Buy back ${plan.all ? 'all' : shares(plan.qty)}`}
        </button>
      </div>
    </div>
  );
}

function SellSheet({ p, closedMarket, busy, onKeep, onSell }) {
  const [mode, setMode] = useState('pos');
  const [raw, setRaw] = useState('');
  const plan = sellPlan(p, mode === 'pos' ? 'pct' : 'usd', raw);
  const ready = plan.qty > 0;
  if (p.position_type === 'short') return <CoverSheet p={p} plan={plan} ready={ready} mode={mode} setMode={setMode} raw={raw} setRaw={setRaw} closedMarket={closedMarket} busy={busy} onKeep={onKeep} onSell={onSell} />;
  return (
    <div className="mt-3 rounded-xl border border-slate-700 bg-slate-950/50 p-3">
      <SizeInput title="Sell" modes={['pos', 'usd']} mode={mode} onMode={(m) => { setMode(m); setRaw(''); }} raw={raw} onRaw={setRaw}
        picks={{ pos: [25, 33, 50, 100] }} accent="red">
        {!ready ? `You hold ${shares(p.quantity)}, worth ${usd(p.market_value, 2)}. Type any % of it or a dollar amount.`
          : plan.all ? `All ${shares(plan.qty)}, worth ${usd(plan.value, 2)} now${plan.tooMuch ? ` (that's more than you hold)` : ''}.`
          : `${shares(plan.qty)} (${pctTxt(plan.pctOfPosition)} of the position), worth ${usd(plan.value, 2)} now. You keep ${shares(plan.left)}.`}
        {ready && closedMarket ? ` Outside regular hours (${regularHours()}), so it sells at the opening price, which can be different.` : ''}
      </SizeInput>
      <div className="mt-3 flex gap-2">
        <button onClick={onKeep} className="rounded-xl px-3 py-2 text-xs font-semibold bg-slate-800 border border-slate-700">Cancel</button>
        <button onClick={() => onSell(plan.all ? {} : mode === 'pos' ? { fraction: Math.min(100, parseAmount(raw)) / 100 } : { amount_usd: parseAmount(raw) })}
          disabled={busy || !ready}
          className="flex-1 rounded-xl px-3 py-2 text-xs font-bold bg-red-600 hover:bg-red-500 disabled:opacity-60">
          {busy ? 'Selling…' : closedMarket ? `Sell ${plan.all ? 'all' : shares(plan.qty)} at the open` : `Sell ${plan.all ? 'all' : shares(plan.qty)} for ${usd(plan.value)}`}
        </button>
      </div>
    </div>
  );
}

function BuySheet({ p, account, closedMarket, busy, onKeep, onBuy }) {
  const [mode, setMode] = useState('usd');
  const [raw, setRaw] = useState('');
  const dollars = Math.round(toDollars(mode, raw, account?.total_value || 0) * 100) / 100;
  const plan = buyPlan(dollars, Number(p.current_price) || 0, { accountValue: account?.total_value || 0, cash: account?.buying_power ?? null, held: p.quantity });
  const ready = plan.shares > 0 && !plan.over;
  // Average cost after the add, at today's price (the server blends the same way: total cost / total shares).
  const held = Number(p.quantity) || 0, avg = Number(p.avg_price) || 0;
  const newAvg = held + plan.shares > 0 ? (held * avg + plan.cost) / (held + plan.shares) : avg;
  const avgTxt = Math.abs(newAvg - avg) < 0.005 ? `Your average cost stays ${usd(avg, 2)}.`
    : `Your average cost goes from ${usd(avg, 2)} to about ${usd(newAvg, 2)}.`;
  return (
    <div className="mt-3 rounded-xl border border-slate-700 bg-slate-950/50 p-3">
      <SizeInput title="Add" mode={mode} onMode={(m) => { setMode(m); setRaw(''); }} raw={raw} onRaw={setRaw}
        picks={{ usd: [500, 1000, 2500, 5000], pct: [1, 2.5, 5, 10] }}>
        {!(plan.shares > 0) ? `${p.ticker} is ${pctTxt(((Number(p.market_value) || 0) / Math.max(1, account?.total_value || 1)) * 100)} of your account now. Type dollars or a % of the account to add.`
          : <>{usd(plan.cost, 2)} buys {shares(plan.shares)} · {p.ticker} goes to <b className="text-slate-200">{pctTxt(plan.weightAfter)}</b> of your account
            {plan.over ? '' : ` · ${usd(plan.cashLeft)} cash left`}. {avgTxt}</>}
        {plan.over && <span className="block text-amber-200">That's more than your {usd(account.buying_power)} of spare practice cash.</span>}
        {ready && closedMarket ? ` Outside regular hours (${regularHours()}), so it buys at the opening price, which can be different.` : ''}
      </SizeInput>
      <div className="mt-3 flex gap-2">
        <button onClick={onKeep} className="rounded-xl px-3 py-2 text-xs font-semibold bg-slate-800 border border-slate-700">Cancel</button>
        <button onClick={() => onBuy(dollars)} disabled={busy || !ready}
          className="flex-1 rounded-xl px-3 py-2 text-xs font-bold bg-blue-600 hover:bg-blue-500 disabled:opacity-60">
          {busy ? 'Buying…' : closedMarket ? `Buy ${usd(dollars)} more at the open` : `Buy ${usd(dollars)} more`}
        </button>
      </div>
    </div>
  );
}

export default function PracticePage() {
  const navigate = useNavigate();
  const [s, setS] = useState({ loading: true });
  const [confirm, setConfirm] = useState(null);
  const [closing, setClosing] = useState(null);
  const [toast, setToast] = useState(null);
  const [allClosed, setAllClosed] = useState(false);

  const load = useCallback(() => {
    setS((x) => ({ ...x, refreshing: true }));
    getPortfolio().then((d) => setS({ data: d })).catch((e) => setS({ error: e.message }));
  }, []);
  useEffect(() => { load(); const id = setInterval(load, 60000); return () => clearInterval(id); }, [load]);

  const sell = async (p, how = {}) => {
    setClosing(p.position_id);
    try {
      const r = await closePosition(p.position_id, how);
      if (r?.status === 'queued') {
        setToast(r.message);
        setTimeout(() => setToast(null), 5000);
      } else {
        const pnl = Number(r?.realized_pnl ?? 0);
        const verb = p.position_type === 'short' ? 'Bought back' : 'Sold';
        setToast(r?.remaining > 0
          ? `${verb} ${shares(r.quantity)} of ${p.ticker}: ${signed(pnl)}. ${shares(r.remaining)} ${p.position_type === 'short' ? 'still short' : 'left'}.`
          : `${verb} ${p.ticker}: ${signed(pnl)} `);
        setTimeout(() => setToast(null), 3500);
      }
      load();
    } catch (e) {
      setToast(`Couldn't sell: ${e.message}`);
      setTimeout(() => setToast(null), 3500);
    } finally {
      setClosing(null); setConfirm(null);
    }
  };

  const [adding, setAdding] = useState(null);
  const buyMore = async (p, dollars) => {
    setClosing(p.position_id);
    try {
      const r = await paperTrade({ ticker: p.ticker, type: 'Buy Stock', asset_class: 'equity',
        trade_legs: [{ action: 'Buy', ticker: p.ticker }], investment_amount: dollars }, p.belief || '');
      setToast(r?.status === 'queued' ? r.message : r?.status === 'success' ? `Added ${usd(dollars)} of ${p.ticker}.` : `Couldn't buy: ${r?.message || 'try again'}`);
      if (r?.status === 'success' || r?.status === 'queued') setAdding(null);
      load();
    } catch (e) { setToast(`Couldn't buy: ${e.message}`); }
    finally { setClosing(null); setTimeout(() => setToast(null), 5000); }
  };

  const cancel = async (o) => {
    try { await cancelQueued(o.order_id); setToast(`Cancelled the queued ${o.ticker} order`); }
    catch (e) { setToast(`Couldn't cancel: ${e.message}`); }
    setTimeout(() => setToast(null), 3500);
    load();
  };

  const a = s.data?.account;
  const positions = s.data?.positions || [];
  const queued = s.data?.queued_orders || [];
  const opts = s.data?.option_positions || [];
  const closedTrades = s.data?.closed_trades || [];
  const closedKnown = closedTrades.filter((t) => t.pnl != null);
  const realized = closedKnown.reduce((x, t) => x + Number(t.pnl), 0);
  const closedShown = allClosed ? closedTrades : closedTrades.slice(0, 5);
  const closeOpt = async (o) => {
    setClosing(o.position_id);
    try {
      const r = await closeOption(o.position_id);
      setToast(r?.status === 'success' ? r.message : `Couldn't close: ${r?.message || 'try again'}`);
      load();
    } catch (e) { setToast(`Couldn't close: ${e.message}`); }
    finally { setClosing(null); setConfirm(null); setTimeout(() => setToast(null), 3500); }
  };
  const mkt = s.data?.market;
  const sellQueued = new Set(queued.filter((o) => o.side === 'sell').map((o) => o.ticker));
  const start = s.data?.summary?.starting_balance || 100000;
  // A practice short adds only its gain or loss to the account (opening it left cash alone), so the legend shows it on its
  // own: Holdings (what the shares + options are worth now) + Shorts (their gain or loss) + Cash = Account value.
  // "Holdings", not "Invested": it's today's market value, and the S&P card below counts the money put in.
  const shortPnl = positions.filter((p) => p.position_type === 'short').reduce((t, p) => t + (Number(p.unrealized_pnl) || 0), 0);
  const hasShorts = positions.some((p) => p.position_type === 'short');
  const invested = a ? Number(a.equity_value) - shortPnl : 0;
  const investedPct = a ? Math.max(0, Math.min(100, (invested / Math.max(1, a.total_value)) * 100)) : 0;

  return (
    <Page
      title="Practice"
      subtitle="$100,000 of pretend money. Real prices."
      right={
        <button onClick={load} aria-label="Refresh" className="mt-2 w-10 h-10 rounded-full border border-slate-800 text-slate-400 flex items-center justify-center hover:text-white hover:border-slate-600">
          <RefreshCw className={`w-4 h-4 ${s.refreshing ? 'animate-spin' : ''}`} />
        </button>
      }
    >
      {s.loading && <div className="mt-6 h-40 rounded-3xl bg-slate-800/50 animate-pulse" />}
      {s.error && <Card className="mt-6 text-sm text-red-200 border-red-500/40">Couldn't load your practice account: {s.error}</Card>}

      {a && (
        <Card className="mt-6 bg-slate-900 border-slate-800">
          <div className="flex items-start justify-between">
            <div>
              <div className="text-xs text-slate-500">Account value</div>
              <div className="mt-1 text-5xl font-semibold tracking-tight tabular-nums">{usd(a.total_value)}</div>
              <div className={`mt-1 text-sm font-medium tabular-nums ${a.total_pnl >= 0 ? 'text-green-300' : 'text-red-300'}`}>
                {signed(a.total_pnl)} ({fmtPct(a.total_return_pct)}) <span className="text-slate-500 font-normal">all time</span>
              </div>
              {Math.abs(Number(a.dividends) || 0) >= 0.005 && (
                <div className="mt-0.5 text-xs text-slate-300">
                  Includes {signed(a.dividends)} in dividends{Number(a.dividends) < 0 ? ' (net, after those charged on shorts)' : ''}, paid into cash.
                </div>
              )}
            </div>
          </div>
          <div className="mt-4 h-1.5 rounded-full bg-slate-800 overflow-hidden flex">
            <motion.div className="h-full bg-blue-400" initial={{ width: 0 }} animate={{ width: `${investedPct}%` }} transition={{ duration: 0.8 }} />
          </div>
          <div className="mt-1.5 flex justify-between text-xs text-slate-300">
            <span><span className="inline-block w-2 h-2 rounded-full bg-blue-400 mr-1" />Holdings {usd(invested)}</span>
            {hasShorts && <span className={shortPnl >= 0 ? 'text-green-300' : 'text-red-300'}>Shorts {signed(shortPnl, 0)}</span>}
            <span>Cash {usd(a.cash_balance)}</span>
          </div>
          {heldForOrders(a) > 0 && (
            <p className="mt-1 text-right text-[11px] text-slate-400">{usd(heldForOrders(a))} of it is held for orders waiting for the open{Number(a.short_margin) >= 0.5 ? '.' : <>; {usd(a.buying_power)} is free to trade.</>}</p>
          )}
          {Number(a.short_margin) >= 0.5 && (
            <p className="mt-1 text-right text-[11px] text-slate-400">{usd(a.short_margin)} of it is set aside as margin for your short{positions.filter((p) => p.position_type === 'short').length > 1 ? 's' : ''} (25% of what you sold); {usd(a.buying_power)} is free to trade.</p>
          )}
        </Card>
      )}

      <BenchmarkCard b={s.data?.benchmark} />

      {mkt && !mkt.is_open && <MarketSession mkt={mkt} />}

      {queued.length > 0 && (
        <>
          <div className="mt-6 text-xs text-slate-400 font-semibold">Waiting for the open</div>
          <div className="mt-2 space-y-2">
            {queued.map((o) => (
              <Card key={o.order_id} className="flex items-center justify-between gap-3 py-3">
                <div className="min-w-0">
                  <div className="font-bold">{o.side === 'sell' ? 'Sell' : o.side === 'short' ? 'Short' : 'Buy'} {o.ticker}</div>
                  <div className="text-xs text-slate-400">{shares(o.quantity)} · fills at the opening price{o.side !== 'sell' ? ` · about ${usd(o.quantity * o.est_price)} now` : ''}</div>
                  <QueuedSplitLine o={o} />
                </div>
                <button onClick={() => cancel(o)} className="rounded-xl border border-slate-600 px-3 py-2 text-sm font-semibold hover:border-slate-400">Cancel</button>
              </Card>
            ))}
          </div>
        </>
      )}

      {a && positions.length === 0 && queued.length === 0 && opts.length === 0 && (
        <Card className="mt-4 text-center py-7">
          <LineChart className="mx-auto w-8 h-8 text-slate-600" aria-hidden />
          <div className="mt-2 font-bold text-lg">{closedTrades.length ? 'No open positions' : 'Nothing here yet'}</div>
          <p className="mt-1 text-sm text-slate-400 max-w-xs mx-auto">{closedTrades.length ? 'Your past trades are below. ' : ''}Share a belief, pick a stock idea and tap <Term k="paper trade">Paper trade</Term>. It lands here.</p>
          <button onClick={() => navigate('/chat')} className="mt-5 rounded-2xl bg-blue-600 hover:bg-blue-500 px-5 py-3 font-bold">Find an idea</button>
          <p className="mt-4 text-xs text-slate-500">Calls you made without practice money are in{' '}
            <button onClick={() => navigate('/my')} className="underline text-slate-300">My beliefs</button>.</p>
        </Card>
      )}

      {positions.length > 0 && <div className="mt-6 text-xs text-slate-400 font-semibold">Your positions</div>}
      <div className="mt-2 space-y-3">
        <AnimatePresence>
          {positions.map((p) => {
            return (
              <motion.div key={p.position_id || p.strategy_id} layout initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, x: -40 }}>
                <Card>
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="text-xl font-extrabold">{p.ticker}</span>
                        <span className="text-[10px] font-bold uppercase rounded-full px-2 py-0.5 bg-slate-800 text-slate-300">{p.position_type}</span>
                      </div>
                      <div className="text-xs text-slate-400">{shares(p.quantity)} @ {usd(p.avg_price, 2)} · now {usd(p.current_price, 2)}</div>
                    </div>
                    <div className="text-right shrink-0">
                      <div className={`text-lg font-extrabold ${tone(p.unrealized_pnl, 'text-green-300', 'text-red-300', 'text-slate-300')}`}>{signed(p.unrealized_pnl)}</div>
                      <div className={`text-xs ${tone(p.unrealized_pnl, 'text-green-400/80', 'text-red-400/80', 'text-slate-400')}`}>{fmtPct(p.unrealized_pnl_pct)}</div>
                    </div>
                  </div>
                  {p.belief && <p className="mt-2 text-sm text-slate-300 italic truncate">“{p.belief}”</p>}
                  <div className="mt-1"><SpyLine v={p.vs_spy} /></div>
                  <PositionEarlyRead p={p} />
                  <SplitLine p={p} />
                  <DividendLine p={p} />
                  <div className="mt-3 flex items-center justify-between">
                    <span className="text-xs text-slate-500">{p.position_type === 'short' ? `Buying back costs ${usd(p.market_value)}` : `Worth ${usd(p.market_value)}`}</span>
                    {confirm !== p.position_id && adding !== p.position_id && (
                      <span className="flex gap-2">
                        {p.position_type === 'long' && (
                          <button onClick={() => setAdding(p.position_id)} disabled={!p.position_id} className="rounded-xl px-3 py-2 text-xs font-semibold bg-slate-800 border border-slate-700 hover:border-blue-400">Buy more</button>
                        )}
                        {sellQueued.has(p.ticker)
                          ? <span className="rounded-xl px-3 py-2 text-xs font-semibold bg-amber-400/10 border border-amber-300/30 text-amber-100">Sale queued</span>
                          : <button onClick={() => setConfirm(p.position_id)} disabled={!p.position_id} className="rounded-xl px-3 py-2 text-xs font-semibold bg-slate-800 border border-slate-700 hover:border-red-400">{p.position_type === 'short' ? 'Buy back' : 'Sell'}</button>}
                      </span>
                    )}
                  </div>
                  {adding === p.position_id && (
                    <BuySheet p={p} account={a} closedMarket={Boolean(mkt && !mkt.is_open)} busy={closing === p.position_id}
                      onKeep={() => setAdding(null)} onBuy={(d) => buyMore(p, d)} />
                  )}
                  {confirm === p.position_id && (
                    <SellSheet p={p} closedMarket={Boolean(mkt && !mkt.is_open)} busy={closing === p.position_id}
                      onKeep={() => setConfirm(null)} onSell={(how) => sell(p, how)} />
                  )}
                </Card>
              </motion.div>
            );
          })}
        </AnimatePresence>
      </div>

      {opts.length > 0 && <div className="mt-6 text-xs text-slate-400 font-semibold">Your options trades</div>}
      {bookGreeks(opts) && <p className="mt-1 text-[11px] leading-snug text-slate-400">{bookGreeksText(bookGreeks(opts))} Each trade's Greeks are under it.</p>}
      <div className="mt-2 space-y-3">
        {opts.map((o) => {
          return (
            <Card key={o.position_id}>
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
                    <span className="text-xl font-extrabold">{o.ticker}</span>
                    <span className="max-w-full truncate whitespace-nowrap text-[10px] font-bold uppercase rounded-full px-2 py-0.5 bg-blue-500/15 text-blue-200">{o.structure}</span>
                    {o.settling && <span className="text-[10px] font-bold uppercase rounded-full px-2 py-0.5 bg-amber-500/15 text-amber-200">Settling</span>}
                  </div>
                  {legsText(o.legs) && <div className="text-xs text-slate-300 mt-0.5">{legsText(o.legs)}</div>}
                  <div className="text-xs text-slate-400">{o.contracts} contract{o.contracts > 1 ? 's' : ''} · expires {new Date(o.expiration + 'T12:00:00').toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' })} · stock {usd(o.spot, 2)}</div>
                </div>
                <div className="text-right shrink-0">
                  <div className={`text-lg font-extrabold ${o.settling ? 'text-slate-300' : tone(o.pnl, 'text-green-300', 'text-red-300', 'text-slate-300')}`}>{o.settling ? '≈ ' : ''}{signed(o.pnl)}</div>
                  <div className={`text-xs ${o.settling ? 'text-slate-400' : tone(o.pnl, 'text-green-400/80', 'text-red-400/80', 'text-slate-400')}`}>{fmtPct(o.pnl_pct)}{o.settling ? ' est.' : ''}</div>
                </div>
              </div>
              {o.belief && <p className="mt-2 text-sm text-slate-300 italic truncate">“{o.belief}”</p>}
              <OptionSplitLine o={o} />
              <div className="mt-1"><SpyLine v={o.vs_spy} ticker={o.ticker} /></div>
              {!o.settling && o.floored_puts?.length > 0 && (
                <p className="mt-2 text-[11px] text-slate-400">{o.floored_puts.map((f) => `The $${f.strike.toLocaleString(undefined, { maximumFractionDigits: 2 })} put ${f.action === 'Buy' ? 'you own' : "you're short"}`).join(' and the ')} {o.floored_puts.length > 1 ? 'are' : 'is'} priced at what exercising {o.floored_puts.length > 1 ? 'them' : 'it'} pays today ({o.floored_puts.map((f) => `${usd(f.exercise_value, 2)} a share`).join(', ')}: strike minus {o.ticker}'s price). Black-Scholes would put {o.floored_puts.length > 1 ? 'them' : 'it'} a little below that, but a listed put can be exercised any day, so it's worth at least this.{o.floored_puts.some((f) => f.action !== 'Buy') ? ' A short put this deep in the money can be assigned early.' : ''}</p>
              )}
              {!o.settling && <OpenOdds o={o} />}
              {!o.settling && <OpenExplain o={o} />}
              {!o.settling && <OpenGreeks o={o} />}
              {!o.settling && <OpenScenarios o={o} />}
              {!o.settling && marksText(o.marks, o.pricing_vol) && <p className="mt-2 text-[11px] text-slate-400">{marksText(o.marks, o.pricing_vol)}</p>}
              {(o.divs_ahead?.length > 0 || Math.abs(Number(o.stock_dividends) || 0) >= 0.005) && (
                <p className="mt-1 text-[11px] text-slate-400">
                  {o.divs_ahead?.length > 0 && `Option prices allow for ${divWords([{ instrument: 'option', divs: o.divs_ahead }])}: ${o.ticker} usually drops by the dividend on the ex-date. `}
                  {Math.abs(Number(o.stock_dividends) || 0) >= 0.005 && `Includes ${signed(o.stock_dividends)} in dividends on the trade's shares.`}
                </p>
              )}
              {o.settling ? (
                <p className="mt-3 text-xs text-slate-400">Expired. It settles at {o.ticker}'s official close on {new Date(o.expiration + 'T12:00:00').toLocaleDateString(undefined, { month: 'short', day: 'numeric' })}, not at a later price; the cash comes back here once that close is in (usually the next morning). Until then it's shown at the latest price, about {usd(o.value)}.</p>
              ) : (
              <div className="mt-3 flex items-center justify-between">
                <span className="text-xs text-slate-500">Worth about {usd(o.value)} (estimated)</span>
                {confirm === o.position_id ? (
                  <span className="flex gap-2">
                    <button onClick={() => setConfirm(null)} className="rounded-xl px-3 py-2 text-xs font-semibold bg-slate-800 border border-slate-700">Keep</button>
                    <button onClick={() => closeOpt(o)} disabled={closing === o.position_id} className="rounded-xl px-3 py-2 text-xs font-bold bg-red-600 hover:bg-red-500 disabled:opacity-60">
                      {closing === o.position_id ? 'Closing…' : `Close for about ${usd(o.value)}`}
                    </button>
                  </span>
                ) : (
                  <button onClick={() => setConfirm(o.position_id)} className="rounded-xl px-3 py-2 text-xs font-semibold bg-slate-800 border border-slate-700 hover:border-red-400">Close</button>
                )}
              </div>
              )}
              {!o.settling && confirm === o.position_id && <ExitQuote id={o.position_id} />}
            </Card>
          );
        })}
      </div>

      <RiskCard r={s.data?.risk} />

      {closedTrades.length > 0 && (
        <>
          <div className="mt-6 flex items-baseline justify-between gap-3">
            <span className="text-xs text-slate-400 font-semibold">Closed trades</span>
            {closedKnown.length > 0 && (
              <span className="text-xs text-slate-400">
                Locked in: <b className={realized >= 0 ? 'text-green-300' : 'text-red-300'}>{signed(realized, 0)}</b> on {closedKnown.length} trade{closedKnown.length === 1 ? '' : 's'}
              </span>
            )}
          </div>
          <AfterSaleCard a={s.data?.after_sale} />
          <div className="mt-2 space-y-2">
            {closedShown.map((t) => <ClosedRow key={`${t.kind}-${t.id}`} t={t} />)}
          </div>
          {closedTrades.length > 5 && (
            <button onClick={() => setAllClosed((v) => !v)} className="mt-2 w-full rounded-xl border border-slate-700 py-2 text-xs font-semibold text-slate-300 hover:border-slate-500">
              {allClosed ? 'Show fewer' : `Show all ${closedTrades.length}`}
            </button>
          )}
          <p className="mt-2 text-[11px] text-slate-500">Already counted in your account value above. Options closed early are estimates; expired ones settled at the stock's official close on expiration day.</p>
        </>
      )}

      <button onClick={() => navigate('/close-call')} className="mt-6 w-full flex items-center justify-between border-y border-slate-800 py-3.5 text-left group">
        <span><span className="block font-medium">Close Call</span><span className="block text-sm text-slate-500">Yes or no: will it close above the line?</span></span>
        <span className="text-slate-600 group-hover:text-slate-300" aria-hidden>→</span>
      </button>

      <p className="mt-5 text-[11px] text-slate-500">Practice account. No real money moves. Prices may be delayed; options prices are estimates.</p>

      <AnimatePresence>
        {toast && (
          <motion.div initial={{ y: 30, opacity: 0 }} animate={{ y: 0, opacity: 1 }} exit={{ y: 30, opacity: 0 }}
            className="fixed left-1/2 -translate-x-1/2 bottom-24 z-[70] rounded-2xl bg-slate-800 border border-slate-600 px-4 py-3 text-sm font-semibold shadow-2xl" role="status">
            {toast}
          </motion.div>
        )}
      </AnimatePresence>
    </Page>
  );
}
