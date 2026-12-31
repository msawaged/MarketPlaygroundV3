// "3 ways to trade it": every pick the v4 engine returns, each with its real
// trade, numbers, interactive profit/loss chart and investment sizing.
import React, { useMemo, useState } from 'react';
import { Landmark, Factory, Globe2, Scale, ThumbsUp, ThumbsDown } from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';
import PayoffChart from './PayoffChart';
import { useNavigate } from 'react-router-dom';
import { buildModel, sizePosition, scenarios, summarize, money, plainEnglish, niceDate, divWords } from '../../lib/payoff';
import { sendFeedback, paperTrade, paperTradeOptions } from '../../lib/api';
import SizeInput, { useBook } from '../ui/SizeInput';
import { toDollars, buyPlan, contractsFor, overCash, weightTxt, optionTicket, contractPicks, fillNote } from '../../lib/sizing';
import Term from '../ui/Term';
import ReplayPanel from './ReplayPanel';
import { shareCard } from '../../lib/shareCard';
import { useBroker } from '../../lib/broker';
import RealMoneySheet from './RealMoneySheet';
import PriceCheck from './PriceCheck';
import StrategyGuide from './StrategyGuide';
import { shortName } from '../../lib/text';
import { whyFirstText } from '../../lib/whyFirst';
import { expiryNote } from '../../lib/prefs';
import { publicOrigin, publicHost } from '../../lib/native';
import { volTitle, volTiles, volMoveLine, volCompare, volStance, grossVega, VOL_NOTE } from '../../lib/volContext';
import { trendAgeWords } from '../../lib/trendAge';

const PLAIN = {
  'Buy Stock': 'Own the shares. You gain if the price rises; your risk is what you put in.',
  'Long Call': 'Buy the right to purchase shares at a set price. Big upside if it rises fast; you can lose the whole cost.',
  'Bull Call Spread': 'Buy a call and sell a higher one. Gains if it rises, with both the gain and the loss capped.',
  'Long Put': 'Buy the right to sell shares at a set price. Gains if it falls; you can lose the whole cost.',
  'Bear Put Spread': 'Buy a put and sell a lower one. Gains if it falls, with both the gain and the loss capped.',
  'Iron Condor': 'Collect a credit by betting the price stays in a range. Small capped gain, larger capped loss.',
  'Long Straddle': 'Buy a call and a put at the same price. You win if it makes a big move either way; you lose if it barely moves.',
  'Long Strangle': 'Buy a call above and a put below today\'s price. Cheaper than a straddle, but it needs an even bigger move either way.',
  'Sell / Avoid': 'A way to act on the belief without a trade: avoid owning it, or trim if you already do.',
};

const AMOUNTS = [500, 1000, 2500, 5000];
const MAX_AMOUNT = 100000; // the practice account starts with $100,000
const PCTS = [1, 2.5, 5, 10]; // % of account (total value): position sizes a desk would actually use
const TERM_FOR = { 'Per contract': 'contract', 'Max gain': 'max gain', Breakeven: 'breakeven' };

function DirectionBadge({ direction }) {
  const bull = direction === 'bullish';
  if (direction === 'volatile') {
    return (
      <span className="text-xs font-bold px-2 py-0.5 rounded-full bg-violet-500/15 text-violet-300">
        <Term k="big move">Big move</Term>
      </span>
    );
  }
  return (
    <span className={`text-xs font-bold px-2 py-0.5 rounded-full ${bull ? 'bg-green-500/15 text-green-400' : 'bg-red-500/15 text-red-400'}`}>
      <Term k={bull ? 'bullish' : 'bearish'}>{bull ? 'Bullish' : 'Bearish'}</Term>
    </span>
  );
}

const TONE = {
  neutral: 'text-slate-200',
  good: 'text-green-300',
  bad: 'text-red-300',
  warn: 'text-amber-200',
};
const DOT = { neutral: 'bg-slate-400', good: 'bg-green-400', bad: 'bg-red-400', warn: 'bg-amber-300' };

const RISK_NEXT = {
  conservative: { bolder: 'moderate' },
  moderate: { safer: 'conservative', bolder: 'aggressive' },
  aggressive: { safer: 'moderate' },
};

function Stat({ label, value, tone, sub }) {
  const color = tone === 'good' ? 'text-green-400' : tone === 'bad' ? 'text-red-400' : tone === 'warn' ? 'text-amber-300' : 'text-white';
  return (
    <div className="bg-slate-800/70 rounded-lg px-3 py-2 min-w-0">
      <div className="text-[11px] text-slate-400">{TERM_FOR[label] ? <Term k={TERM_FOR[label]}>{label}</Term> : label}</div>
      {Array.isArray(value)
        // Two breakevens (straddle, strangle, condor...) stack instead of one being cut off ("$164.04...") at 375px
        ? value.map((v) => <div key={v} className={`text-sm font-bold leading-snug whitespace-nowrap ${color}`}>{v}</div>)
        : <div className={`text-sm font-bold truncate ${color}`}>{value}</div>}
      {sub && <div className="text-[11px] text-slate-500 truncate">{sub}</div>}
    </div>
  );
}

const PANEL = [['economist', Landmark, 'Economist'], ['industry', Factory, 'Industry analyst'], ['geopolitics', Globe2, 'Geopolitics'], ['skeptic', Scale, 'Skeptic']];

function Panel({ panel }) {
  const [open, setOpen] = useState(false);
  if (!panel || !PANEL.some(([k]) => panel[k])) return null;
  return (
    <div className="mt-3 rounded-xl border border-slate-700/80 bg-slate-950/50">
      <button onClick={() => setOpen((o) => !o)} aria-expanded={open} className="w-full flex items-center justify-between px-3 py-2 text-left">
        <span className="text-xs font-bold text-slate-200">The expert panel weighed in</span>
        <span className="text-xs text-blue-300">{open ? 'Hide' : 'See what they said'}</span>
      </button>
      {open && (
        <ul className="px-3 pb-3 space-y-2">
          {PANEL.filter(([k]) => panel[k]).map(([k, Icon, label]) => (
            <li key={k} className="text-sm leading-snug"><span className="font-semibold text-slate-100"><Icon className="inline w-3.5 h-3.5 -mt-0.5 mr-1 text-slate-400" aria-hidden />{label}: </span><span className="text-slate-300">{panel[k]}</span></li>
          ))}
          <li className="text-[11px] text-slate-500">How top economists, analysts and strategists reason, applied to your belief by AI. Not quotes from real people.</li>
        </ul>
      )}
    </div>
  );
}

const FAMILY_SHARES = new Set(['Buy Stock', 'Sell / Avoid']);
const kindLabel = (s) => (s === 'Buy Stock' ? 'Shares' : s === 'Sell / Avoid' ? 'Stay out' : 'Options');

