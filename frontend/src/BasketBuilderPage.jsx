// Basket builder: describe a goal in plain words, get a simple mix of funds.
import React, { useRef, useState } from 'react';
import { motion } from 'framer-motion';
import { generateBasket } from './lib/api';
import BottomNavigation from './components/BottomNavigation';

const EXAMPLES = [
  '70% stocks and 30% bonds for moderate growth',
  'Something safe for a house down payment in 3 years',
  'Aggressive growth with a tilt to AI and chips',
  'Income from dividends with low ups and downs',
];

// Neighbouring slices need hues that tell apart (two blues side by side read as one fund).
const COLORS = ['#3b82f6', '#22c55e', '#f59e0b', '#a78bfa', '#f472b6', '#2dd4bf'];

function Donut({ items }) {
  const R = 52, C = 2 * Math.PI * R;
  let offset = 0;
  return (
    <svg viewBox="0 0 140 140" className="w-32 h-32 shrink-0" role="img" aria-label="Allocation chart">
      <circle cx="70" cy="70" r={R} fill="none" stroke="#1e293b" strokeWidth="20" />
      {items.map((it, i) => {
        const pct = parseFloat(it.allocation) || 0;
        const len = (pct / 100) * C;
        const el = (
          <circle key={it.ticker} cx="70" cy="70" r={R} fill="none" stroke={COLORS[i % COLORS.length]} strokeWidth="20"
            strokeDasharray={`${len} ${C - len}`} strokeDashoffset={-offset} transform="rotate(-90 70 70)" />
        );
        offset += len;
        return el;
      })}
    </svg>
  );
}

const MIX = '#4DA3FF', SPX = '#94a3b8';
const mon = (d) => (d ? new Date(`${d}T12:00:00Z`).toLocaleDateString('en-US', { month: 'short', year: 'numeric', timeZone: 'UTC' }) : '');
const usd = (v) => `$${Math.round(v).toLocaleString('en-US')}`;
const pct = (v) => (v == null ? '–' : `${v > 0 ? '+' : ''}${v.toFixed(1)}%`);

