// Yes / No: "Will NVDA close above $150 on Fri Nov 21?" The market's odds from real option prices, the brain's
// lean, and a fixed-cost practice trade (call spread for YES, put spread for NO). Graded after expiration.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import Page, { Card } from './ui/Page';
import { yesnoExpirations, yesnoQuote, yesnoCall, yesnoMine, yesnoMyRecord, yesnoScorecard } from '../lib/api';
import SizeInput, { useBook } from './ui/SizeInput';
import { toDollars, contractsFor, overCash, parseAmount, weightTxt, contractPicks } from '../lib/sizing';
import { leanText, learnText } from '../lib/lean';
import { trackRefStep } from '../lib/visits';
import { oddsCheckText, swingText, barNote } from '../lib/oddsCheck';
import { regularHours } from '../lib/marketHours.js';
import { reliabilityText, stepPath, bandPoints } from '../lib/reliability';
import { pairText } from '../lib/parity';

const usd = (v, d = 0) => `$${Number(v || 0).toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d })}`;
// A strike as the market lists it: $185, $182.50 (not $182.5).
const strikeTxt = (k) => (Number.isInteger(k) ? String(k) : Number(k).toFixed(2));
// Practice YES / NO prices are to the cent; show the cents so YES + NO visibly add up to (just under) the payout.
const usdc = (v) => usd(v, Math.abs(Math.round(Number(v || 0) * 100)) % 100 ? 2 : 0);
const pc = (p) => `${Math.round(Number(p || 0) * 100)}%`;
// Odds near 50% keep one decimal so 49.8% and 50.2% don't both read "50%" on opposite sides.
const pcSide = (p) => { const v = Number(p || 0) * 100; return Math.round(v) === 50 && Math.abs(v - 50) >= 0.05 ? `${v.toFixed(1)}%` : `${Math.round(v)}%`; };
const fmtShort = (iso) => new Date(`${iso}T12:00:00`).toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
const fmtDay = (iso) => { const d = new Date(`${iso}T12:00:00`); return d.toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' }); };
// The record's verdict is clustered by closing day: 15 stocks that close the same Friday share one market move.
const VERDICT = {
  too_early: (s) => `Too early to say whether its odds beat the market's. Questions that close on the same day share one market move, so each closing day counts once, and the verdict waits for ${s.min_days || 5} days (${s.days || 0} so far).`,
  better: () => "Its odds have been closer to what happened than the market's, by more than luck would explain (each closing day counted once).",
  worse: () => "Its odds have been further from what happened than the market's, by more than luck would explain (each closing day counted once).",
  about_same: (s) => `Its odds and the market's are about even so far: the gap is within what luck would explain (each closing day counted once${barNote({ bar: s.luck_bar, days: s.days }) ? `; ${barNote({ bar: s.luck_bar, days: s.days })}` : ''}).`,
};
const POPULAR = ['SPY', 'QQQ', 'NVDA', 'AAPL', 'TSLA', 'AMZN', 'META', 'MSFT'];

// The user's own record: right X of Y, beside how many the market's odds at the time expected (a 90% favourite
// being right says little). Same-day answers share one market move, so the luck band is clustered by closing day.
function MyRecord({ rec }) {
  if (!rec || !rec.graded) return null;
  if (rec.verdict === 'too_few') {
    return <p className="mt-2 text-xs text-slate-400">Your record shows once {rec.min} answers are graded ({rec.graded} so far). It will set how often you were right beside what the market's odds expected.</p>;
  }
  const said = {
    too_early: `Too early to call it skill or luck: answers that close on the same day share one market move, so the verdict waits for ${rec.min_days} closing days (${rec.days} so far).`,
    ahead: 'Ahead of the market\'s odds by more than luck would explain (each closing day counted once).',
    behind: 'Behind the market\'s odds by more than luck would explain (each closing day counted once).',
    within_luck: `Within what luck would explain (about ±${Math.round((rec.bar || 2) * (rec.se || 0) * 10) / 10} answers either way, each closing day counted once).`,
  }[rec.verdict];
  return (
    <div className="mt-2 rounded-2xl border border-slate-700 bg-slate-900/50 p-3 text-sm">
      <div className="flex items-baseline justify-between gap-2">
        <span className="text-slate-300">You were right</span>
        <span className="font-extrabold tabular-nums">{rec.right} of {rec.graded}</span>
      </div>
      <div className="mt-1 flex items-baseline justify-between gap-2">
        <span className="text-slate-400 min-w-0">Market's odds expected</span>
        <span className="shrink-0 font-bold tabular-nums text-slate-300">{rec.expected}</span>
      </div>
      <p className="mt-2 text-xs text-slate-400">When you answered, the market gave your side {pc(rec.avg_odds)} on average. {said}</p>
    </div>
  );
}

// The brain's own daily questions, in the open: the market's odds and the brain's when it asked, then the close and
// right / wrong. Its lean only nudges the market's odds, so it takes the other side only near 50%; those are marked.
// Graded ones get their own list: it asks ~11 a day, 5+ days out, so the newest-asked list is nearly all open and the
// record's right / wrong answers would never show.
function QuestionRow({ r }) {
  return (
    <div className="py-2 flex items-center justify-between gap-2">
      <span className="min-w-0">
        <span className="block">{r.ticker} above {usd(r.level, r.level % 1 ? 2 : 0)} <span className="whitespace-nowrap">on {fmtDay(r.expiration)}</span></span>
        <span className="block text-[11px] text-slate-500 tabular-nums">
          {r.asked && <><span className="whitespace-nowrap">Asked {fmtShort(r.asked)}</span>{' · '}</>}
          <span className="whitespace-nowrap">market {pcSide(r.market_p)} yes</span>{' · '}<span className="whitespace-nowrap">brain {pcSide(r.brain_p)} yes</span>
          {r.close_price != null && <>{' · '}<span className="whitespace-nowrap">closed {usd(r.close_price, 2)}</span></>}
        </span>
        {r.disagrees && <span className="block text-[11px] text-amber-300">Took the other side from the market</span>}
        {r.split_note && <span className="block text-[11px] text-amber-300">{r.split_note}</span>}
      </span>
      <span className="shrink-0 flex items-center gap-2">
        <b className={r.side === 'yes' ? 'text-green-300' : 'text-red-300'}>{r.side.toUpperCase()}</b>
        <span className={`text-xs px-2 py-0.5 rounded-full ${r.result === 'right' ? 'bg-green-500/20 text-green-200' : r.result === 'wrong' ? 'bg-red-500/20 text-red-200' : 'bg-slate-700 text-slate-300'}`}>{r.result}</span>
      </span>
    </div>
  );
}

function QuestionList({ title, note, rows, first }) {
  const [all, setAll] = useState(false);
  if (!rows || !rows.length) return null;
  const shown = all ? rows : rows.slice(0, first);
  const key = (r, i) => `${r.ticker}-${r.level}-${r.expiration}-${i}`;
  return (
    <div className="mt-3">
      <div className="text-xs text-slate-400 font-semibold">{title}</div>
      {note && <div className="text-[11px] text-slate-500">{note}</div>}
      <div className="mt-1 divide-y divide-slate-800">
        {shown.map((r, i) => <QuestionRow key={key(r, i)} r={r} />)}
      </div>
      {rows.length > first && (
        <button onClick={() => setAll(!all)} className="mt-1 text-xs text-blue-300">{all ? 'Show fewer' : `Show all ${rows.length}`}</button>
      )}
    </div>
  );
}

// Do the market's odds mean what they say? Graded questions read from the side the market favoured, in bands of
// its odds: the odds given vs how often that side won. Each closing day counted once (backend yesno.odds_check).
function OddsCheck({ check, minDays, swing }) {
  const t = oddsCheckText(check, minDays, swing);
  const sw = swingText(swing, minDays);
  if (!t) return null;
  return (
    <div className="mt-4 pt-3 border-t border-slate-800">
      <div className="text-xs text-slate-400 font-semibold">Do the market's odds mean what they say?</div>
      <p className="mt-2 text-slate-300">{t.head}</p>
      {t.rows.length > 1 && (
        <table className="mt-2 w-full text-xs tabular-nums">
          <thead>
            <tr className="text-slate-500 text-left">
              <th className="font-normal py-1">Favourite's odds</th>
              <th className="font-normal py-1 text-right">Questions</th>
              <th className="font-normal py-1 text-right">Odds</th>
              <th className="font-normal py-1 text-right">Won</th>
              <th className="font-normal py-1 text-right">Gap</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800">
            {t.rows.map((r) => (
              <tr key={r.band} className="text-slate-300">
                <td className="py-1.5">{r.band}</td>
                <td className="py-1.5 text-right">{r.n}</td>
                <td className="py-1.5 text-right">{r.odds}</td>
                <td className="py-1.5 text-right">{r.won}</td>
                <td className="py-1.5 text-right whitespace-nowrap">
                  <span className={r.luck === 'past luck' ? 'text-amber-300' : 'text-slate-300'}>{r.gap > 0 ? '+' : r.gap < 0 ? '−' : ''}{Math.abs(r.gap)} {Math.abs(r.gap) === 1 ? 'pt' : 'pts'}</span>
                  <span className="block text-[10px] text-slate-500">{r.luck}</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {t.rows.length > 1 && t.bandsNote && <p className="mt-1 text-[11px] text-slate-500">{t.bandsNote}</p>}
      <p className={`mt-2 ${t.tone === 'notable' ? 'text-amber-200/90' : 'text-slate-300'}`}>{t.verdict}</p>
      <p className="mt-2 text-[11px] text-slate-500">Every graded question, the brain's and people's, each asked once. A 40% YES counts as a 60% NO. "Gap" is how often the favourite won minus the odds it was given.</p>
      {sw && (
        <div className="mt-3">
          <div className="text-xs text-slate-400 font-semibold">Did the stocks swing as far as the options priced in?</div>
          <p className="mt-2 text-slate-300">{sw.head}</p>
          <p className={`mt-2 ${sw.tone === 'notable' ? 'text-amber-200/90' : 'text-slate-300'}`}>{sw.verdict}</p>
          <p className="mt-2 text-[11px] text-slate-500">One move per stock, closing day and day asked, however many lines were asked on it, from its price when asked to its close. "Priced in" is the options' implied volatility over that time; the size compares moves up or down alike (root-mean-square).</p>
        </div>
      )}
    </div>
  );
}

// Where the brain's score gap comes from: calibration (do its 60%s happen 60% of the time?) or sorting (do the questions
// it rates higher come true more often?). CORP reliability curves and Brier split (backend reliability.py).
function Reliability({ rel }) {
  const t = reliabilityText(rel);
  if (!t) return null;
  const W = 300; const H = 230; const L = 34; const R = 16; const T = 8; const B = 30;
  const sx = (p) => L + Number(p) * (W - L - R);
  const sy = (p) => T + (1 - Number(p)) * (H - T - B);
  const ticks = [0, 0.25, 0.5, 0.75, 1];
  const band = bandPoints(rel.brain.band, sx, sy);
  return (
    <div className="mt-4 pt-3 border-t border-slate-800" id="why-gap">
      <div className="text-xs text-slate-400 font-semibold">Where the gap with the market comes from</div>
      <p className="mt-2 text-slate-300">Odds can lose in two ways. <b className="text-slate-200">Calibration</b>: do its 60%s come true about 60% of the time? <b className="text-slate-200">Sorting</b>: do the questions it gives higher odds come true more often than the ones it gives lower odds? Re-tuning fixes the first; only better information fixes the second.</p>
      <svg viewBox={`0 0 ${W} ${H}`} className="mt-3 w-full max-w-sm" role="img" aria-label="Reliability chart: the odds given against how often the question came true, for the brain and the market">
        {ticks.map((v) => (
          <g key={v}>
            <line x1={sx(0)} x2={sx(1)} y1={sy(v)} y2={sy(v)} stroke="#1e293b" />
            <text x={L - 4} y={sy(v) + 3} textAnchor="end" fontSize="9" fill="#64748b">{Math.round(v * 100)}%</text>
            <text x={sx(v)} y={H - B + 12} textAnchor="middle" fontSize="9" fill="#64748b">{Math.round(v * 100)}%</text>
          </g>
        ))}
        <text x={(sx(0) + sx(1)) / 2} y={H - 4} textAnchor="middle" fontSize="9" fill="#94a3b8">Odds of ending above the line</text>
        <text x={10} y={(sy(0) + sy(1)) / 2} textAnchor="middle" fontSize="9" fill="#94a3b8" transform={`rotate(-90 10 ${(sy(0) + sy(1)) / 2})`}>How often it did</text>
        <line x1={sx(0)} y1={sy(0)} x2={sx(1)} y2={sy(1)} stroke="#475569" strokeDasharray="3 3" />
        {band && <polygon points={band} fill="rgba(59,130,246,0.15)" />}
        <path d={stepPath(rel.market.curve, sx, sy)} fill="none" stroke="#cbd5e1" strokeWidth="2" />
        <path d={stepPath(rel.brain.curve, sx, sy)} fill="none" stroke="#3b82f6" strokeWidth="2" />
      </svg>
      <div className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-slate-400">
        <span><span className="inline-block w-3 h-0.5 bg-blue-500 align-middle mr-1" />Brain</span>
        <span><span className="inline-block w-3 h-0.5 bg-slate-300 align-middle mr-1" />Market</span>
        <span><span className="inline-block w-3 h-2 bg-blue-500/20 align-middle mr-1" />Brain, 90% range</span>
        <span><span className="inline-block w-3 border-t border-dashed border-slate-500 align-middle mr-1" />Perfectly calibrated</span>
      </div>
      {t.example && <p className="mt-2 text-slate-300">{t.example}</p>}
      <p className="mt-2 text-slate-300">{t.head}</p>
      <table className="mt-2 w-full text-xs tabular-nums">
        <thead>
          <tr className="text-slate-500 text-left">
            <th className="font-normal py-1" />
            <th className="font-normal py-1 text-right">Miscalibration<span className="block text-[10px]">lower is better</span></th>
            <th className="font-normal py-1 text-right">Sorting<span className="block text-[10px]">higher is better</span></th>
            <th className="font-normal py-1 text-right">Brier<span className="block text-[10px]">lower is better</span></th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-800">
          {t.rows.map((r) => (
            <tr key={r.who} className="text-slate-300">
              <td className="py-1.5">{r.who}</td>
              <td className="py-1.5 text-right">{r.mcb}</td>
              <td className="py-1.5 text-right">{r.dsc}</td>
              <td className="py-1.5 text-right">{r.brier}{r.adds ? '' : '*'}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {t.rows.some((r) => !r.adds) && <p className="mt-1 text-[11px] text-slate-500">* Off by 0.001 from the parts because each is rounded.</p>}
      <p className={`mt-2 ${t.tone === 'notable' ? 'text-amber-200/90' : 'text-slate-300'}`}>{t.verdict}</p>
      <p className="mt-2 text-[11px] text-slate-500">Each curve is how often questions came true at each level of odds, fitted so it can only rise (no bins to choose). The 90% ranges resample whole closing days, since a day's questions share one market move, and a cause is named only when its range clears zero. Same questions as the record above, each asked once. <a href="/methods#reliability" className="text-blue-300">How it works</a></p>
    </div>
  );
}

function BrainQuestions({ graded, recent }) {
  const open = (recent || []).filter((r) => r.result === 'open');
  const g = graded || [];
  if (!g.length && !open.length) return null;
  const right = g.filter((r) => r.result === 'right').length;
  return (
    <>
      <QuestionList title="Latest graded" rows={g} first={6}
        note={g.length ? `Its side was right on ${right} of these ${g.length}, latest closing day first.` : null} />
      <QuestionList title="Waiting for the close" rows={open} first={g.length ? 3 : 6} />
      <p className="mt-2 text-xs text-slate-400">Odds are as they stood when it asked, with the line set near that day's price. Its lean starts from the market's odds and moves them a few points, so it picks a different side only when the market is close to 50%.</p>
    </>
  );
}

// Close Call answers placed as practice trades, added up on the same cash numbers as the Portfolio's closed list.
function TradesTotal({ t }) {
  if (!t) return null;
  const sign = (v) => `${v < 0 ? '−' : '+'}${usd(Math.abs(v))}`;
  return (
    <div className="mt-2 rounded-2xl border border-slate-700 bg-slate-900/50 p-3 text-sm">
      <div className="flex items-baseline justify-between gap-2">
        <span className="text-slate-300 min-w-0">Your practice trades</span>
        {t.settled > 0
          ? <span className={`shrink-0 font-extrabold tabular-nums ${t.pnl > 0 ? 'text-green-300' : t.pnl < 0 ? 'text-red-300' : ''}`}>{sign(t.pnl)}</span>
          : <span className="shrink-0 text-slate-400">none settled yet</span>}
      </div>
      <p className="mt-1 text-xs text-slate-400">
        {t.settled > 0 ? `${t.settled} settled or closed, ${t.won} made money. ` : ''}
        {t.open > 0 ? `${t.open} still open. ` : ''}
        Trades settle at the closing price on their expiration day. A close between the two strikes can make a right answer lose a little, or a wrong one make a little.
      </p>
    </div>
  );
}

// One answer's practice trade: what's at risk while it's open, what it made or lost once settled, and a plain
// note when the trade and the yes/no answer disagree (closed between the strikes, past the breakeven or short of it).
function TradeLine({ c }) {
  const t = c.trade;
  if (!t) return null;
  if (t.status !== 'closed' || t.pnl == null) {
    return <span className="block text-[11px] text-slate-400 tabular-nums">Practice trade · {usd(t.cost)} at risk</span>;
  }
  const up = t.pnl >= 0;
  const amt = `${up ? '+' : '−'}${usd(Math.abs(t.pnl))}`;
  const odd = t.expired && ((c.result === 'right' && t.pnl < 0) || (c.result === 'wrong' && t.pnl > 0));
  return (
    <>
      <span className="block text-[11px] tabular-nums text-slate-400">
        Practice trade <b className={up ? 'text-green-300' : 'text-red-300'}>{amt}</b>{t.expired ? ' at expiration' : ' (closed early)'}
      </span>
      {odd && (
        <span className="block text-[11px] text-amber-200/90 whitespace-normal">
          {c.result === 'right'
            ? `Right on the question, but it closed between the strikes, short of the trade's breakeven.`
            : `Wrong on the question, but it closed between the strikes, past the trade's breakeven.`}
        </span>
      )}
    </>
  );
}

function OddsBar({ label, p, tone }) {
  return (
    <div>
      <div className="flex justify-between gap-2 text-sm"><span className="text-slate-300 min-w-0">{label}</span><span className="shrink-0 whitespace-nowrap font-extrabold tabular-nums">{pc(p)} YES</span></div>
      <div className="mt-1 h-3 rounded-full bg-slate-800 overflow-hidden">
        <div className={`h-full rounded-full ${tone}`} style={{ width: `${Math.max(2, Math.min(98, p * 100))}%` }} />
      </div>
    </div>
  );
}

// The range option prices put about a 2-in-3 chance on by the expiration, with today's price and the line on it,
// so "Will it close above $160?" sits next to how far the market thinks it could go. Information only.
// The same spreads on the listed quotes right now, next to the practice price. A desk reads a digital's odds off the
// mid but pays the ask, so this says what the odds must be to break even at the ask, and when quotes are too wide to use.
// Break-even odds at the ask, beside the practice price's when they differ once rounded ("57% (not 57%)" read as a typo).
const askOdds = (s) => {
  const ask = pc(s.odds_at_ask);
  if (s.odds_at_practice == null) return ask;
  return pc(s.odds_at_practice) === ask ? `${ask}, about the same as at the practice price` : `${ask} (not ${pc(s.odds_at_practice)})`;
};

function ListedCosts({ c, open }) {
  if (!c || !c.yes || !c.no) return null;
  const sides = [['yes', 'YES', 'text-green-300'], ['no', 'NO', 'text-red-300']];
  const outside = sides.map(([k, label]) => {
    const s = c[k];
    if (s.wide || c.out_of_step || s.practice == null) return null;
    if (s.practice < s.bid) return `Practice ${label} at ${usd(s.practice)} is below the listed bid, cheaper than a real fill right now.`;
    if (s.practice > s.ask) return `Practice ${label} at ${usd(s.practice)} is above the listed ask, dearer than a real fill right now.`;
    return null;
  }).filter(Boolean);
  const over = sides.filter(([k]) => c[k].ask >= c.payout).map(([, label]) => label);
  return (
    <div className="mt-4 rounded-2xl border border-slate-700/70 bg-slate-900/60 p-3">
      <div className="text-[11px] text-slate-400 font-semibold">What a real order would pay</div>
      <div className="text-[11px] text-slate-500">Listed quotes for the same spreads right now, per contract</div>
      <div className="mt-2 space-y-1">
        {sides.map(([k, label, tone]) => (
          <div key={k} className="flex items-baseline gap-3 text-sm tabular-nums">
            <span className={`w-8 shrink-0 font-bold ${tone}`}>{label}</span>
            <span className="text-slate-200"><span className="whitespace-nowrap">{usd(c[k].bid)} bid / {usd(c[k].ask)} ask</span> <span className="whitespace-nowrap text-slate-400">· practice {c[k].practice != null ? usd(c[k].practice) : 'n/a'}</span></span>
          </div>
        ))}
      </div>
      {c.out_of_step && !c.wide ? (
        <p className="mt-2 text-xs text-amber-300">These quotes don't fit together: YES and NO always pay {usd(c.payout)} between them, yet {c.yes.bid + c.no.bid > c.payout ? `selling both at the bid would bring in ${usd(c.yes.bid + c.no.bid)}` : `buying both at the ask would cost only ${usd(c.yes.ask + c.no.ask)}`}. The call and put quotes were set at different moments{open ? '' : ` (common outside market hours, ${regularHours()})`}, so a real order wouldn't fill like this. Read the practice price as a fair-value estimate.</p>
      ) : c.wide ? (
        <p className="mt-2 text-xs text-amber-300">These quotes are too wide to trade as shown{over.length ? ` (the ${over.join(' and ')} ask is at or above the ${usd(c.payout)} the spread can pay)` : ''}. {open ? "The market is open, so this contract just trades thinly right now (and the free quote feed we use can show quotes wider than a broker would)." : `That's usual outside market hours (${regularHours()}).`} Read the practice price as a fair-value estimate, not a fill you could get now.</p>
      ) : (
        <p className="mt-2 text-xs text-slate-400">Practice trades fill at the practice price. A real order to buy pays up to the ask: there, YES needs a {askOdds(c.yes)} chance to break even and NO {askOdds(c.no)}. Selling before expiration gets the bid, so a round trip costs about {usd(c.yes.ask - c.yes.bid)} on YES and {usd(c.no.ask - c.no.bid)} on NO.</p>
      )}
      {outside.length > 0 && <p className="mt-1 text-xs text-slate-400">{outside.join(' ')}</p>}
    </div>
  );
}

function MoveRange({ m, spot, level }) {
  if (!m || !m.lines) return null;
  const lo = Math.min(m.low, level, spot);
  const hi = Math.max(m.high, level, spot);
  const pad = (hi - lo) * 0.06 || 1;
  const pos = (v) => ((v - (lo - pad)) / (hi - lo + 2 * pad)) * 100;
  // A label near either end hangs inward so it never runs off a 375px screen.
  const tag = (v) => { const p = pos(v); return { left: `${p}%`, transform: p < 18 ? 'none' : p > 82 ? 'translateX(-100%)' : 'translateX(-50%)' }; };
  const fmt = (v) => usd(v, v % 1 ? 2 : 0);
  return (
    <div className="mt-4 rounded-2xl border border-slate-700 bg-slate-900/50 p-3">
      <div className="text-xs text-slate-400 font-semibold">How far it could move</div>
      <div className="relative mt-7 mb-7 h-2 rounded-full bg-slate-800" aria-hidden="true">
        <div className="absolute h-2 rounded-full bg-slate-500/70" style={{ left: `${pos(m.low)}%`, width: `${pos(m.high) - pos(m.low)}%` }} />
        <div className="absolute -top-1 h-4 w-0.5 -ml-px bg-white" style={{ left: `${pos(spot)}%` }} />
        <div className="absolute -top-6 whitespace-nowrap text-[11px] text-slate-300 tabular-nums" style={tag(spot)}>now {usd(spot, 2)}</div>
        <div className="absolute -top-1.5 h-5 w-0.5 -ml-px bg-blue-400" style={{ left: `${pos(level)}%` }} />
        <div className="absolute top-4 whitespace-nowrap text-[11px] font-bold text-blue-300 tabular-nums" style={tag(level)}>line {fmt(level)}</div>
      </div>
      <p className="text-xs text-slate-300">{m.lines[0]} <span className="text-slate-400">The grey band is that range.</span></p>
      {m.lines[1] && <p className="mt-2 text-xs text-amber-200">{m.lines[1]}</p>}
    </div>
  );
}

export default function YesNoPage() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const [ticker, setTicker] = useState((params.get('t') || 'SPY').toUpperCase());
  const [typed, setTyped] = useState('');
  const [setup, setSetup] = useState(null);
  const [exp, setExp] = useState('');
  // The date row scrolls sideways on a phone, and the default date (about a week out) can sit past the edge, so the
  // question asked about a date none of the visible buttons showed as chosen. Keep the chosen date in view.
  const dateRow = useRef(null);
  const [moreDates, setMoreDates] = useState(false);
  const [level, setLevel] = useState('');
  const [q, setQ] = useState(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  const [retryExp, setRetryExp] = useState(0);   // "Try again" after a busy quote feed: reload the dates, or the odds
  const [retryQ, setRetryQ] = useState(0);
  const [toast, setToast] = useState('');
  // Size: a contract count, or dollars / % of the account at risk per answer (whole contracts that fit each side).
  const [sizeMode, setSizeMode] = useState('n');
  const [sizeRaw, setSizeRaw] = useState('1');
  const book = useBook();
  const budget = toDollars(sizeMode === 'n' ? 'usd' : sizeMode, sizeRaw, book?.value || 0);
  const contractsFor_ = (t) => (sizeMode === 'n'
    ? Math.min(1000, Math.max(0, Math.floor(parseAmount(sizeRaw))))
    : contractsFor(budget, t?.cost || 0));
  const [mine, setMine] = useState([]);
  const [score, setScore] = useState(null);
  const [rec, setRec] = useState(null);

  const loadMine = useCallback(() => {
    yesnoMine().then((r) => setMine(Array.isArray(r) ? r : [])).catch(() => {});
    yesnoMyRecord().then((r) => setRec(r && r.graded != null ? r : null)).catch(() => {});
  }, []);
  useEffect(() => { loadMine(); yesnoScorecard().then(setScore).catch(() => {}); }, [loadMine]);

  useEffect(() => {
    setSetup(null); setQ(null); setErr('');
    yesnoExpirations(ticker).then((r) => {
      if (r?.status === 'error') { setErr(r.message); return; }
      setSetup(r);
      const t0 = Date.now();
      setExp(r.expirations.find((e) => (new Date(`${e}T21:00:00Z`) - t0) / 86400000 >= 5) || r.expirations[0]);
      setLevel(String(r.lines[Math.floor(r.lines.length / 2)]));
    }).catch((e) => setErr(e.message));
  }, [ticker, retryExp]);

  const checkDates = useCallback(() => {
    const row = dateRow.current;
    setMoreDates(!!row && row.scrollLeft + row.clientWidth < row.scrollWidth - 4);
  }, []);
  useEffect(() => {
    const row = dateRow.current;
    const btn = row?.querySelector(`[data-exp="${exp}"]`);
    if (row && btn) {
      const left = btn.offsetLeft - row.offsetLeft, right = left + btn.offsetWidth;
      if (left < row.scrollLeft) row.scrollLeft = Math.max(0, left - 8);
      else if (right > row.scrollLeft + row.clientWidth) row.scrollLeft = right - row.clientWidth + 24;
    }
    checkDates();
  }, [exp, setup, checkDates]);

  useEffect(() => {
    if (!setup || !exp || !level) return;
    const id = setTimeout(() => {
      setBusy(true); setErr('');
      yesnoQuote(ticker, level, exp).then((r) => {
        if (r?.status === 'error') { setErr(r.message); setQ(null); } else setQ(r);
      }).catch((e) => setErr(e.message)).finally(() => setBusy(false));
    }, 350);
    return () => clearTimeout(id);
  }, [setup, ticker, exp, level, retryQ]);

  const answer = async (side, trade) => {
    setBusy(true);
    try {
      const contracts = trade ? contractsFor_(q?.[side]) : 1;
      const r = await yesnoCall({ ticker, level: Number(level), expiration: exp, side, trade, contracts });
      setToast(r?.status === 'success' ? r.message : (r?.message || 'Try again.'));
      if (r?.status === 'success') trackRefStep('close_call');
      loadMine();
    } catch (e) { setToast(e.message); }
    finally { setBusy(false); setTimeout(() => setToast(''), 5000); }
  };

  const lean = leanText(q?.brain_model, score);
  const go = (e) => { e.preventDefault(); const t = typed.trim().toUpperCase(); if (t) { setTicker(t); setTyped(''); } };

  return (
    <Page title="Close Call" subtitle="Yes or no: will it close above the line?">
      <Card className="mt-6">
        <form onSubmit={go} className="flex gap-2">
          <input value={typed} onChange={(e) => setTyped(e.target.value)} placeholder={`Stock or ETF (now ${ticker})`}
            className="flex-1 min-w-0 rounded-2xl bg-slate-800/80 border border-slate-700 px-4 py-3 text-white placeholder-slate-500 focus:border-blue-400 outline-none" />
          <button className="rounded-2xl bg-blue-600 px-4 font-bold">Go</button>
        </form>
        <div className="mt-3 flex flex-wrap gap-2">
          {POPULAR.map((t) => (
            <button key={t} onClick={() => setTicker(t)} className={`text-xs px-3 py-1.5 rounded-full border ${t === ticker ? 'border-blue-400 bg-blue-500/20' : 'border-slate-700 bg-slate-800/70'}`}>{t}</button>
          ))}
        </div>
      </Card>

      {err && (
        <Card className="mt-4 text-sm text-amber-200 border-amber-500/40">
          {err}
          {/try again/i.test(err) && (
            <button type="button" disabled={busy}
              onClick={() => { setErr(''); if (setup) setRetryQ((n) => n + 1); else setRetryExp((n) => n + 1); }}
              className="mt-2 block rounded-lg border border-amber-400/50 px-3 py-1.5 text-xs font-semibold text-amber-100 disabled:opacity-50">
              Try again
            </button>
          )}
        </Card>
      )}
      {!setup && !err && <div className="mt-4 h-40 rounded-3xl bg-slate-800/50 animate-pulse" />}

      {setup && (
        <Card className="mt-4">
          <div className="text-xs text-slate-400 font-semibold">{ticker} is at {usd(q && q.ticker === ticker && q.spot ? q.spot : setup.spot, 2)}</div>
          <div className="mt-3 text-sm text-slate-300">Close above</div>
          <div className="mt-1 flex flex-wrap gap-2">
            {setup.lines.map((l) => (
              <button key={l} onClick={() => setLevel(String(l))} className={`px-3 py-2 rounded-xl border text-sm font-bold tabular-nums ${String(l) === String(level) ? 'border-blue-400 bg-blue-500/20' : 'border-slate-700 bg-slate-800/70'}`}>{usd(l, l % 1 ? 2 : 0)}</button>
            ))}
            <input inputMode="decimal" placeholder="Other $" aria-label="Your own price"
              value={setup.lines.some((l) => String(l) === String(level)) ? '' : level}
              onChange={(e) => { const v = e.target.value.replace(/[^0-9.]/g, ''); if (v) setLevel(v); }}
              className="w-24 rounded-xl bg-slate-900/60 border border-dashed border-slate-600 px-3 py-2 text-sm tabular-nums placeholder-slate-500" />
          </div>
          <div className="mt-4 text-sm text-slate-300">On</div>
          <div className="relative">
          <div ref={dateRow} onScroll={checkDates} className="mt-1 flex gap-2 overflow-x-auto pb-1">
            {setup.expirations.map((e) => (
              <button key={e} data-exp={e} aria-pressed={e === exp} onClick={() => setExp(e)} className={`shrink-0 px-3 py-2 rounded-xl border text-sm font-bold ${e === exp ? 'border-blue-400 bg-blue-500/20' : 'border-slate-700 bg-slate-800/70'}`}>{fmtDay(e)}</button>
            ))}
          </div>
          {moreDates && <div aria-hidden className="pointer-events-none absolute right-0 top-0 bottom-1 w-10 bg-gradient-to-l from-slate-900 to-transparent" />}
          </div>
          <div className="mt-1 text-xs text-slate-500">
            {setup.expirations.length > 2 ? 'The next two listed days, then one date a week.' : 'Listed expiration dates.'}
            {exp && setup.date_notes?.[exp] && ` ${setup.date_notes[exp]}`}
          </div>
        </Card>
      )}

      {q && (
        <Card className={`mt-4 ${busy ? 'opacity-60' : ''}`}>
          <div className="font-display text-3xl leading-tight">{q.question}</div>
          <div className="mt-4 space-y-3">
            <OddsBar label="Market's odds (risk-neutral)" p={q.market_p} tone="bg-slate-400" />
            <OddsBar label={lean.label} p={q.brain_p} tone={lean.trailing ? 'bg-blue-500/40' : 'bg-blue-500'} />
          </div>
          {q.dividend_note && <div className="mt-2 text-[11px] leading-snug text-slate-400">{q.dividend_note}</div>}

          <div className="mt-5">
            <SizeInput title="Size" modes={['n', 'usd', 'pct']} mode={sizeMode}
              onMode={(m) => { setSizeMode(m); setSizeRaw(m === 'n' ? '1' : ''); }} raw={sizeRaw} onRaw={setSizeRaw}
              picks={{ n: [1, 5, 10, 25], ...contractPicks(Math.max(q.yes?.cost || 0, q.no?.cost || 0),
                { accountValue: book?.value || 0, cash: book && !book.error ? book.cash : null, fallback: { usd: [100, 250, 500, 1000], pct: [0.5, 1, 2, 5] } }) }}>
              {sizeMode === 'n' ? null
                : budget > 0 ? `Up to ${usdc(budget)} at risk on whichever side you pick. Each side shows its contracts.` : 'Type how much to risk.'}
            </SizeInput>
          </div>
          <div className="mt-3 grid grid-cols-2 gap-3">
            {['yes', 'no'].map((side) => {
              const t = q[side];
              const n = contractsFor_(t);
              const over = overCash(n, t.cost, book?.error ? null : book?.cash);
              const yes = side === 'yes';
              return (
                <div key={side} className="rounded-2xl border border-slate-800 p-3">
                  <div className={`text-2xl font-semibold ${yes ? 'text-green-300' : 'text-red-300'}`}>{side.toUpperCase()}</div>
                  {t.cost != null ? (n >= 1 ? (<>
                    <div className="mt-1 text-sm text-slate-200">Risk <b>{usdc(t.cost * n)}</b> to make <b>{usdc(t.profit * n)}</b></div>
                    {over
                      ? <div className="text-[11px] text-amber-200 tabular-nums">{n.toLocaleString()} contract{n > 1 ? 's' : ''}: more than your {usdc(book.cash)} practice cash</div>
                      : <div className="text-[11px] text-slate-400 tabular-nums">{n.toLocaleString()} contract{n > 1 ? 's' : ''}{book?.value > 0 ? ` · ${weightTxt((t.cost * n) / book.value * 100)} of account` : ''}</div>}
                  </>) : <div className="mt-1 text-sm text-amber-200">{sizeMode === 'n' ? 'Type how many contracts.' : budget > 0 ? `One contract risks ${usdc(t.cost)}, more than ${usdc(budget)}` : 'Type how much to risk.'}</div>)
                  : <div className="mt-1 text-sm text-slate-400">No price right now</div>}
                  {t.cost != null && t.breakeven != null && (
                    <div className="mt-0.5 text-xs text-slate-400 tabular-nums">Breaks even {yes ? 'above' : 'below'} {usd(t.breakeven, 2)}</div>
                  )}
                  <button disabled={busy || t.cost == null || n < 1 || over} onClick={() => answer(side, true)}
                    className={`mt-3 w-full rounded-xl py-2.5 font-semibold disabled:opacity-40 ${yes ? 'bg-green-600 hover:bg-green-500' : 'bg-red-600 hover:bg-red-500'}`}>Practice trade</button>
                  <button disabled={busy} onClick={() => answer(side, false)} className="mt-2 w-full rounded-xl py-2 text-sm text-slate-400 hover:text-white">Just call it</button>
                </div>
              );
            })}
          </div>
<details className="group mt-4 border-t border-slate-800 pt-3">
            <summary className="cursor-pointer list-none flex items-center justify-between text-sm text-slate-400 hover:text-white">
              <span>How the odds work</span><span className="transition-transform group-open:rotate-180" aria-hidden>▾</span>
            </summary>
            {q.odds_source && <div className="mt-3 text-[11px] text-slate-500">Market's odds from {q.odds_source}.</div>}
              <MoveRange m={q.move} spot={q.spot} level={q.level} />
          <ul className="mt-3 text-xs text-slate-400 space-y-1">
            {q.reasons.map((r) => <li key={r}>• {r}</li>)}
            <li className={lean.trailing ? 'text-amber-200/90' : ''}>• {lean.note}</li>
          </ul>
            <ListedCosts c={q.listed} open={q.market_closed === false} />
          <p className="mt-3 text-xs text-slate-500 leading-relaxed">{q.spread_note} Built from real listed {q.ticker} options. The odds are risk-neutral (what option prices imply, not a forecast); the record below checks how often they came true. {q.price_source === 'strikes' && q.leg_vols ? `Practice trades cost the listed mid prices of the $${strikeTxt(q.strikes[0])} and $${strikeTxt(q.strikes[1])} options, each at its own implied volatility (${(q.leg_vols[0] * 100).toFixed(1)}% and ${(q.leg_vols[1] * 100).toFixed(1)}%, so skew is included), before bid/ask costs.` : q.price_source === 'smile' && q.leg_vols ? `Practice trades price the $${strikeTxt(q.strikes[0])} and $${strikeTxt(q.strikes[1])} options at the smile's implied volatilities for those strikes (${(q.leg_vols[0] * 100).toFixed(1)}% and ${(q.leg_vols[1] * 100).toFixed(1)}%, so skew is included and YES costs about ${Math.abs((q.strikes[0] + q.strikes[1]) / 2 - q.level) < 0.005 ? 'the odds shown' : `the odds of a close above ${usd((q.strikes[0] + q.strikes[1]) / 2, 2)}, the middle of the strikes`}), before bid/ask costs.` : q.price_source === 'spread' ? `Practice trades cost the listed mid price of the same $${strikeTxt(q.strikes[0])}/$${strikeTxt(q.strikes[1])} spreads (skew included), before bid/ask costs.` : q.price_source === 'line_iv' ? "Practice trades are priced at the line's implied volatility (no tight quote on the trade's strikes), before bid/ask costs." : 'Practice trades are priced at an estimated volatility (no live option quotes), before bid/ask costs.'} Practice money. Not investment advice.</p>
          {pairText(q.pair, q.ticker, fmtDay(q.expiration)) && <p className="mt-2 text-xs text-slate-500 leading-relaxed">{pairText(q.pair, q.ticker, fmtDay(q.expiration))}</p>}
          </details>
          {q.real_notes?.length > 0 && (
            <details className="group mt-3 border-t border-slate-800 pt-3">
              <summary className="cursor-pointer list-none flex items-center justify-between text-sm text-slate-400 hover:text-white">
                <span>If you traded this for real</span><span className="transition-transform group-open:rotate-180" aria-hidden>▾</span>
              </summary>
              <p className="mt-3 text-xs text-slate-400 leading-relaxed">{q.real_notes[0]}</p>
              <ul className="mt-2 text-xs text-slate-400 space-y-1.5 leading-relaxed">
                {q.real_notes.slice(1).map((r) => <li key={r}>• {r}</li>)}
              </ul>
            </details>
          )}
        </Card>
      )}

      {toast && <div className="fixed left-1/2 -translate-x-1/2 bottom-28 z-50 max-w-sm w-[92%] rounded-2xl bg-slate-800 border border-slate-600 px-4 py-3 text-sm shadow-xl">{toast}</div>}

      {mine.length > 0 && (
        <Card className="mt-4">
          <div className="flex items-center justify-between">
            <div className="text-xs text-slate-400 font-semibold">Your answers</div>
            <button onClick={() => navigate('/portfolio')} className="text-xs text-blue-300">Portfolio →</button>
          </div>
          <MyRecord rec={rec} />
          <TradesTotal t={rec?.trades} />
          <div className="mt-2 divide-y divide-slate-800">
            {mine.slice(0, 12).map((c) => (
              <div key={c.id} className="py-2 flex items-center justify-between text-sm">
                <span className="min-w-0">
                  <span className="block">{c.ticker} above {usd(c.level, c.level % 1 ? 2 : 0)} <span className="whitespace-nowrap">on {fmtDay(c.expiration)}</span></span>
                  {c.market_p != null && (
                    <span className="block text-[11px] text-slate-500 tabular-nums">Market gave {c.side.toUpperCase()} {pc(c.side === 'yes' ? c.market_p : 1 - c.market_p)}{c.close_price != null ? ` · closed ${usd(c.close_price, 2)}` : ''}</span>
                  )}
                  {c.split_note && <span className="block text-[11px] text-amber-300">{c.split_note}</span>}
                  <TradeLine c={c} />
                </span>
                <span className="shrink-0 ml-2 flex items-center gap-2">
                  <b className={c.side === 'yes' ? 'text-green-300' : 'text-red-300'}>{c.side.toUpperCase()}</b>
                  <span className={`text-xs px-2 py-0.5 rounded-full ${c.result === 'right' ? 'bg-green-500/20 text-green-200' : c.result === 'wrong' ? 'bg-red-500/20 text-red-200' : 'bg-slate-700 text-slate-300'}`}>{c.result}</span>
                </span>
              </div>
            ))}
          </div>
        </Card>
      )}

      {score && (
        <Card className="mt-4 text-sm">
          <div className="text-xs text-slate-400 font-semibold">The brain's Close Call record</div>
          {score.graded ? (
            <>
              <p className="mt-2 text-slate-300">{score.graded.toLocaleString()} question{score.graded === 1 ? '' : 's'} graded{score.days === 1 ? (score.graded > 1 ? ', all closing on the same day' : '') : score.days ? `, closing on ${score.days} different days` : ''}.
                The brain's lean picked the right side {pc(score.brain_side_right)} of the time{score.market_side_right != null ? `; the market's odds alone (above or below 50%) picked it ${pc(score.market_side_right)}` : ''}.</p>
              {score.disagree?.n > 0 && (
                <p className="mt-2 text-slate-300">Where its lean took the other side from the market's odds, it was right {score.disagree.right} of {score.disagree.n}{score.disagree.days > 1 ? ` (closing on ${score.disagree.days} days)` : score.disagree.n > 1 ? ', all closing on one day' : ''}. That is where it differs from simply following the market.</p>
              )}
              <p className="mt-2 text-slate-300">{VERDICT[score.verdict] ? VERDICT[score.verdict](score) : VERDICT.too_early(score)} <span className="text-slate-400 tabular-nums">(Brier {score.brier_brain} vs the market's {score.brier_market}; lower is better.)</span></p>
            </>
          ) : (
            <p className="mt-2 text-slate-300">New. Every trading day the brain asks itself one question on each of 15 big stocks (skipping any it already has open); each is graded after its expiration. {score.brain_open ? `${score.brain_open} of its questions are waiting now.` : ''}</p>
          )}
          {learnText(score.learning, score.graded) && (
            <p className="mt-2 text-xs text-slate-400">{learnText(score.learning, score.graded)}</p>
          )}
          <BrainQuestions graded={score.graded_recent} recent={score.recent} />
          {score.graded > 0 && <Reliability rel={score.reliability} />}
          {score.graded > 0 && <OddsCheck check={score.odds_check} minDays={score.min_days} swing={score.swing_check} />}
        </Card>
      )}
    </Page>
  );
}