// Where the stock actually traded over ~6 months (volume profile from daily bars): the most-traded price and the
// range holding 70% of the volume. Above that range = buyers accepted higher prices; below = sellers in control.
function KeyLevels({ lv }) {
  const where = lv.close > lv.vah ? { t: 'Trading above its usual range', c: 'text-green-300' }
    : lv.close < lv.val ? { t: 'Trading below its usual range', c: 'text-red-300' }
    : { t: 'Inside its usual range', c: 'text-slate-300' };
  const lo = Math.min(lv.val, lv.close) * 0.98, hi = Math.max(lv.vah, lv.close) * 1.02;
  const x = (v) => `${Math.max(0, Math.min(100, ((v - lo) / (hi - lo)) * 100))}%`;
  return (
    <div className="rounded-xl border border-slate-700/70 bg-slate-950/40 p-3">
      <div className="flex items-center justify-between">
        <div className="text-[11px] text-slate-400 font-semibold">Key price levels</div>
        <div className={`text-[11px] font-semibold ${where.c}`}>{where.t}</div>
      </div>
      <div className="relative mt-3 h-2 rounded-full bg-slate-800">
        <div className="absolute h-2 rounded-full bg-blue-500/30" style={{ left: x(lv.val), width: `calc(${x(lv.vah)} - ${x(lv.val)})` }} />
        <div className="absolute -top-1 h-4 w-0.5 bg-amber-300" style={{ left: x(lv.poc) }} title="Most-traded price" />
        <div className="absolute -top-1.5 h-5 w-1.5 -ml-[3px] rounded-full bg-white" style={{ left: x(lv.close) }} title="Price now" />
      </div>
      <div className="mt-2 grid grid-cols-3 text-[11px] text-slate-400">
        <span>Range low<br /><b className="text-slate-200">${lv.val.toFixed(2)}</b></span>
        <span className="text-center">Most traded<br /><b className="text-amber-200">${lv.poc.toFixed(2)}</b></span>
        <span className="text-right">Range high<br /><b className="text-slate-200">${lv.vah.toFixed(2)}</b></span>
      </div>
      <p className="mt-2 text-[11px] text-slate-500">Over the last ~6 months, 70% of the shares traded changed hands between the range low and high (not its 6-month low and high){lv.rvol >= 1.5 ? `; volume lately is ${lv.rvol.toFixed(1)}x normal` : ''}. Traders watch these levels; they aren't a forecast.</p>
    </div>
  );
}

// MuLine: MuLabs' trend line, drawn against the price. One label, one chart, one plain sentence.
function MuLine({ t, direction }) {
  const c = t.chart || {};
  const all = [...(c.close || []), ...(c.line || [])].filter((v) => v != null);
  if (all.length < 10) return null;
  const W = 300, H = 72, lo = Math.min(...all), hi = Math.max(...all), n = c.close.length;
  const path = (arr, from = 0) => arr.map((v, i) => `${i ? 'L' : 'M'}${(((i + from) / (n - 1)) * W).toFixed(1)},${(H - 4 - ((v - lo) / (hi - lo || 1)) * (H - 8)).toFixed(1)}`).join('');
  // the line coloured by its own direction each day: green while rising, red while falling
  const segments = ({ line, dir }) => {
    const out = [];
    line.forEach((v, i) => {
      const d = dir ? dir[i] : t.dir;
      const last = out[out.length - 1];
      if (last && last.d === d) last.pts.push(v);
      else out.push({ d, from: last ? i - 1 : i, pts: last ? [line[i - 1], v] : [v] });
    });
    return out;
  };
  const up = t.dir > 0;
  const { badge: days, note: ageNote } = trendAgeWords(t);
  const call = direction === 'bullish' ? 1 : direction === 'bearish' ? -1 : 0;
  let say = call ? (call === t.dir ? `Trending ${up ? 'up' : 'down'}, the same way as this call.`
    : `Heads-up: trending ${up ? 'up' : 'down'}, against this call.`) : `Trending ${up ? 'up' : 'down'}.`;
  // a turn a day or three old says little yet: the chart can show a long move the other way right before it
  if (ageNote) say += ` ${ageNote}`;
  if (t.flips >= 6) say += ' It has been choppy lately, so give it less weight.';
  else if (t.sma_dir !== t.dir) say += ' A plain 20-day average hasn\'t caught the turn yet.';
  return (
    <div className="rounded-xl border border-slate-700/70 bg-slate-950/40 p-3">
      <div className="flex items-center justify-between">
        <div className="text-[11px] text-slate-400 font-semibold"><Term k="muline">MuLine</Term></div>
        <div className={`rounded-full px-2 py-0.5 text-[11px] font-bold ${up ? 'bg-green-500/15 text-green-300' : 'bg-red-500/15 text-red-300'}`}>
          {up ? '▲ Uptrend' : '▼ Downtrend'} · {days}
        </div>
      </div>
      <svg viewBox={`0 0 ${W} ${H}`} className="mt-2 w-full h-[72px]" preserveAspectRatio="none" role="img"
        aria-label={`Price and MuLine over the last ${n} trading days`}>
        <path d={path(c.close)} fill="none" stroke="#65686f" strokeWidth="1" vectorEffect="non-scaling-stroke" />
        {segments(c).map((sg, i) => (
          <path key={i} d={path(sg.pts, sg.from)} fill="none" stroke={sg.d > 0 ? '#15803d' : sg.d < 0 ? '#d92d20' : '#4a4b50'}
            strokeWidth="2.4" strokeLinecap="round" vectorEffect="non-scaling-stroke" />
        ))}
      </svg>
      <p className="mt-1.5 text-[12px] text-slate-300">{say}</p>
    </div>
  );
}