// Growth of $10,000 in the mix vs the S&P 500 on the same days, with a touch/hover readout.
function GrowthChart({ points }) {
  const ref = useRef(null);
  const [hi, setHi] = useState(null);
  const W = 340, H = 170, L = 6, R = 6, T = 10, B = 18;
  const n = points.length;
  const all = points.flatMap((p) => [p[1], p[2]]);
  const lo = Math.min(...all, 10000), top = Math.max(...all, 10000);
  const x = (i) => L + (i / (n - 1)) * (W - L - R);
  const y = (v) => T + (1 - (v - lo) / (top - lo || 1)) * (H - T - B);
  const path = (k) => points.map((p, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(p[k]).toFixed(1)}`).join('');
  const pick = (e) => {
    const r = ref.current?.getBoundingClientRect();
    if (!r) return;
    const cx = ((e.clientX - r.left) / r.width) * W;
    setHi(Math.max(0, Math.min(n - 1, Math.round(((cx - L) / (W - L - R)) * (n - 1)))));
  };
  const p = points[hi ?? n - 1];
  return (
    <div>
      <div className="text-[11px] text-slate-500 tabular-nums">{hi == null ? `Now (${mon(p[0])})` : mon(p[0])}</div>
      <div className="flex flex-wrap items-baseline gap-x-4 gap-y-1 text-xs text-slate-400" aria-live="polite">
        <span className="flex items-center gap-1.5"><span className="inline-block w-3 h-0.5 rounded" style={{ background: MIX }} />This mix <b className="text-slate-100 tabular-nums">{usd(p[1])}</b></span>
        <span className="flex items-center gap-1.5"><span className="inline-block w-3 h-0.5 rounded" style={{ background: SPX }} />S&amp;P 500 <b className="text-slate-100 tabular-nums">{usd(p[2])}</b></span>
      </div>
      <svg ref={ref} viewBox={`0 0 ${W} ${H}`} className="mt-2 w-full touch-pan-y select-none" role="img"
        aria-label={`$10,000 in this mix grew to ${usd(points[n - 1][1])}, in the S&P 500 to ${usd(points[n - 1][2])}`}
        onPointerMove={pick} onPointerDown={pick} onPointerLeave={() => setHi(null)}>
        <line x1={L} x2={W - R} y1={y(10000)} y2={y(10000)} stroke="#475569" strokeDasharray="3 3" />
        <path d={path(2)} fill="none" stroke={SPX} strokeWidth="1.5" strokeLinejoin="round" />
        <path d={path(1)} fill="none" stroke={MIX} strokeWidth="2" strokeLinejoin="round" />
        {hi != null && (
          <>
            <line x1={x(hi)} x2={x(hi)} y1={T} y2={H - B} stroke="#64748b" />
            <circle cx={x(hi)} cy={y(p[2])} r="3.5" fill={SPX} stroke="#0f172a" strokeWidth="2" />
            <circle cx={x(hi)} cy={y(p[1])} r="4" fill={MIX} stroke="#0f172a" strokeWidth="2" />
          </>
        )}
        <text x={L} y={H - 4} fontSize="9" fill="#64748b">{mon(points[0][0])}</text>
        <text x={W - R} y={H - 4} fontSize="9" fill="#64748b" textAnchor="end">{mon(points[n - 1][0])}</text>
      </svg>
    </div>
  );
}

const Note = ({ v }) => [].concat(v || []).filter(Boolean).map((t) => <span key={t} className="block text-[11px] text-slate-500 whitespace-nowrap">{t}</span>);

// What this exact mix did, measured from real prices (backend basket.mix_history), beside the S&P 500.
function MixHistory({ h, tickers }) {
  if (!h) {
    return <p className="mt-4 text-xs text-slate-500">Price history for {tickers} couldn't be loaded just now, so there's no measured track record to show.</p>;
  }
  if (h.too_short) {
    return <p className="mt-4 text-xs text-slate-400">{h.too_short} has traded for under a year (since {mon(h.since)}), too short to show how this mix behaves.</p>;
  }
  const m = h.mix, s = h.sp500;
  const short = (d) => (d ? new Date(`${d}T12:00:00Z`).toLocaleDateString('en-US', { month: 'short', year: '2-digit', timeZone: 'UTC' }).replace(' ', " '") : '');
  const drop = (x) => (x.worst_drop_pct < 0 ? `${short(x.worst_from)} – ${short(x.worst_to)}` : 'never fell');
  const back = (x) => (x.worst_drop_pct >= 0 ? '' : x.back_by ? `recovered ${short(x.back_by)}` : 'not recovered yet');
  const rows = [
    ['Per year', pct(m.per_year_pct), pct(s.per_year_pct), `${pct(m.total_pct)} in all`, `${pct(s.total_pct)} in all`],
    ['Worst drop', pct(m.worst_drop_pct), pct(s.worst_drop_pct), [drop(m), back(m)], [drop(s), back(s)]],
    ['Yearly swings', `±${m.swing_pct.toFixed(1)}%`, `±${s.swing_pct.toFixed(1)}%`, '', ''],
  ];
  return (
    <div className="mt-4 border-t border-slate-800 pt-4">
      <div className="font-semibold">What this exact mix did</div>
      <p className="text-xs text-slate-400">{mon(h.start)} to {mon(h.end)} ({h.years} years), $10,000 in this mix vs the S&amp;P 500</p>
      <div className="mt-3"><GrowthChart points={h.points} /></div>
      <table className="mt-3 w-full text-sm">
        <thead>
          <tr className="text-[11px] uppercase tracking-wider text-slate-500">
            <th className="text-left font-semibold pb-1" scope="col"><span className="sr-only">Measure</span></th>
            <th className="text-right font-semibold pb-1" scope="col">This mix</th>
            <th className="text-right font-semibold pb-1 pl-3" scope="col">S&amp;P 500</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-800">
          {rows.map(([k, a, b, na, nb]) => (
            <tr key={k} className="align-top">
              <th scope="row" className="text-left font-normal text-slate-300 py-2 whitespace-nowrap">{k}</th>
              <td className="text-right py-2 pl-2 tabular-nums"><b>{a}</b><Note v={na} /></td>
              <td className="text-right py-2 pl-3 tabular-nums text-slate-300">{b}<Note v={nb} /></td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mt-2 text-[11px] text-slate-500 leading-relaxed">
        Yearly swings: how far a typical year strays from its average (annualised volatility of daily moves).
        {' '}Real daily closing prices with dividends reinvested, set back to these weights at the start of each month, no fees or taxes.
        {h.limited_by && ` Starts ${mon(h.start)}, when ${h.limited_by}'s price history begins.`}
        {' '}What happened, not a forecast: the next {Math.round(h.years)} years can look very different.
      </p>
    </div>
  );
}

export default function BasketBuilderPage() {
  const [goal, setGoal] = useState('');
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [listening, setListening] = useState(false);

  const submit = async (text) => {
    const g = (text ?? goal).trim();
    if (!g) { setError('Describe your goal first.'); return; }
    setGoal(g); setError(null); setLoading(true); setResult(null);
    try {
      setResult(await generateBasket(g));
    } catch (e) {
      setError(e instanceof TypeError ? "Can't reach the MarketPlayground server. Try again in a moment." : e.message);
    } finally {
      setLoading(false);
    }
  };

  const speak = () => {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) { setError("Voice input isn't supported in this browser."); return; }
    const rec = new SR();
    rec.lang = 'en-US';
    rec.onresult = (e) => setGoal(e.results[0][0].transcript);
    rec.onend = () => setListening(false);
    rec.onerror = () => setListening(false);
    setListening(true);
    rec.start();
  };

  const items = result?.basket || [];

  return (
    <div className="min-h-screen mp-bg text-white pb-28">
      <div className="max-w-lg mx-auto px-4" style={{ paddingTop: 'max(2rem, env(safe-area-inset-top))' }}>
        <h1 className="text-3xl font-extrabold">Build a basket</h1>
        <p className="mt-1 text-slate-300">Describe what you want your money to do. You'll get a simple mix of funds.</p>

        <label htmlFor="goal" className="sr-only">Your goal</label>
        <textarea
          id="goal" rows={3} value={goal} onChange={(e) => { setGoal(e.target.value); setError(null); }}
          placeholder="e.g. 70% stocks and 30% bonds for moderate growth"
          className="mt-5 w-full p-4 rounded-xl bg-slate-900 text-white border border-slate-700 focus:border-blue-500 focus:outline-none"
        />
        {error && <p className="mt-2 text-sm text-red-400">{error}</p>}
        <div className="mt-3 flex gap-2">
          <button onClick={speak} className={`px-4 py-3 rounded-xl text-sm font-semibold ${listening ? 'bg-red-600' : 'bg-slate-800 border border-slate-700'}`}>
            {listening ? 'Listening…' : 'Speak'}
          </button>
          <button onClick={() => submit()} disabled={loading} className="flex-1 px-4 py-3 rounded-xl bg-blue-600 hover:bg-blue-500 font-bold disabled:opacity-60">
            {loading ? 'Building…' : 'Build my basket'}
          </button>
        </div>

        {!result && !loading && (
          <div className="mt-6">
            <div className="text-xs uppercase tracking-wider text-slate-500">Try one</div>
            <div className="mt-2 flex flex-wrap gap-2">
              {EXAMPLES.map((ex) => (
                <button key={ex} onClick={() => submit(ex)} className="text-sm px-3 py-2 rounded-full bg-slate-800 border border-slate-700 text-slate-200 hover:border-blue-400">
                  {ex}
                </button>
              ))}
            </div>
          </div>
        )}

        {items.length > 0 && (
          <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} className="mt-6 rounded-2xl border border-slate-700 bg-slate-900 p-4">
            <div className="flex items-center gap-4">
              <Donut items={items} />
              <div className="min-w-0">
                <div className="text-xs uppercase tracking-wider text-slate-500">Goal</div>
                <div className="font-semibold">{result.goal}</div>
                <div className="mt-2 text-xs uppercase tracking-wider text-slate-500">Risk</div>
                <div className="font-semibold capitalize">{result.risk_profile}</div>
              </div>
            </div>
            <ul className="mt-4 space-y-2">
              {items.map((it, i) => (
                <li key={it.ticker} className="flex items-start gap-3 rounded-xl bg-slate-800/70 p-3">
                  <span className="mt-1.5 w-3 h-3 rounded-full shrink-0" style={{ background: COLORS[i % COLORS.length] }} />
                  <div className="min-w-0 flex-1">
                    <div className="flex justify-between gap-2">
                      <span className="font-bold">{it.ticker} <span className="text-xs font-normal text-slate-400">{it.type}</span></span>
                      <span className="font-bold text-blue-300">{it.allocation}</span>
                    </div>
                    <p className="text-sm text-slate-400">{it.rationale}</p>
                  </div>
                </li>
              ))}
            </ul>
            {result.estimated_return && <p className="mt-3 text-xs text-slate-400 leading-relaxed">{result.estimated_return}</p>}
            <MixHistory h={result.history} tickers={items.map((it) => it.ticker).join(', ')} />
          </motion.div>
        )}

        <p className="mt-6 text-[11px] text-slate-500">For education, not investment advice. Check each fund's fees and details before investing.</p>
      </div>
      <BottomNavigation />
    </div>
  );
}