export default function StrategyCard({ data, belief, riskProfile = 'moderate', onRerun, onRefine, prefs, onTune }) {
  const navigate = useNavigate();
  const [shared, setShared] = useState(null);
  const [replay, setReplay] = useState(null);
  const broker = useBroker();
  const [realOpen, setRealOpen] = useState(false);
  const picks = (data.picks || []).filter((p) => p.shown).slice(0, 3);
  const [idx, setIdx] = useState(0);
  const budget = Number(data.prefs?.budget_usd || prefs?.budget_usd || 0);
  // Size like a desk: type dollars or a % of the whole account (cash plus holdings). Quick picks under the box.
  const book = useBook();
  const acct = book && !book.error ? book : null;
  const [sizeMode, setSizeMode] = useState('usd');
  const [sizeRaw, setSizeRaw] = useState(String(budget || 1000));
  const amount = Math.round(Math.min(toDollars(sizeMode, sizeRaw, acct?.value || 0), MAX_AMOUNT) * 100) / 100;
  const switchSize = (m) => {
    if (m === sizeMode) return;
    // keep the same money when switching: $2,500 of a $100,000 account <-> 2.5%
    if (acct?.value > 0 && amount > 0) setSizeRaw(m === 'pct' ? String(Math.round((amount / acct.value) * 10000) / 100) : String(Math.round(amount)));
    else setSizeRaw('');
    setSizeMode(m);
  };
  const [optMode, setOptMode] = useState('usd');
  // the budget typed before asking ("Fits your $1,000") starts in the Spend box, so the box and the count agree
  const [optRaw, setOptRaw] = useState(budget ? String(budget) : '');
  const [status, setStatus] = useState({}); // pick_id -> 'up' | 'down' | 'traded' | 'tracking' | 'error:...'
  const [busy, setBusy] = useState(false);
  const [useAlt, setUseAlt] = useState({}); // pick_id -> true when showing the other version
  const basePick = picks[idx];
  // only on the first card: the ranker's reason applies to the #1 it ordered (engine.why_first)
  const why1 = idx === 0 && basePick ? whyFirstText(basePick.why_first, basePick.ticker) : null;
  const pick = basePick && useAlt[basePick.pick_id] && basePick.alt
    ? { ...basePick, structure: basePick.alt.structure, trade: basePick.alt.trade, structure_reason: '' }
    : basePick;
  const interp = data.interpretation || {};

  const model = useMemo(() => (pick ? buildModel(pick.trade, pick.price) : null), [pick]);
  // Options are bought in whole contracts, so they're sized by a contract count; shares by dollars.
  const [contractsBy, setContractsBy] = useState({});
  const ckey = pick ? `${pick.pick_id}:${pick.structure}` : '';
  // with a budget, start at as many whole contracts as it buys (at least 1). contractsFor allows for float error:
  // ($4.15 - $1.65) x 100 is $250.00000000000006, and a bare floor read $1,000 as 3 contracts beside "Fits: 4".
  const fitN = budget && model?.capitalPerUnit ? Math.max(1, contractsFor(budget, model.capitalPerUnit)) : 1;
  const contracts = contractsBy[ckey] || fitN;
  const setContracts = (n) => setContractsBy((c) => ({ ...c, [ckey]: Math.max(1, Math.min(1000, n)) }));
  const optAmount = model?.kind === 'options' ? contracts * model.capitalPerUnit : amount;
  const optBudget = toDollars(optMode, optRaw, acct?.value || 0);
  const optFit = contractsFor(optBudget, model?.capitalPerUnit || 0);
  const onOptRaw = (v) => {
    setOptRaw(v);
    const usd = toDollars(optMode, v, acct?.value || 0);
    const n = contractsFor(usd, model?.capitalPerUnit || 0);
    // an amount too small for one contract drops the count to the minimum, 1: left alone, "$200" kept showing the
    // 3 contracts ($1,797) of the "$2,000" typed before, beside "One contract needs $599, more than $200"
    if (n >= 1) setContracts(n);
    else if (usd > 0) setContracts(1);
  };
  // keep the same money when switching ($1,500 of a $100,000 account <-> 1.5%), like the shares box; the % gets as
  // many decimals as it needs to still fit the same number of contracts
  const onOptMode = (m) => {
    if (m === optMode) return;
    const v = acct?.value || 0;
    let next = '';
    if (v > 0 && optBudget > 0) {
      if (m === 'usd') next = String(Math.round(optBudget * 100) / 100);
      else {
        for (const d of [2, 3, 4]) {
          const f = 10 ** d;
          next = String(Math.round((optBudget / v) * 100 * f) / f);
          if (contractsFor(toDollars('pct', next, v), model?.capitalPerUnit || 0) === optFit) break;
        }
      }
    }
    setOptMode(m);
    setOptRaw(next);
  };
  const plan = buyPlan(amount, Number(pick?.price) || 0, { accountValue: acct?.value || 0, cash: acct ? acct.cash : null, held: acct?.held?.[pick?.ticker] || 0 });
  const pctTxt = weightTxt;
  const sizing = useMemo(() => (model ? sizePosition(model, optAmount) : null), [model, optAmount]);
  const sum = useMemo(() => (model ? summarize(model) : null), [model]);
  const tk = optionTicket(contracts, model?.capitalPerUnit || 0, sum?.maxLoss || 0, acct?.value || 0);
  // A credit trade (bear call spread, bull put spread, cash-secured put, iron condor) pays you at the open; the money
  // per contract is set aside as its most it can lose, not spent. "Per contract $1,965" and "fits 2 contracts
  // ($3,930), leaving $1,070 unspent" beside "You collect about $1,570" read as a price paid.
  const setAside = !!(model?.kind === 'options' && !model.stockShares && model.netPremium < 0);
  const scen = useMemo(() => (model ? scenarios(model, optAmount) : []), [model, optAmount]);
  const plain = useMemo(
    () => (model && sum ? plainEnglish(model, sum, sizing?.units || 1, pick?.ticker, optAmount) : []),
    [model, sum, sizing, pick, optAmount]
  );

  if (!pick) return null;
  const isOptions = model?.kind === 'options';
  const avoid = model?.kind === 'avoid';
  const legs = pick.trade?.trade_legs || [];
  // counted from the card's own date, so it matches "N days to go" in the odds panel
  // with "AI decides" (no time chosen) the expiry follows the AI's reading of the belief, so explain that one instead
  const lateExpiry = data.prefs?.horizon_days
    ? expiryNote(data.prefs.horizon_days, pick.entry_date, pick.trade?.expiration)
    : expiryNote(data.interpretation?.horizon_days, pick.entry_date, pick.trade?.expiration, { read: true });
  // Real money handles single listed calls/puts only (no spreads yet): one "Buy" option leg with a date.
  const realLeg = legs.length === 1 && legs[0].option_type && String(legs[0].action).toLowerCase() === 'buy' && legs[0].expiration && legs[0].strike_price
    ? legs[0] : null;
  const skey = `${pick.pick_id}${useAlt[pick.pick_id] && basePick.alt ? ':alt' : ''}`;
  const st = status[skey];
  const track = pick.track_record;
  const fit = Math.max(0, Math.min(100, Math.round((pick.claude_score ?? pick.score ?? 0.5) * 100)));

  const feedback = (kind) => {
    setStatus((s) => ({ ...s, [skey]: kind }));
    sendFeedback(data.belief_id, kind, pick.pick_id);
  };

  const share = async () => {
    const url = `${publicOrigin()}/chat?b=${encodeURIComponent(belief || '')}`;
    const pctTxt = (v) => `${v >= 0 ? '+' : ''}${(v * 100).toFixed(1)}%`;
    const card = replay ? {
      kicker: 'If I\u2019d believed this a year ago', belief,
      headline: `My picks ${pctTxt(replay.basket_return)} vs S&P 500 ${pctTxt(replay.spy_return)}`,
      good: replay.belief_right,
      picks: replay.picks.map((p) => ({ ticker: p.ticker, label: 'past 12 months', value: pctTxt(p.return), good: p.right })),
      url: publicHost(),
    } : {
      kicker: 'My belief', belief, headline: `${picks.length} ways to trade it`,
      picks: picks.map((p) => ({ ticker: p.ticker, label: p.structure, value: `${Math.round((p.claude_score ?? 0.5) * 100)}% fit`, good: null })),
      url: publicHost(),
    };
    setShared('making');
    try {
      const how = await shareCard(card, `My belief: "${belief}" ${url}`);
      setShared(how === 'downloaded' ? 'saved' : null);
      if (how === 'downloaded') setTimeout(() => setShared(null), 2500);
    } catch {
      try { await navigator.clipboard.writeText(url); setShared('copied'); setTimeout(() => setShared(null), 2500); } catch { setShared(null); }
    }
  };
  const next = RISK_NEXT[riskProfile] || RISK_NEXT.moderate;

  const doPaperTrade = async () => {
    if (avoid) {
      feedback('executed');
      setStatus((s) => ({ ...s, [skey]: 'tracking' }));
      return;
    }
    if (isOptions) {
      setBusy(true);
      try {
        const r = await paperTradeOptions({ ticker: pick.ticker, structure: pick.structure, trade_legs: legs, contracts, belief });
        if (r?.status === 'success') {
          sendFeedback(data.belief_id, 'executed', pick.pick_id);
          const note = fillNote(optAmount, r.set_aside);
          setStatus((s) => ({ ...s, [skey]: `opt:${r.message}${note ? ` ${note}` : ''}` }));
        } else {
          setStatus((s) => ({ ...s, [skey]: `error:${r?.message || 'The practice trade did not go through.'}` }));
        }
      } catch (e) {
        setStatus((s) => ({ ...s, [skey]: `error:${e.message}` }));
      } finally {
        setBusy(false);
      }
      return;
    }
    setBusy(true);
    try {
      const r = await paperTrade({
        ticker: pick.ticker, type: pick.trade.type, asset_class: 'equity',
        trade_legs: [{ action: 'Buy', ticker: pick.ticker }], investment_amount: amount,
      }, belief);
      if (r?.status === 'success' || r?.status === 'queued') {
        sendFeedback(data.belief_id, 'executed', pick.pick_id);
        setStatus((s) => ({ ...s, [skey]: r.status === 'queued' ? `queued:${r.message}` : 'traded' }));
      } else {
        setStatus((s) => ({ ...s, [skey]: `error:${r?.message || 'The paper trade did not go through.'}` }));
      }
    } catch (e) {
      setStatus((s) => ({ ...s, [skey]: `error:${e.message}` }));
    } finally {
      setBusy(false);
    }
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35 }}
      className="mt-3 rounded-2xl border border-slate-800 bg-slate-900 overflow-hidden"
    >
      {/* Belief, as the engine understood it */}
      <div className="p-4 border-b border-slate-800">
        <div className="text-xs text-slate-500">
          {picks.length} way{picks.length > 1 ? 's' : ''} to trade it
        </div>
        {interp.summary && <p className="mt-1 text-white text-[17px] font-semibold leading-snug">{interp.summary}</p>}
        {interp.causal_chain && <p className="mt-1 text-sm text-slate-400 leading-relaxed">{interp.causal_chain}</p>}
        {/* Picks only come as up / down / big-move (interpreter._sanitize), so a range-bound view gets directional ideas.
            Say so, or "stay in a range" above a card marked Bullish reads as a contradiction. */}
        {interp.direction === 'neutral' && picks.some((p) => p.direction === 'bullish' || p.direction === 'bearish') && (
          <p className="mt-2 text-xs text-amber-100 bg-amber-400/10 border border-amber-300/30 rounded-xl px-3 py-2 leading-relaxed">
            We can't build a stay-in-a-range trade yet. Each idea below bets on a direction (marked on its card) and is graded that way, not on prices staying in a range.
          </p>
        )}
        <Panel panel={interp.panel} />
      </div>

      {(interp.clarify_question && onRefine) && (
        <div className="px-4 pt-3">
          <div className="rounded-2xl bg-amber-400/10 border border-amber-300/30 p-3">
            <div className="text-sm text-amber-100"><span className="font-bold">Quick question:</span> {interp.clarify_question}</div>
            <div className="mt-2 flex flex-wrap gap-2">
              {interp.clarify_options.map((o) => (
                <button key={o} onClick={() => onRefine(o)} className="rounded-full px-3 py-1.5 text-xs font-semibold bg-slate-900/80 border border-amber-300/40 text-amber-50 hover:border-amber-200">{o}</button>
              ))}
            </div>
            <div className="mt-1.5 text-[11px] text-amber-200/70">Or keep going: these picks are my best guess.</div>
          </div>
        </div>
      )}

      <div className="px-4 pt-3">
        <StrategyGuide current={data.prefs || prefs} onTune={onTune} />
      </div>


      {/* Pick tabs */}
      <div className="flex gap-2 p-3 overflow-x-auto" role="tablist" aria-label="Trade ideas">
        {picks.map((p, i) => (
          <button
            key={p.pick_id}
            role="tab"
            aria-selected={i === idx}
            onClick={() => setIdx(i)}
            className={`shrink-0 text-left rounded-xl px-3 py-2 border transition-colors ${
              i === idx ? 'bg-white border-white text-slate-950' : 'border-slate-700 text-slate-300 hover:border-slate-500'
            }`}
          >
            <div className="text-sm font-semibold">{p.ticker}</div>
            <div className={`text-[11px] ${i === idx ? 'text-slate-600' : 'text-slate-500'}`}>{kindLabel(useAlt[p.pick_id] && p.alt ? p.alt.structure : p.structure)}</div>
          </button>
        ))}
      </div>

      <AnimatePresence mode="wait">
        <motion.div
          key={pick.pick_id}
          initial={{ opacity: 0, x: 12 }}
          animate={{ opacity: 1, x: 0 }}
          exit={{ opacity: 0, x: -12 }}
          transition={{ duration: 0.2 }}
          className="px-4 pb-4 space-y-4"
        >
          {/* Pick header */}
          <div className="flex items-start justify-between gap-3">
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <span className="text-2xl font-semibold text-white">{pick.ticker}</span>
                <DirectionBadge direction={pick.direction} />
                {basePick.confidence && (
                  <span title="How far this idea's score stands out from the other ideas for your belief. In testing on past calls the AI never saw, its most confident #1 picks beat the belief's average idea by more than its least confident ones did. A guide, not a promise."
                    className={`text-[11px] font-bold rounded-full px-2 py-0.5 border ${basePick.confidence === 'high' ? 'bg-green-500/15 border-green-400/50 text-green-300' : basePick.confidence === 'medium' ? 'bg-blue-500/10 border-blue-400/40 text-blue-200' : 'bg-slate-700/40 border-slate-600 text-slate-300'}`}>
                    {basePick.confidence === 'high' ? 'High confidence' : basePick.confidence === 'medium' ? 'Medium confidence' : 'Low confidence'}
                  </span>
                )}
              </div>
              <div className="text-sm text-slate-400 truncate">{shortName(pick.name)}</div>
            </div>
            <div className="text-right shrink-0">
              <div className="text-xl font-semibold text-white tabular-nums">${Number(pick.price).toFixed(2)}</div>
              <div className="text-[11px] text-slate-500">last price</div>
            </div>
          </div>

          <p className="text-sm text-slate-300 leading-relaxed"><span className="text-slate-500">{why1 ? 'Why it fits your belief: ' : 'Why: '}</span>{pick.rationale}</p>

          {why1 && (
            <div className="text-sm text-slate-300 leading-relaxed -mt-2">
              <span className="text-slate-500">Why it's #1: </span>{why1.lead}
              <span className="block mt-1 text-xs text-slate-400">{why1.record}{' '}
                <button onClick={() => navigate('/brain')} className="underline text-slate-300">How it's tested</button></span>
            </div>
          )}

          <p className="text-sm text-slate-300 leading-relaxed -mt-2"><span className="text-slate-500"><Term k="fit">Fit with your belief</Term>: </span>{fit}%</p>

          {basePick.alt && (
            <div>
              
              <div className="grid grid-cols-2 gap-1 rounded-xl border border-slate-800 p-1" role="radiogroup" aria-label="Shares or options">
                {[basePick, { ...basePick, ...basePick.alt, _alt: true }].map((v) => {
                  const shares = FAMILY_SHARES.has(v.structure);
                  const on = !!useAlt[basePick.pick_id] === !!v._alt;
                  return (
                    <button key={v._alt ? 'alt' : 'main'} role="radio" aria-checked={on}
                      onClick={() => setUseAlt((u) => ({ ...u, [basePick.pick_id]: !!v._alt }))}
                      className={`rounded-lg py-2 text-sm font-semibold ${on ? 'bg-slate-800 text-white' : 'text-slate-400 hover:text-white'}`}>
                      {shares ? 'Shares' : 'Options'}
                      <span className={`block text-[11px] font-normal ${on ? 'text-slate-400' : 'text-slate-600'}`}>{shares ? (v.structure === 'Buy Stock' ? 'Simple: own it' : 'Stay out / sell') : v.structure}</span>
                    </button>
                  );
                })}
              </div>
            </div>
          )}

          {pick.structure === 'Sell / Avoid' && basePick.alt && !FAMILY_SHARES.has(useAlt[basePick.pick_id] ? basePick.structure : basePick.alt.structure) && (
            <button onClick={() => setUseAlt((u) => ({ ...u, [basePick.pick_id]: !u[basePick.pick_id] }))}
              className="w-full text-left rounded-xl border border-amber-300/40 bg-amber-400/10 px-3 py-2 text-xs text-amber-100">
              Buying shares only makes money if the price rises. To bet on {pick.direction === 'volatile' ? 'a big move either way' : 'a fall'}, <span className="font-bold underline">tap Options</span>.
            </button>
          )}

          {/* Strategy (plain shares skip it: "The deal" below already says it) */}
          {pick.structure !== 'Buy Stock' && <div className="rounded-xl border border-slate-800 p-3">
            <div className="flex items-center justify-between">
              <div className="font-bold text-white">
                {/spread/i.test(pick.structure) ? <Term k="spread">{pick.structure}</Term>
                  : /condor/i.test(pick.structure) ? <Term k="iron condor">{pick.structure}</Term>
                  : /straddle/i.test(pick.structure) ? <Term k="straddle">{pick.structure}</Term>
                  : /strangle/i.test(pick.structure) ? <Term k="strangle">{pick.structure}</Term>
                  : <Term k={pick.structure.toLowerCase()}>{pick.structure}</Term>}
              </div>
              {pick.trade?.expiration && <div className="text-xs text-slate-400"><Term k="expiration">Expires</Term> {niceDate(pick.trade.expiration)}</div>}
            </div>
            <p className="text-xs text-slate-400 mt-1 leading-relaxed">{PLAIN[pick.structure] || pick.trade?.plain || ''}</p>
            {pick.budget && !avoid && !useAlt[basePick.pick_id] && (
              <p className={`text-xs mt-1.5 font-semibold ${pick.budget.fits ? 'text-emerald-300' : 'text-amber-200'}`}>
                {pick.budget.fits
                  ? `Fits your $${Number(pick.budget.budget).toLocaleString()}${pick.budget.unit === 'contracts' ? `: ${pick.budget.units} contract${pick.budget.units === 1 ? '' : 's'}${setAside ? ', ' : ' for '}$${Number(pick.budget.cost).toLocaleString()}${setAside ? ' set aside' : ''}` : pick.budget.unit === 'shares' ? `: about ${Number(pick.budget.units).toFixed(2)} shares` : ''}${data.prefs?.horizon_days && !lateExpiry ? ` · ${({ 30: '1 month', 90: '3 months', 180: '6 months', 365: '1 year' })[data.prefs.horizon_days] || `${data.prefs.horizon_days} days`}` : ''}`
                  : /^(Protective Put|Collar)$/.test(pick.structure)
                    ? `With the 100 shares included, 1 contract costs more than your $${Number(pick.budget.budget).toLocaleString()}`
                    : `Doesn't fit $${Number(pick.budget.budget).toLocaleString()} even at 1 contract`}
              </p>
            )}
            {lateExpiry && <p className="text-xs text-slate-400 mt-1.5 leading-relaxed">{lateExpiry}</p>}
            {pick.structure_reason && pick.structure_reason !== 'rule' && !(avoid && /what you said matters most/.test(pick.structure_reason)) && (
              <p className="text-xs text-blue-200 mt-1.5 leading-relaxed"><span className="font-semibold">Why this strategy: </span>{pick.structure_reason}</p>
            )}
            {legs.length > 0 && (
              <ul className="mt-2 space-y-1">
                {legs.map((l, i) => (
                  <li key={i} className="flex justify-between gap-2 text-sm">
                    <span className="whitespace-nowrap"><span className={l.action === 'Sell' ? 'text-red-300' : 'text-green-300'}>{l.action}</span> <span className="text-white">{l.ticker}</span>{l.option_type ? <> <Term k={String(l.option_type).toLowerCase()}>{l.option_type}</Term></> : ''}</span>
                    {l.strike_price ? <span className="text-slate-300 text-right whitespace-nowrap">${Number.isInteger(Number(l.strike_price)) ? Number(l.strike_price) : Number(l.strike_price).toFixed(2)} <Term k="strike">strike</Term>{l.est_premium ? <span className="text-slate-500"> · ${Number(l.est_premium).toFixed(2)}</span> : ''}</span> : <span className="text-slate-500">{l.instrument === 'stock' ? 'shares' : ''}</span>}
                  </li>
                ))}
              </ul>
            )}
          </div>}

          {isOptions && <PriceCheck ticker={pick.ticker} legs={legs} pickId={pick.pick_id} trade={pick.trade} spot={pick.price} />}

          {plain.length > 0 && (
            <div className="rounded-xl border border-slate-800 p-3.5">
              <div className="text-xs text-slate-500 mb-2">The deal</div>
              <ul className="space-y-1.5">
                {plain.map((l, i) => (
                  <li key={i} className={`flex gap-2.5 text-sm leading-snug ${TONE[l.tone]}`}>
                    <span className={`mt-1.5 w-1.5 h-1.5 rounded-full shrink-0 ${DOT[l.tone]}`} aria-hidden />
                    <span>{l.text}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {!avoid && sum && (
            <>
              {isOptions && <div className="grid grid-cols-3 gap-2">
                <Stat label={setAside ? 'Set aside' : isOptions ? 'Per contract' : 'Price'} value={isOptions ? money(model.capitalPerUnit) : `$${Number(pick.price).toFixed(2)}`}
                  sub={setAside ? 'per contract' : null} />
                {/* Total for the contracts chosen, like "Best case" in The deal above (per contract alone read $662 beside
                    "Best case: +$1,324" on a 2-contract card); the per-contract figure stays underneath. */}
                <Stat label="Max gain" value={money(sum.maxProfit === Infinity ? Infinity : sum.maxProfit * contracts)} tone="good"
                  sub={contracts > 1 && sum.maxProfit !== Infinity ? `${money(sum.maxProfit)} each` : null} />
                <Stat label="Breakeven" value={sum.breakevens.length ? sum.breakevens.map((b) => `$${b.toFixed(2)}`) : '—'} tone="warn" />
              </div>}

              {isOptions ? (<>
              {/* Options: how many contracts */}
              <SizeInput title={setAside ? 'Set aside up to' : 'Spend'} mode={optMode} onMode={onOptMode} raw={optRaw} onRaw={onOptRaw}
                picks={contractPicks(model.capitalPerUnit, { accountValue: acct?.value || 0, cash: acct ? acct.cash : null, fallback: { usd: AMOUNTS, pct: PCTS } })}>
                {!optRaw ? 'Type dollars or a % of your account and we fit whole contracts to it, or set the count below.'
                  : optFit < 1 ? `One contract ${setAside ? 'sets aside' : 'needs'} ${money(model.capitalPerUnit)}, more than ${money(optBudget)}. The smallest trade is 1 contract.`
                  : setAside
                    ? `${money(optBudget)} covers ${optFit} contract${optFit > 1 ? 's' : ''}: ${money(optFit * model.capitalPerUnit)} set aside (the most ${optFit > 1 ? 'they' : 'it'} can lose), leaving ${money(optBudget - optFit * model.capitalPerUnit)} free.`
                    : `${money(optBudget)} fits ${optFit} contract${optFit > 1 ? 's' : ''} (${money(optFit * model.capitalPerUnit)}), leaving ${money(optBudget - optFit * model.capitalPerUnit)} unspent.`}
              </SizeInput>
              <div>
                <div className="text-xs text-slate-400 mb-1.5">How many contracts?</div>
                <div className="flex items-center gap-3">
                  <div className="flex items-center rounded-xl border border-slate-700 bg-slate-800">
                    <button onClick={() => setContracts(contracts - 1)} disabled={contracts <= 1} aria-label="One fewer contract"
                      className="w-11 h-11 text-xl font-bold text-slate-200 disabled:text-slate-600">−</button>
                    <span className="w-10 text-center text-lg font-extrabold tabular-nums" aria-live="polite">{contracts}</span>
                    <button onClick={() => setContracts(contracts + 1)} aria-label="One more contract"
                      className="w-11 h-11 text-xl font-bold text-slate-200">+</button>
                  </div>
                  <div className="min-w-0">
                    <div className="text-lg font-extrabold">{money(tk.total)} <span className="text-xs font-semibold text-slate-400">{setAside ? 'set aside' : 'total'}</span></div>
                    <div className="text-[11px] text-slate-400">{[tk.totalPct && `${tk.totalPct} of account`, contracts > 1 && `${money(model.capitalPerUnit)} each`].filter(Boolean).join(' · ')}</div>
                    <div className="text-[11px] text-slate-400">Worst case {money(tk.worst)}{tk.worstPct ? ` (${tk.worstPct})` : ''}</div>
                  </div>
                </div>
                {acct && overCash(contracts, model.capitalPerUnit, acct.cash) && (
                  <p className="text-[11px] text-amber-200 mt-1">That's more than your {money(acct.cash)} of spare practice cash. Use fewer contracts or sell something first.</p>
                )}
                {basePick.alt && (useAlt[basePick.pick_id] ? basePick.structure : basePick.alt.structure) === 'Buy Stock' && (
                  <button onClick={() => setUseAlt((u) => ({ ...u, [basePick.pick_id]: !u[basePick.pick_id] }))}
                    className="mt-2 text-xs font-semibold text-blue-300 hover:text-blue-200">Want to put in an exact dollar amount, not whole contracts? Use shares instead →</button>
                )}
              </div>

              </>) : (<>
              {/* Investment: dollars or % of account, typed first */}
              <div>
                <SizeInput title="Position size" mode={sizeMode} onMode={switchSize} raw={sizeRaw} onRaw={setSizeRaw}
                  picks={{ usd: AMOUNTS, pct: PCTS }}>
                  {!(amount >= 1) ? (sizeMode === 'pct' && !acct ? 'Loading your practice account…' : 'Type an amount.')
                    : <>
                      <b className="text-slate-200">{money(amount)}</b>{plan.shares > 0 ? ` buys ${plan.shares.toLocaleString('en-US', { maximumFractionDigits: 4 })} shares at $${Number(pick.price).toFixed(2)}` : ''}
                      {plan.weight != null && <> · <b className="text-slate-200">{pctTxt(plan.weight)}</b> of your {money(acct.value)} account</>}
                      {acct?.held?.[pick.ticker] > 0 && plan.weightAfter != null && <> · {pick.ticker} becomes {pctTxt(plan.weightAfter)} of it (you already own some)</>}
                      {plan.cashLeft != null && !plan.over && <> · {money(plan.cashLeft)} cash left</>}
                    </>}
                </SizeInput>
                {plan.over && <p className="text-[11px] text-amber-200 mt-1">That's more than your {money(acct.cash)} of spare practice cash. Size it down or sell something first.</p>}
                {/* The line above already gives the exact share count ("buys 26.3157 shares"); a second, rounded "26.32
                    shares" under it read as a different number. */}
                {sizing?.note && !(plan.shares > 0) && <p className="text-[11px] text-slate-500 mt-1.5">{sizing.note}</p>}
              </div>

              </>)}

              <PayoffChart
                key={skey}
                model={model}
                units={sizing?.units || 1}
                ticker={pick.ticker}
                sizeLabel={isOptions ? `${contracts} contract${contracts > 1 ? 's' : ''}` : `${money(amount)} of shares`}
              />

            </>
          )}

          {/* Actions */}
          <button
            onClick={doPaperTrade}
            disabled={busy || st === 'traded' || st === 'tracking' || st?.startsWith?.('queued:') || st?.startsWith?.('opt:') || (!isOptions && !avoid && (!(amount >= 1) || plan.over))}
            className="w-full rounded-xl py-3.5 font-semibold bg-blue-600 hover:bg-blue-500 text-white disabled:opacity-60"
          >
            {busy ? 'Placing…' : st === 'traded' || st?.startsWith?.('opt:') ? 'Paper traded' : st?.startsWith?.('queued:') ? 'Queued for the open' : st === 'tracking' ? 'Tracking' : avoid ? 'Track it' : 'Paper trade'}
          </button>
          <div className="flex items-center justify-between gap-1 text-sm -mt-1 -mx-2.5">
            <div className="flex">
              <button onClick={() => feedback('up')} aria-pressed={st === 'up'}
                aria-label="Good pick" title="Good pick"
                className={`rounded-lg px-2.5 py-1.5 ${st === 'up' ? 'text-green-400' : 'text-slate-400 hover:text-white'}`}><ThumbsUp className="w-4 h-4" aria-hidden /></button>
              <button onClick={() => feedback('down')} aria-pressed={st === 'down'}
                aria-label="Not for me" title="Not for me"
                className={`rounded-lg px-2.5 py-1.5 ${st === 'down' ? 'text-red-400' : 'text-slate-400 hover:text-white'}`}><ThumbsDown className="w-4 h-4" aria-hidden /></button>
            </div>
            <div className="flex">
              {onRerun && next.safer && <button onClick={() => onRerun(next.safer)} className="rounded-lg px-2.5 py-1.5 text-slate-400 hover:text-white">Safer</button>}
              {onRerun && next.bolder && <button onClick={() => onRerun(next.bolder)} className="rounded-lg px-2.5 py-1.5 text-slate-400 hover:text-white">Bolder</button>}
              <button onClick={share} className="rounded-lg px-2.5 py-1.5 text-slate-400 hover:text-white">
                {shared === 'making' ? 'Making…' : shared === 'saved' ? '✓ Saved' : shared === 'copied' ? '✓ Copied' : 'Share'}
              </button>
            </div>
          </div>
          {st === 'up' && <p className="text-xs text-green-400">Thanks. Your vote helps everyone get better picks.</p>}
          {st === 'down' && <p className="text-xs text-slate-400">Got it. We'll show picks like this less often.</p>}
          {st?.startsWith?.('queued:') && <p className="text-xs text-amber-200">{st.slice(7)} Find it under Portfolio.</p>}
          {st?.startsWith?.('opt:') && <p className="text-xs text-blue-300">{st.slice(4)} <button onClick={() => navigate('/portfolio')} className="underline font-semibold">See it in Portfolio →</button></p>}
          {st === 'traded' && <p className="text-xs text-blue-300">Added {money(amount)} of {pick.ticker} to your practice portfolio. No real money. <button onClick={() => navigate('/portfolio')} className="underline font-semibold">See it in Portfolio →</button></p>}
          {st === 'tracking' && (
            <p className="text-xs text-blue-300">
              We'll grade this idea against the market at 1 week, 1 month and 3 months. 
              <button onClick={() => navigate('/my')} className="underline font-semibold">See it in My beliefs →</button>
            </p>
          )}
          {st?.startsWith?.('error:') && <p className="text-xs text-red-400">{st.slice(6)}</p>}

          {broker?.enabled && broker?.connected && broker?.on && pick.structure === 'Buy Stock' && pick.direction === 'bullish' && (
            <button onClick={() => setRealOpen(true)} className="w-full rounded-lg py-3 text-sm font-bold border border-amber-300/50 bg-amber-400/10 text-amber-100 hover:border-amber-200">
              {broker.env === 'live' ? 'Invest real money in' : 'Buy in my Alpaca account (practice side):'} {pick.ticker}
            </button>
          )}
          {broker?.enabled && broker?.connected && broker?.on && broker?.options && realLeg && (
            <button onClick={() => setRealOpen(true)} className="w-full rounded-lg py-3 text-sm font-bold border border-amber-300/50 bg-amber-400/10 text-amber-100 hover:border-amber-200">
              {broker.env === 'live' ? 'Buy this option with real money' : 'Buy this option in my Alpaca account (practice side)'}
            </button>
          )}
          <RealMoneySheet open={realOpen} onClose={() => setRealOpen(false)} pick={pick} beliefId={data.belief_id} defaultAmount={amount} broker={broker} leg={realLeg} />

          {/* Everything a curious user may want, folded: track record, scenarios, price levels, trend, a year ago. Named group
              (group/more) so opening it doesn't flip the arrows of the closed folds inside (Greeks, early exercise). */}
          <details className="group/more border-t border-slate-800 pt-3">
            <summary className="cursor-pointer list-none flex items-center justify-between text-sm text-slate-400 hover:text-white">
              <span>More detail</span><span className="transition-transform group-open/more:rotate-180" aria-hidden>▾</span>
            </summary>
            <div className="mt-3 space-y-4">
            {track && track.n > 0 && (
              <p className="text-xs text-slate-400">
                <Term k="track record">Track record</Term>: past {pick.ticker} picks on this theme beat the S&amp;P 500 in {Math.round(track.hit * 100)}% of {track.n}
                (on average {track.mean >= 0 ? '+' : ''}{(track.mean * 100).toFixed(1)} pts vs the S&amp;P 500 after 3 months{pick.direction === 'bearish' ? ', a fall counting as a win' : ''}).
              </p>
            )}
              {!avoid && sum && (<>
              {/* Scenarios */}
              <div className="grid grid-cols-3 gap-2">
                {scen.map((s) => {
                  // Color from the dollars as shown: a result that rounds to $0 (shares if the stock is flat) is neither a gain nor a loss.
                  const r = Math.round(s.pnl);
                  const pc = s.cost > 0 ? Math.round((s.pnl / s.cost) * 100) : null;
                  const box = r > 0 ? 'bg-green-500/10 border-green-500/30' : r < 0 ? 'bg-red-500/10 border-red-500/30' : 'bg-slate-800/60 border-slate-600/50';
                  return (
                    <div key={s.label} className={`rounded-lg p-2 text-center border ${box}`}>
                      <div className="text-[11px] text-slate-400">{pick.ticker} {s.label.toLowerCase()}</div>
                      <div className={`text-base font-bold ${r > 0 ? 'text-green-400' : r < 0 ? 'text-red-400' : 'text-slate-300'}`}>{money(s.pnl, { sign: true })}</div>
                      {pc != null && <div className="text-[10px] text-slate-500">{pc > 0 ? '+' : ''}{pc === 0 ? 0 : pc}% of cost</div>}
                    </div>
                  );
                })}
              </div>
              <p className="text-[11px] text-slate-500 -mt-2">{isOptions ? `At expiration. ${volNote(pick.trade)} Estimates, before fees and bid/ask.` : 'Shares have no end date, so these hold on whatever day you sell, before fees and bid/ask.'}</p>
              </>)}
              {isOptions && pick.trade?.odds && <OddsPanel odds={pick.trade.odds} trade={pick.trade} />}
              {isOptions && pick.trade?.greeks && <GreeksPanel g={pick.trade.greeks} n={contracts} ticker={pick.ticker} vols={strikeVols(pick.trade)} divs={divWords(pick.trade.trade_legs)} />}
              {isOptions && pick.trade?.vol_context && <VolPanel vc={pick.trade.vol_context} vega={pick.trade.greeks?.vega} gross={grossVega(pick.trade, pick.trade.vol_context)} n={contracts} ticker={pick.ticker} today={pick.entry_date} />}
              {isOptions && pick.trade?.exercise?.length > 0 && (
                <details className="group rounded-lg border border-slate-700 bg-slate-800/40 px-3 py-2 -mt-1">
                  <summary className="cursor-pointer list-none flex items-center justify-between gap-2 text-xs font-semibold text-slate-200">
                    <span>{pick.trade.trade_legs?.some((l) => l.action !== 'Buy' && l.instrument !== 'stock') ? (pick.trade.dividends ? 'Early exercise, assignment, pin risk, dividends' : 'Early exercise, assignment and pin risk') : 'Early exercise and dividends'}</span>
                    <span className="text-slate-500 group-open:rotate-180 transition-transform" aria-hidden>▾</span>
                  </summary>
                  <ul className="mt-2 space-y-1.5">
                    {pick.trade.exercise.map((n) => <li key={n} className="text-[11px] leading-relaxed text-slate-300 flex gap-2"><span className="text-slate-500">•</span><span>{n}</span></li>)}
                  </ul>
                </details>
              )}
              {pick.levels && <KeyLevels lv={pick.levels} />}
              {pick.trend?.chart && <MuLine t={pick.trend} direction={pick.direction} />}
              <ReplayPanel picks={picks} onResult={setReplay} />
            </div>
          </details>
        </motion.div>
      </AnimatePresence>

      {(interp.wrong_if?.length > 0 || interp.exit_rule) && (
        <div className="mx-4 mb-4 rounded-xl border border-slate-800 p-3.5">
          <div className="text-[11px] text-slate-300 font-semibold">What would prove this wrong</div>
          {interp.wrong_if?.length > 0 && (
            <ul className="mt-2 space-y-1">
              {interp.wrong_if.map((w) => <li key={w} className="text-sm text-slate-200 flex gap-2"><span className="text-slate-500">•</span>{w}</li>)}
            </ul>
          )}
          {interp.exit_rule && <p className="mt-2 text-sm text-white"><span className="font-semibold text-blue-300">Exit plan: </span>{interp.exit_rule}</p>}
        </div>
      )}

      <div className="px-4 py-3 border-t border-slate-800 text-[11px] text-slate-600 leading-relaxed">
        For education, not investment advice. Prices are delayed; option prices are estimates. You can lose what you invest.
      </div>
    </motion.div>
  );
}

// The implied vol the card is priced at beside how much the stock has moved (backend strategy.vol_context).
function VolPanel({ vc, vega, gross, n, ticker, today }) {
  return (
    <details className="group rounded-lg border border-slate-700 bg-slate-800/40 px-3 py-2 -mt-1">
      <summary className="cursor-pointer list-none flex items-center justify-between gap-2 text-xs font-semibold text-slate-200">
        <span>Implied vs how it's moved <span className="font-normal text-slate-400">· {volTitle(vc)}</span></span>
        <span className="text-slate-500 group-open:rotate-180 transition-transform" aria-hidden>▾</span>
      </summary>
      <dl className={`mt-2 grid gap-2 ${vc.past20 ? 'grid-cols-3' : 'grid-cols-2'}`}>
        {volTiles(vc).map((x) => (
          <div key={x.k} className="rounded-md bg-slate-900/50 p-2 text-center">
            <dt className="text-[10px] text-slate-500">{x.k}</dt>
            <dd className="text-base font-bold tabular-nums text-slate-100">{x.v}</dd>
            <dd className="text-[10px] leading-snug text-slate-500">{x.s}</dd>
          </div>
        ))}
      </dl>
      <p className="text-[11px] leading-relaxed text-slate-300 mt-2">{volMoveLine(vc, ticker, today)} {volCompare(vc, ticker)}</p>
      <p className="text-[11px] leading-relaxed text-slate-300 mt-1.5">{volStance(vega, n, gross, ticker)}</p>
      <p className="text-[10.5px] leading-snug text-slate-500 mt-2">{VOL_NOTE}</p>
    </details>
  );
}

// Position Greeks today (backend strategy.position_greeks: Black-Scholes at the card's own vol and expiry), scaled to
// the chosen contract count. Plain words for each, so a beginner and a desk read the same numbers.
// Each option leg's own vol when the card was priced at each strike's listed implied vol (backend
// strategy.price_at_strike_vols, vol_source 'implied_strike'); null for one-vol cards.
function strikeVols(trade) {
  if (trade?.vol_source !== 'implied_strike') return null;
  const vs = (trade.trade_legs || []).filter((l) => l.instrument === 'option' && l.vol).map((l) => Math.round(l.vol * 100));
  return vs.length ? [Math.min(...vs), Math.max(...vs)] : null;
}

// Vols read from listed quotes are converted to allow for the dividends (backend strategy.vol_with_dividends): the
// quote feed's own implied vols leave them out, so pricing at those and also taking the dividends off would count
// them twice.
const DIV_VOL = ' Read allowing for the stock\'s dividends, which the quotes\' own figures leave out.';

function volNote(trade) {
  const r = strikeVols(trade);
  const dv = trade?.vol_for_divs ? DIV_VOL : '';
  if (r) {
    const span = r[0] === r[1] ? `${r[0]}%` : `${r[0]}% to ${r[1]}%`;
    return `Each strike priced at its own implied volatility from listed options (${span} a year), so the skew is in the price.${dv}`;
  }
  if (trade?.vol_source === 'implied') return `Priced at the market's at-the-money implied volatility${trade?.vol ? ` (${Math.round(trade.vol * 100)}% a year)` : ''}, one number for every strike.${dv}`;
  return `Priced at the stock's past volatility${trade?.vol ? ` (${Math.round(trade.vol * 100)}% a year)` : ''}, since no implied volatility from listed options was available when the card was built.`;
}

// Risk-neutral chances at expiration (backend strategy.expiry_odds), read from the same vols the card's prices use.
// What option prices imply, not a forecast: said on the card, with what that leans toward and what it leaves out.
function OddsPanel({ odds, trade }) {
  const pc = (v) => (v < 1 && v > 0 ? '<1%' : v > 99 && v < 100 ? '>99%' : `${Math.round(v)}%`);
  const tiles = [
    { k: 'Ends with a gain', v: odds.gain, t: 'text-green-300' },
    odds.full_gain != null && odds.full_gain > 0 && { k: 'Reaches its max gain', v: odds.full_gain, t: 'text-green-300' },
    odds.full_loss > 0 && { k: 'Hits its max loss', v: odds.full_loss, t: 'text-red-300' },
  ].filter(Boolean);
  const src = trade?.vol_source === 'implied_strike' ? "each strike's own implied volatility from listed options (skew included)"
    : trade?.vol_source === 'implied' ? "the market's at-the-money implied volatility"
    : "the stock's past volatility (no implied volatility from listed options when the card was built)";
  return (
    <div className="rounded-lg border border-slate-700 bg-slate-800/40 px-3 py-2.5 -mt-1">
      <div className="text-xs font-semibold text-slate-200">{trade?.vol_source === 'implied' || trade?.vol_source === 'implied_strike'
        ? 'What option prices imply, at expiration' : 'What these estimated prices imply, at expiration'}</div>
      <div className={`mt-2 grid gap-2 ${tiles.length === 3 ? 'grid-cols-3' : 'grid-cols-2'}`}>
        {tiles.map((x) => (
          <div key={x.k} className="rounded-md bg-slate-900/50 p-2 text-center">
            <div className={`text-base font-bold tabular-nums ${x.t}`}>{pc(x.v)}</div>
            <div className="text-[10.5px] leading-snug text-slate-400">{x.k}</div>
          </div>
        ))}
      </div>
      <p className="text-[10.5px] leading-snug text-slate-500 mt-2">
        Risk-neutral: what this card's prices imply, not our forecast. From {src}, {odds.days} days to go,{' '}
        {divWords(trade?.trade_legs) ? `allowing for ${divWords(trade.trade_legs)}` : 'no dividends'}, held to the end. Real-world odds lean a little more toward rises, since investors pay extra to insure
        against falls. A smaller chance of a gain comes with a bigger gain: the prices balance the two.
      </p>
    </div>
  );
}

function GreeksPanel({ g, n, ticker, vols, divs }) {
  const sgn = (x, d = 0) => { const r = Number(x.toFixed(d)); return `${r > 0 ? '+' : r < 0 ? '−' : ''}${Math.abs(r).toFixed(d)}`; }; // no "−0"
  const usd = (x) => `${x > 0 ? '+' : x < 0 ? '−' : ''}$${Math.abs(x) >= 100 ? Math.round(Math.abs(x)).toLocaleString() : Math.abs(x).toFixed(2)}`;
  const d = g.delta * n, ga = g.gamma * n, th = g.theta * n, ve = g.vega * n;
  const sh = Math.abs(Math.round(d));
  const gd = Math.abs(ga) >= 10 ? 0 : Math.abs(ga) >= 1 ? 1 : 2;
  const rows = [
    { k: 'Delta', v: `${sgn(d)} sh`, t: sh === 0
      ? `About neutral today: a $1 move in ${ticker} changes it by less than 50 cents.`
      : `Moves like ${d < 0 ? 'being short' : 'owning'} ${sh} share${sh === 1 ? '' : 's'}: about ${usd(Math.round(d)).replace('.00', '')} if ${ticker} rises $1.` },
    { k: 'Gamma', v: sgn(ga, gd), t: `Delta changes by about ${Math.abs(ga).toFixed(gd)} shares for each $1 ${ticker} moves${ga < 0 ? ', against you' : ''}.` },
    { k: 'Theta', v: `${usd(th)}/day`, t: th < 0 ? `Time decay: about ${usd(th)} a day if nothing else changes.` : `Time works for you: about ${usd(th)} a day if nothing else changes.` },
    { k: 'Vega', v: usd(ve), t: `About ${usd(ve)} if implied volatility rises 1 point${ve < 0 ? ' (you gain if it falls)' : ''}.` },
  ];
  return (
    <details className="group rounded-lg border border-slate-700 bg-slate-800/40 px-3 py-2 -mt-1">
      <summary className="cursor-pointer list-none flex items-center justify-between gap-2 text-xs font-semibold text-slate-200">
        <span>Greeks today <span className="font-normal text-slate-400">· delta {sgn(d)} sh · theta {usd(th)}/day</span></span>
        <span className="text-slate-500 group-open:rotate-180 transition-transform" aria-hidden>▾</span>
      </summary>
      <dl className="mt-2 grid grid-cols-2 gap-2">
        {rows.map((r) => (
          <div key={r.k} className="rounded-md bg-slate-900/50 p-2">
            <dt className="text-[10px] text-slate-500">{r.k}</dt>
            <dd className="text-sm font-bold tabular-nums text-slate-100">{r.v}</dd>
            <dd className="text-[10.5px] leading-snug text-slate-400 mt-0.5">{r.t}</dd>
          </div>
        ))}
      </dl>
      <p className="text-[10.5px] text-slate-500 mt-2">For {n} contract{n === 1 ? '' : 's'}, Black-Scholes at {vols ? (vols[0] === vols[1] ? `each strike's own ${vols[0]}% implied volatility` : `each strike's own implied volatility (${vols[0]}% to ${vols[1]}%)`) : `the card's ${Math.round(g.vol * 100)}% volatility`} with {g.days} days to expiry, a {((g.rate ?? 0.04) * 100).toFixed(1)}% risk-free rate and {divs ? `allowing for ${divs}` : 'no dividends'}. They change as the price moves and time passes; the chart shows the payoff at expiration.</p>
    </details>
  );
}
