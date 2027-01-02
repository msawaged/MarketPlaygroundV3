// "Watch the brain learn": a public, live view of the real learning system. Every number comes from /v4/brain.
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { liveCountNote } from '../lib/liveCount.js';
import { settledLine } from '../lib/settled.js';
import { Link, useNavigate } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import { request, API_BASE } from '../lib/api';
import { recordView } from '../lib/record';
import { afterCostsView } from '../lib/afterCosts';
import { betaMatchView } from '../lib/betaMatch';
import { tiltMatchView } from '../lib/tiltMatch';
import { headToHeadView } from '../lib/headToHead';
import { addsToLiveView } from '../lib/addsToLive';
import { longsShortsView } from '../lib/longsShorts';
import { useAccount } from '../lib/auth';
import { themeLabel } from '../lib/text';
import { beatBase, fadeView, fmtBar, fmtT, forwardWho, headlineNotes, luckGlance, realtimeHeadline, luckSize, rankerWho, realtimeView, ruleGateText, stretchView, scoreHeadline, scorecardNote, skewView, yardstickView } from '../lib/luck';
import BottomNavigation from './BottomNavigation';
import BrainLineages from './BrainLineages';

const STATUS = {
  active: { label: 'Trusted', color: '#15803d', note: 'Beat the baseline on beliefs it had never seen, so it gets a vote.' },
  shadow: { label: 'On probation', color: '#b45309', note: 'Promising, but not clear of luck yet. Watching, no vote.' },
  rejected: { label: 'Rejected', color: '#d92d20', note: 'Did not beat the baseline. Thrown out.' },
  retired: { label: 'Replaced', color: '#65686f', note: 'Was trusted until a better version passed the test.' },
};

// How many of the newest training runs (versions oldest -> newest) used exactly the newest run's graded calls.
function sameDataRuns(versions) {
  const newest = versions[versions.length - 1];
  let same = 0;
  for (let j = versions.length - 1; newest && j >= 0 && versions[j].n_train === newest.n_train && versions[j].n_test === newest.n_test; j -= 1) same += 1;
  return same;
}

function ago(iso, now) {
  const t = Date.parse(iso || ''); if (!t) return '';
  const s = Math.max(0, Math.round((now - t) / 1000));
  if (s < 60) return `${s}s ago`; const m = Math.round(s / 60);
  if (m < 60) return `${m}m ago`; const h = Math.round(m / 60);
  return h < 48 ? `${h}h ago` : `${Math.round(h / 24)}d ago`;
}

// "Nov 10" for a call this year, "Nov 17, 2025" otherwise (practice calls can be dated a year back).
function calledOn(iso, live) {
  if (!iso) return '';
  const t = new Date(`${String(iso).slice(0, 10)}T12:00:00Z`); if (isNaN(t)) return '';
  const opt = { month: 'short', day: 'numeric', timeZone: 'UTC' };
  if (!live || t.getUTCFullYear() !== new Date().getUTCFullYear()) opt.year = 'numeric';
  return t.toLocaleDateString('en-US', opt);
}

function CountUp({ value, dur = 1.4 }) {
  const [v, setV] = useState(0);
  const from = useRef(0);
  useEffect(() => {
    const start = performance.now(), a = from.current, b = Number(value) || 0;
    let raf;
    const step = (t) => {
      const k = Math.min(1, (t - start) / (dur * 1000)), e = 1 - Math.pow(1 - k, 3);
      setV(Math.round(a + (b - a) * e));
      if (k < 1) raf = requestAnimationFrame(step); else from.current = b;
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [value, dur]);
  return <>{v.toLocaleString()}</>;
}

// The network: inputs are the themes it has learned most about; signals keep firing through it.
// Topic names wrap onto two lines instead of being cut off ("Consumer" / "spending").
function wrapLabel(label, max = 14) {
  const lines = [''];
  for (const w of String(label || '').split(/\s+/)) {
    const cur = lines[lines.length - 1];
    if (!cur) lines[lines.length - 1] = w;
    else if ((cur + ' ' + w).length <= max) lines[lines.length - 1] = cur + ' ' + w;
    else lines.push(w);
  }
  if (lines.length > 2) lines.splice(1, lines.length - 1, lines.slice(1).join(' ').slice(0, max - 1) + '…');
  return lines;
}

function Network({ themes, firing }) {
  const W = 360, H = 300;
  const layers = useMemo(() => {
    const ins = (themes.length ? themes.slice(0, 6) : [{ theme: '…' }]).map((t) => themeLabel(t.theme));
    return [ins, Array(7).fill(''), Array(7).fill(''), Array(5).fill(''), ['Playing out', 'Not yet']];
  }, [themes]);
  const pos = layers.map((col, li) => col.map((label, ni) => ({
    x: 92 + li * ((W - 170) / (layers.length - 1)),
    y: (H / (col.length + 1)) * (ni + 1), label,
  })));
  const edges = [];
  for (let l = 0; l < pos.length - 1; l++) for (const a of pos[l]) for (const b of pos[l + 1]) edges.push([a, b, l]);
  const hot = useMemo(() => {
    const set = new Set();
    let seed = firing * 9301 + 49297;
    for (let i = 0; i < 26; i++) { seed = (seed * 9301 + 49297) % 233280; set.add(Math.floor((seed / 233280) * edges.length)); }
    return set;
  }, [firing, edges.length]);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full h-auto" role="img" aria-label="The learning network firing">
      <defs>
        <radialGradient id="glow"><stop offset="0%" stopColor="#1f4fa3" stopOpacity="0.9" /><stop offset="100%" stopColor="#1f4fa3" stopOpacity="0" /></radialGradient>
      </defs>
      {edges.map(([a, b], i) => (
        <line key={i} x1={a.x} y1={a.y} x2={b.x} y2={b.y} stroke={hot.has(i) ? '#1f4fa3' : '#e3e6ec'} strokeWidth={hot.has(i) ? 1.4 : 0.6}
          strokeOpacity={hot.has(i) ? 0.9 : 0.8} className={hot.has(i) ? 'mp-fire' : ''} />
      ))}
      {pos.flat().map((n, i) => (
        <g key={i}>
          <circle cx={n.x} cy={n.y} r="11" fill="url(#glow)" className="mp-pulse" style={{ animationDelay: `${(i % 7) * 0.23}s` }} />
          <circle cx={n.x} cy={n.y} r="4.5" fill={n.label === 'Playing out' ? '#15803d' : n.label === 'Not yet' ? '#d92d20' : '#1f4fa3'} />
        </g>
      ))}
      {pos[0].map((n, i) => {
        const lines = wrapLabel(n.label);
        const fs = Math.max(...lines.map((l) => l.length)) > 13 ? 8.5 : 9.5;
        return (
          <text key={`i${i}`} x={n.x - 10} y={n.y + 3.5 - (lines.length - 1) * fs * 0.55} textAnchor="end" fontSize={fs} fill="#36373a">
            {lines.map((l, j) => <tspan key={j} x={n.x - 10} dy={j ? fs * 1.1 : 0}>{l}</tspan>)}
          </text>
        );
      })}
      {pos[pos.length - 1].map((n, i) => <text key={`o${i}`} x={n.x + 10} y={n.y + 3.5} fontSize="9.5" fill="#36373a">{n.label}</text>)}
    </svg>
  );
}

// Each line gets its own scale and its latest value: beliefs (thousands) and real-time grades (thousands) sit far
// below the practice grades (100k+, graded at once from past dates), so one shared scale drew them flat.
function Spark({ data, k, color, label, dashed }) {
  const W = 160, H = 56, max = Math.max(1, ...data.map((d) => d[k] || 0));
  const pts = data.map((d, i) => `${i ? 'L' : 'M'}${((i / (data.length - 1)) * W).toFixed(1)},${(H - ((d[k] || 0) / max) * (H - 6)).toFixed(1)}`).join(' ');
  const last = data[data.length - 1]?.[k] || 0, first = data[0]?.[k] || 0;
  return (
    <div className="min-w-0">
      <div className="text-[11px] text-slate-400">{label}</div>
      <div className="text-lg font-extrabold tabular-nums" style={{ color }}>{last.toLocaleString()}</div>
      {/* when the count started inside the window, "+6,567 in 30 days" equals the total; say when it started instead */}
      <div className="text-[10px] text-slate-500">{first === 0 && last > 0 && data.find((d) => (d[k] || 0) > 0)?.d
        ? `all since ${new Date(`${data.find((d) => (d[k] || 0) > 0).d}T12:00:00Z`).toLocaleDateString('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' })}`
        : `+${(last - first).toLocaleString()} in 30 days`}</div>
      <svg viewBox={`0 0 ${W} ${H}`} className="mt-1 w-full h-auto" role="img" aria-label={`${label}: ${last.toLocaleString()} now, over the last 30 days`}>
        <path d={`${pts} L${W},${H} L0,${H} Z`} fill={color} fillOpacity="0.12" />
        <path d={pts} fill="none" stroke={color} strokeWidth="2" strokeDasharray={dashed ? '4 3' : undefined} />
      </svg>
    </div>
  );
}

function Growth({ data }) {
  if (!data?.length) return null;
  const hasLive = data.some((d) => d.live != null);
  return (
    <>
      <div className="grid grid-cols-2 gap-3">
        <Spark data={data} k="beliefs" color="#1f4fa3" label="Beliefs learned" />
        {hasLive
          ? <Spark data={data} k="live" color="#15803d" label="Graded in real time" dashed />
          : <Spark data={data} k="graded" color="#15803d" label="Picks graded" dashed />}
      </div>
      <div className="mt-1 flex justify-between text-[10px] text-slate-500"><span>30 days ago</span><span>today</span></div>
    </>
  );
}

function Feed({ items, render, every = 2600 }) {
  const [k, setK] = useState(0);
  useEffect(() => { if (items.length < 2) return undefined; const id = setInterval(() => setK((x) => x + 1), every); return () => clearInterval(id); }, [items.length, every]);
  if (!items.length) return <p className="text-sm text-slate-500">Nothing yet. It fills in as the brain works.</p>;
  const shown = Array.from({ length: Math.min(4, items.length) }, (_, i) => items[(k + i) % items.length]);
  return (
    <div className="space-y-2">
      <AnimatePresence initial={false} mode="popLayout">
        {shown.map((it, i) => (
          <motion.div key={`${k + i}`} layout initial={{ opacity: 0, y: -12 }} animate={{ opacity: i === 0 ? 1 : 0.75 - i * 0.12, y: 0 }} exit={{ opacity: 0, y: -14, transition: { duration: 0.16 } }} transition={{ duration: 0.35 }}>
            {render(it)}
          </motion.div>
        ))}
      </AnimatePresence>
    </div>
  );
}

function until(iso, now) {
  const t = Date.parse(iso || ''); if (!t) return '';
  let sec = Math.max(0, Math.round((t - now) / 1000));
  const h = Math.floor(sec / 3600); sec -= h * 3600;
  const m = Math.floor(sec / 60), s = sec % 60;
  // "48m 04s", not "48:04": beside the grading tile's "25h 48m", a bare 48:04 reads as 48 hours.
  // Over two days (a weekend or a holiday such as Christmas) "86h 13m" is hard to read: "3d 14h".
  if (h >= 48) return `${Math.floor(h / 24)}d ${h % 24}h`;
  return h > 0 ? `${h}h ${m}m` : `${m}m ${String(s).padStart(2, '0')}s`;
}

// Two beliefs can pick the same stock the same way on the same day: one grade, shown once ("SGU bearish · 2 beliefs")
// rather than as two identical rows that read like a glitch.
function mergeGraded(list) {
  const out = []; const seen = new Map();
  for (const x of list || []) {
    const key = [x.ticker, x.direction, x.days, x.called_on, x.live, x.vs_market].join('|');
    const hit = seen.get(key);
    if (hit) { hit.n += 1; continue; }
    const row = { ...x, n: 1 }; seen.set(key, row); out.push(row);
  }
  return out;
}

// Back-to-back rounds of the same kind read as one line ("Learned 46 beliefs from the news · 8 rounds over 8h").
function groupActivity(list) {
  const out = [];
  for (const e of list || []) {
    const last = out[out.length - 1];
    if (last && ['news', 'practice', 'graded'].includes(e.kind) && last.kind === e.kind) {
      last.n = (last.n || 0) + (e.n || 0);
      last.right = (last.right || 0) + (e.right || 0);
      last.rounds += 1;
      last.since = e.at;
    } else out.push({ ...e, rounds: 1, since: e.at });
  }
  return out;
}

function eventText(e) {
  if (e.kind === 'person') return { title: `Someone shared a belief${e.topic ? ` about ${themeLabel(e.topic)}` : ''}`, sub: e.direction === 'bearish' ? 'Expecting a fall' : e.direction === 'volatile' ? 'Expecting a big move' : e.direction === 'neutral' ? 'Expecting a range' : 'Expecting a rise' };
  // grouped rounds show the span they cover: the time on the right is only the newest one
  const hrs = Math.max(1, Math.round((Date.parse(e.at) - Date.parse(e.since)) / 3.6e6)) || 1;
  const rounds = e.rounds > 1 ? ` · ${e.rounds} rounds over ${hrs}h` : '';
  if (e.kind === 'news') return { title: `Learned ${e.n} belief${e.n === 1 ? '' : 's'} from the news`, sub: `Both sides of most stories${rounds}` };
  if (e.kind === 'practice') return { title: `Practiced on ${e.n} belief${e.n === 1 ? '' : 's'}`, sub: `Past dates, graded right away${rounds}` };
  if (e.kind === 'graded') {
    // "right" is the call vs the S&P 500 (a bearish call is right when its stock trails it), so don't say the stocks "beat" it
    if (e.n === 1) return { title: 'The market graded 1 pick', sub: e.right ? 'Called right vs the S&P 500' : 'Called wrong vs the S&P 500' };
    return { title: `The market graded ${e.n.toLocaleString()} picks`, sub: `${e.right.toLocaleString()} called right vs the S&P 500` };
  }
  if (e.kind === 'trained') {
    // The status is the run's own (a bare "On probation" read as the whole brain's), and n is the calls it trains on:
    // only 90-day results (nn.LABEL_DAYS), which is why it is far below the "Graded by the market" count beside it.
    const label = (STATUS[e.status] || STATUS.retired).label.toLowerCase();
    // Same graded calls as the run before: nothing new to learn from, so it's a re-check, not a new brain.
    if (e.same_data) return { title: 'Re-checked the brain', sub: `Same ${Number(e.n || 0).toLocaleString()} 90-day results as the run before, no new ones to learn from · this run: ${label}` };
    return { title: 'Retrained the brain', sub: `On ${Number(e.n || 0).toLocaleString()} 90-day results · this run: ${label}` };
  }
  return { title: '', sub: '' };
}

export default function BrainPage({ viewOnly = false }) {
  const navigate = useNavigate();
  const account = useAccount();
  const [d, setD] = useState(null);
  const [err, setErr] = useState(null);
  const [now, setNow] = useState(Date.now());
  const [firing, setFiring] = useState(0);
  const [allVersions, setAllVersions] = useState(false);
  const [luckOpen, setLuckOpen] = useState(false);
  useEffect(() => {
    let alive = true;
    const load = () => request('/v4/brain').then((x) => alive && (setD(x), setErr(null))).catch((e) => alive && setErr(e.message));
    load();
    const a = setInterval(load, 15000), b = setInterval(() => setNow(Date.now()), 1000), c = setInterval(() => setFiring((f) => f + 1), 700);
    return () => { alive = false; clearInterval(a); clearInterval(b); clearInterval(c); };
  }, []);
  const seenRef = React.useRef(null);
  const [fresh, setFresh] = useState(new Set());
  useEffect(() => {
    if (!d?.activity) return;
    const keys = d.activity.map((e) => `${e.kind}|${e.at}`);
    if (seenRef.current) setFresh(new Set(keys.filter((k) => !seenRef.current.has(k))));
    seenRef.current = new Set(keys);
  }, [d]);
  const c = d?.counts || {};
  const versions = d?.versions || [];
  const latest = versions[versions.length - 1];
  const sameRuns = sameDataRuns(versions);

  // Until the first answer arrives (or while the server restarts), say so instead of showing zeros.
  if (!d) {
    return (
      <div className="min-h-screen mp-bg text-white pb-28">
        <div className="max-w-lg mx-auto px-4" style={{ paddingTop: 'max(2rem, env(safe-area-inset-top))' }}>
          {viewOnly && <div className="text-sm font-bold text-slate-300">Market<span className="text-blue-400">Playground</span></div>}
          <h1 className="mt-2 text-[2.8rem] leading-none">The brain, learning</h1>
          <div className="mt-6 rounded-2xl border border-slate-700/70 bg-slate-900/70 p-5 text-center">
            <div className="mx-auto h-8 w-8 rounded-full border-2 border-blue-400 border-t-transparent animate-spin" aria-hidden />
            <div className="mt-3 font-bold">{err ? 'Reconnecting to the live brain…' : 'Connecting to the live brain…'}</div>
            <p className="mt-1 text-sm text-slate-400">{err ? 'The server is restarting or busy. This page retries on its own every 15 seconds.' : 'Loading the real numbers.'}</p>
          </div>
        </div>
        {account && !viewOnly && <BottomNavigation />}
      </div>
    );
  }

  return (
    <div className="min-h-screen mp-bg text-white pb-28">
      <style>{`
        @keyframes mpPulse { 0%,100% { opacity:.25; transform:scale(.8) } 50% { opacity:.9; transform:scale(1.25) } }
        .mp-pulse { transform-box: fill-box; transform-origin: center; animation: mpPulse 2.2s ease-in-out infinite; }
        @keyframes mpFire { from { stroke-dashoffset: 24 } to { stroke-dashoffset: 0 } }
        .mp-fire { stroke-dasharray: 6 6; animation: mpFire .7s linear infinite; }
      `}</style>
      <div className="max-w-lg mx-auto px-4" style={{ paddingTop: 'max(2rem, env(safe-area-inset-top))' }}>
        <div className="flex items-center gap-2 text-xs font-bold tracking-wider uppercase">
          <span className="relative flex h-2.5 w-2.5"><span className="absolute inline-flex h-full w-full rounded-full bg-green-400 opacity-75 animate-ping" /><span className="relative inline-flex h-2.5 w-2.5 rounded-full bg-green-400" /></span>
          <span className="text-green-300">Live</span>
          {d?.now && <span className="text-slate-500 normal-case font-medium tracking-normal">· updated {ago(d.now, now)}</span>}
        </div>
        {viewOnly && <div className="mt-3 text-sm font-bold text-slate-300">Market<span className="text-blue-400">Playground</span></div>}
        <h1 className="mt-2 text-[2.8rem] leading-none">The brain, learning</h1>
        <p className="mt-2 text-slate-400">Every belief teaches it which companies really move. Then the market grades it. Real numbers, live.</p>
        {err && <p className="mt-4 text-sm text-amber-300">Reconnecting to the live server… showing the last numbers it sent.</p>}

        <div className="mt-5 rounded-2xl border border-slate-800 bg-slate-900 p-3">
          <Network themes={d?.themes || []} firing={firing} />
          <p className="px-2 pb-1 text-[11px] text-slate-500">Left: the topics it knows best. Right: whether a belief is playing out in the market.</p>
        </div>

        {d?.health && (() => {
          const g = d.health.grading;
          // health is stamped when a round ends; the feed's news line is written mid-round. A snapshot taken between the
          // two read "Last learning round 1h ago" above "Learned 6 beliefs from the news · 5m ago", so use the later one.
          const lastNews = (d.activity || []).filter((e) => e.kind === 'news' && e.at).map((e) => e.at)
            .reduce((a, b) => (!a || Date.parse(b) > Date.parse(a) ? b : a), null);
          const h0 = d.health.learning;
          const h = h0 && h0.ok && lastNews && Date.parse(lastNews) > Date.parse(h0.at || '') ? { ...h0, at: lastNews } : h0;
          const age = h?.at ? (now - Date.parse(h.at)) / 3600000 : null;
          const good = h && h.ok && age < 2.5;
          // Picks are graded by the first hourly run after midnight ET; the evening grade-and-train job (g) retrains and
          // grades nothing new. So the time comes from the feed's real gradings, falling back to g only when none is listed.
          const fed = (d.activity || []).filter((e) => e.kind === 'graded' && e.n > 0).map((e) => e.at).filter(Boolean);
          const gradedTimes = fed.length ? fed : [g?.at].filter(Boolean);
          const lastGrade = gradedTimes.length ? gradedTimes.reduce((a, b) => (Date.parse(b) > Date.parse(a) ? b : a)) : null;
          return (
            <div className={`mt-3 text-xs ${good ? 'text-slate-500' : 'rounded-xl border border-amber-300/40 bg-amber-400/10 px-3.5 py-2.5 text-amber-100'}`}>
              {good && <span className="inline-block w-1.5 h-1.5 rounded-full bg-green-400 mr-1.5 align-middle" aria-hidden />}
              <span className={good ? 'text-slate-300' : 'font-bold'}>{good ? 'Healthy.' : h ? (h.ok ? 'Learning round overdue.' : 'Last learning round didn’t finish.') : 'No learning round recorded yet.'}</span>{' '}
              {h?.at && <>Last learning round {ago(h.at, now)}.</>}{' '}
              {lastGrade && <>Last market grading {ago(lastGrade, now)}{g && !g.ok ? ' (the last daily run didn’t finish)' : ''}.</>}
            </div>
          );
        })()}
        {d?.next && (
          <div className="mt-3 grid grid-cols-2 gap-2.5">
            <div className="rounded-2xl border border-slate-800 bg-slate-900 p-3">
              <div className="text-[11px] text-slate-500">Next learning round</div>
              <div className="mt-0.5 text-2xl font-extrabold tabular-nums">{until(d.next.learning, now)}</div>
              <div className="text-[11px] text-slate-400">Every hour: reads the news, practices</div>
            </div>
            <div className="rounded-2xl border border-slate-800 bg-slate-900 p-3">
              <div className="text-[11px] text-slate-500">Next market grading</div>
              <div className="mt-0.5 text-2xl font-extrabold tabular-nums">{until(d.next.grading, now)}</div>
              <div className="text-[11px] text-slate-400">{new Date(d.next.grading).toLocaleString('en-US', { weekday: 'short', ...(Date.parse(d.next.grading) - now > 86400000 ? { month: 'short', day: 'numeric' } : {}), hour: 'numeric', minute: '2-digit', timeZone: 'America/New_York' })} ET, once {new Date(Date.parse(d.next.grading) - 86400000).toLocaleDateString('en-US', { weekday: 'long', timeZone: 'America/New_York' })}'s close is final</div>
            </div>
          </div>
        )}

        <h2 className="mt-8 text-xl font-extrabold">Live activity</h2>
        <div className="mt-2 space-y-2">
          {(d?.activity || []).length === 0 && <p className="text-sm text-slate-500">Quiet right now. The next round starts on the clock above.</p>}
          <AnimatePresence initial={false}>
            {groupActivity(d?.activity).slice(0, 4).map((e) => {
              const k = `${e.kind}|${e.at}`; const t = eventText(e);
              return (
                <motion.div key={k} layout initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }}
                  className={`rounded-2xl border px-3.5 py-2.5 flex items-center justify-between gap-3 ${fresh.has(k) ? 'border-blue-400/60 bg-blue-500/10' : 'border-slate-700/70 bg-slate-900/70'}`}>
                  <div className="min-w-0">
                    <div className="text-sm font-semibold leading-snug">{t.title}</div>
                    <div className="text-[11px] text-slate-400">{t.sub}</div>
                  </div>
                  <div className="shrink-0 text-right">
                    {fresh.has(k) && <div className="text-[10px] font-extrabold text-blue-300">NEW</div>}
                    <div className="text-[11px] text-slate-500">{ago(e.at, now)}</div>
                  </div>
                </motion.div>
              );
            })}
          </AnimatePresence>
        </div>

        <div className="mt-4 grid grid-cols-2 gap-2.5">
          {[['Beliefs learned', c.beliefs, `${(c.beliefs_today || 0).toLocaleString()} today`],
            ['Companies it knows', c.companies, `${(c.picks || 0).toLocaleString()} ideas built`],
            ['Graded by the market', c.graded, c.graded_live != null ? `${c.graded_live.toLocaleString()} in real time, the rest practice` : `vs the S&P 500`],
            ['Training runs', c.versions, latest ? `last ${ago(latest.at, now)}${sameRuns >= 2 ? `; the last ${sameRuns} on the same 90-day results` : ''}` : 'first one soon']].map(([k, v, sub]) => (
            <div key={k} className="rounded-2xl border border-slate-700/70 bg-slate-900/70 p-3.5">
              <div className="text-[11px] text-slate-400 font-semibold">{k}</div>
              <div className="mt-1 text-3xl font-extrabold tabular-nums"><CountUp value={v || 0} /></div>
              <div className="text-[11px] text-slate-500">{sub}</div>
            </div>
          ))}
        </div>

        <h2 className="mt-8 text-xl font-extrabold">Just learned</h2>
        <div className="mt-2">
          <Feed items={d?.learned || []} render={(x) => (
            <div className="rounded-2xl border border-slate-700/70 bg-slate-900/70 px-3.5 py-2.5">
              <div className="text-[11px] text-slate-500">{x.from_news ? 'From today\'s news' : 'Practice belief'} · {ago(x.at, now)}</div>
              <div className="text-sm font-semibold leading-snug">“{x.text}”</div>
              {/* volatile picks bet on a big move either way (graded on |move|), so they get ↕, never ▲ */}
              {x.picks?.length > 0 && <div className="mt-1 text-xs text-slate-300">→ {x.picks.map((p) => `${p.ticker} ${p.direction === 'bearish' ? '▼' : p.direction === 'volatile' ? '↕' : '▲'}`).join('  ·  ')}
                {x.picks.some((p) => p.direction === 'volatile') && <span className="text-slate-500">  (↕ a big move either way)</span>}</div>}
            </div>
          )} />
        </div>

        <h2 className="mt-8 text-xl font-extrabold">Just graded by the market</h2>
        <div className="mt-2">
          <Feed every={2100} items={mergeGraded(d?.graded)} render={(x) => {
            // Show the stock's own move vs the S&P (a bearish call wins when it's negative), not the signed call result.
            const stock = (x.direction === 'bullish' || x.direction === 'bearish') && x.stock_vs_market != null;
            const v = stock ? x.stock_vs_market : x.vs_market;
            return (
            <div className="rounded-2xl border border-slate-700/70 bg-slate-900/70 px-3.5 py-2.5 flex items-center justify-between gap-3">
              <div className="min-w-0">
                <div className="text-sm font-bold">{x.ticker} <span className="text-xs font-semibold text-slate-400">{x.direction} · after {x.days} days{x.n > 1 ? ` · ${x.n} beliefs` : ''}</span></div>
                <div className="text-[11px] text-slate-500">
                  {x.live != null && (
                    <span className={x.live ? 'text-sky-300' : 'text-slate-400'}>
                      {x.live ? 'Real-time call' : 'Practice call'}{calledOn(x.called_on, x.live) ? ` from ${calledOn(x.called_on, x.live)}` : ''} ·{' '}
                    </span>
                  )}
                  <span className="whitespace-nowrap">graded {ago(x.at, now)}</span>
                  {x.stopped_on && <div className="text-amber-300/90">Stopped trading {calledOn(x.stopped_on, true)}: graded at its last price</div>}
                </div>
              </div>
              <div className={`text-right font-extrabold shrink-0 ${x.right ? 'text-green-300' : 'text-red-300'}`}>
                {/* a difference of two returns, so percentage points (pts), as everywhere else on the page */}
                {x.right ? '✓' : '✗'} {(() => { const r = Number((Number(v || 0) * 100).toFixed(1)); return r === 0 ? '0.0' : `${r > 0 ? '+' : ''}${r.toFixed(1)}`; })()} pts
                <div className="text-[10px] font-medium text-slate-500">{stock ? 'stock vs S&P 500' : x.direction === 'volatile' ? 'size of move vs S&P' : 'vs S&P 500'}</div>
              </div>
            </div>
            );
          }} />
        </div>
        {(d?.graded || []).some((x) => x.live === false) && (
          <p className="mt-1.5 text-[11px] text-slate-500">Real-time calls were made before the result existed. Practice calls are made as of a past date and graded at once, so a 365-day grade can land today.</p>
        )}

        <h2 className="mt-8 text-xl font-extrabold">Growing every day</h2>
        <div className="mt-2 rounded-2xl border border-slate-700/70 bg-slate-900/70 p-3.5">
          <Growth data={d?.growth} />
          {c.graded_live != null && c.graded > c.graded_live && (
            <p className="mt-2 text-[11px] text-slate-400">Real time means the call was made before the result existed. The other {(c.graded - c.graded_live).toLocaleString()} grades are practice calls made on past dates, each graded at once at up to five checkpoints (7, 30, 90, 180 and 365 days).</p>
          )}
        </div>

        {d?.skill?.top && (() => {
          const H = scoreHeadline(d.skill);
          if (!H) return null;
          const pts = (v) => { const x = Math.round(v * 1000) / 10; return `${x >= 0 ? '+' : ''}${x.toFixed(1)}`; }; // rounds half up like lib/luck.js and /review
          return (
            <div className="mt-8">
              <h2 className="text-2xl">How good is it?</h2>
              {/* Two rows so the hindsight-free record isn't only in small print: practice calls (hindsight) first, then
                  the live forward test's newest checkpoint (lib/luck.js realtimeHeadline, same numbers as its boxes). */}
              <div className="mt-3 text-[11px] font-semibold text-slate-400">Practice calls, with hindsight · {d.skill.days} days after each</div>
              <div className="mt-1.5 grid grid-cols-2 gap-2.5">
                <div className="rounded-2xl border border-slate-800 bg-slate-900 p-3.5">
                  <div className="text-3xl font-semibold tabular-nums">{Math.round(H.beat * 100)}%</div>
                  <div className="text-xs text-slate-500">of its #1 picks beat the S&amp;P 500{beatBase(H) ? ` (${beatBase(H).text})` : ''}</div>
                </div>
                <div className="rounded-2xl border border-slate-800 bg-slate-900 p-3.5">
                  <div className="text-3xl font-semibold tabular-nums">{pts(H.edge)}<span className="text-lg text-slate-500"> pts</span></div>
                  <div className="text-xs text-slate-500">#1 pick vs its average idea{H.clears ? '' : ' (not clear of luck yet)'}</div>
                </div>
              </div>
              {(() => {
                const R = realtimeHeadline(d.forward);
                if (!R) return null;
                return (
                  <>
                    <div className="mt-3 text-[11px] font-semibold text-slate-400">Calls made in real time, no hindsight · {R.days} days after each</div>
                    <div className="mt-1.5 grid grid-cols-2 gap-2.5">
                      <div className="rounded-2xl border border-slate-800 bg-slate-900 p-3.5">
                        <div className="text-3xl font-semibold tabular-nums">{Math.round(R.beat * 100)}%</div>
                        <div className="text-xs text-slate-500">{R.beatText}</div>
                      </div>
                      <div className="rounded-2xl border border-slate-800 bg-slate-900 p-3.5">
                        <div className="text-3xl font-semibold tabular-nums">{pts(R.lift)}<span className="text-lg text-slate-500"> pts</span></div>
                        <div className="text-xs text-slate-500">{R.liftText}</div>
                      </div>
                    </div>
                  </>
                );
              })()}
              <p className="mt-2 text-[11px] text-slate-500">
                {headlineNotes(d.skill)?.basis}
                {(() => {
                  // likely size after allowing for luck (lib/luck.js luckSize), only when it is about this same lead
                  const z = luckSize(d.skill);
                  return z && Math.abs(z.measured - H.edge) < 0.0005
                    ? ` Allowing for luck across the ${z.nRules} fixed rules${z.ways > z.nRules ? ` among the ${z.ways} ways` : ''} we tested, expect about ${pts(z.likely)} pts of that lead.` : '';
                })()}
                {headlineNotes(d.skill, d.forward)?.realtime}
                {' '}How sure we can be is in the full scorecard.
              </p>
            </div>
          );
        })()}

        <details className="group mt-6 rounded-2xl border border-slate-800">
          <summary className="cursor-pointer list-none flex items-center justify-between px-4 py-3.5">
            <span><span className="block font-medium">The full scorecard</span><span className="block text-xs text-slate-500">Luck checks, real-time tests, the strategists, every training run</span></span>
            <span className="text-slate-500 transition-transform group-open:rotate-180" aria-hidden>▾</span>
          </summary>
          <div className="px-4 pb-4">
        {d?.regime?.regime && d.regime.regime !== 'unknown' && (() => {
          const r = d.regime;
          // "calm" is the backend's name for "everything else": not a steady climb, not turbulent. It can be choppy,
          // so it's shown as "In between", with the S&P 500's own numbers and the rule (r.rule) under the label.
          const m = { trending: ['Steady climb', 'text-green-300 border-green-500/30 bg-green-500/[0.06]', 'The S&P 500 is climbing steadily.'],
            calm: ['In between', 'text-blue-200 border-blue-400/30 bg-blue-500/[0.06]', 'Not a steady climb and not turbulent.'],
            crisis: ['Turbulent', 'text-red-300 border-red-500/30 bg-red-500/[0.06]', 'Big swings: volatility is high or stocks are well off their highs.'] }[r.regime];
          const pct = (x, sign) => `${sign && x > 0 ? '+' : ''}${(x * 100).toFixed(1)}%`;
          return m ? (
            <div className={`mt-2 rounded-2xl border px-3.5 py-2.5 text-xs ${m[1]}`}>
              <span className="font-bold">Market regime: {m[0]}.</span> <span className="text-slate-300">{m[2]} Different picking styles work in different regimes; the brain tests which.</span>
              {typeof r.spy_vol20 === 'number' && r.spy_vol20 > 0 && (
                <div className="mt-1.5 flex flex-wrap gap-x-3 gap-y-0.5 text-[11px] text-slate-400 tabular-nums">
                  <span>S&amp;P 500, 3 months: <span className="text-slate-200">{pct(r.spy_r60, true)}</span></span>
                  <span>Off its 1-year high: <span className="text-slate-200">{pct(r.spy_dd)}</span></span>
                  <span>Volatility (20 days, yearly): <span className="text-slate-200">{pct(r.spy_vol20)}</span></span>
                </div>
              )}
              {r.rule && <div className="mt-1 text-[11px] leading-snug text-slate-500">{r.rule}</div>}
            </div>
          ) : null;
        })()}

        {d?.skill?.top && (() => {
          const sk = d.skill;
          const pts = (v) => { const x = Math.round(v * 1000) / 10; return `${x >= 0 ? '+' : ''}${x.toFixed(1)}`; };
          // The #1 as stored on practice calls carries look-ahead (d856c72); research rebuilds it point-in-time
          // (ranker.old_pit). When the stored version flatters, the headline tiles show the rebuild (lib/luck.js
          // scoreHeadline) and the stored numbers become the "with the peek" aside.
          const pit = sk.ranker?.old_pit, stored = sk.ranker?.old;
          const peek = pit?.n > 0 && stored && (stored.lift || 0) > (pit.lift || 0) + 0.002 ? pit : null;
          const peekClears = peek && Number(peek.lift_t || 0) >= Number(sk.luck?.bar_ever || 99);
          const H = scoreHeadline(sk);
          const SN = scorecardNote(sk); // which #1 the tiles describe, and its own luck number (lib/luck.js)
          const RW = rankerWho(sk.ranker); // a retrained model or, since Dec 5, a fixed research rule
          const edge = H.edge * 100;
          const noPeek = H.basis === 'nopeek';
          return (
            <div className="mt-2.5 rounded-2xl border border-slate-700/70 bg-slate-900/70 p-4">
              <div className="text-[11px] text-slate-400 font-semibold">The honest scorecard · {sk.days} days after each call</div>
              <div className="mt-2 grid grid-cols-2 gap-3">
                <div>
                  <div className="text-2xl font-extrabold tabular-nums">{Math.round(H.beat * 100)}%</div>
                  <div className="text-xs text-slate-400">of our #1 picks beat the S&P 500 ({pts(H.avg)} pts avg{beatBase(H) ? `; ${beatBase(H).text}` : ''})</div>
                </div>
                <div>
                  <div className={`text-2xl font-extrabold tabular-nums ${edge > 0.5 && H.clears ? 'text-green-400' : 'text-slate-200'}`}>{edge >= 0 ? '+' : ''}{edge.toFixed(1)} pts</div>
                  <div className="text-xs text-slate-400">#1 pick vs. our average idea for the same belief</div>
                </div>
              </div>
              {(noPeek || (H.basis === 'ranker' && H.pit)) && (
                <div className="mt-2 text-[11px] text-slate-500">
                  {noPeek ? `On ${Number(H.n).toLocaleString()} past test calls, each stock scored only on what was known that day.` : `Today's #1, on ${Number(H.n).toLocaleString()} past test calls it never saw. The ${Number(H.stored.n).toLocaleString()} graded #1 picks chosen the old way, with the peek described below, read ${Math.round(H.stored.beat * 100)}% (${pts(H.stored.avg)} pts avg) and ${pts(H.stored.edge)} pts.`}
                  {noPeek ? <>{' '}With the peek described below, the {Number(H.stored.n).toLocaleString()} graded #1 picks read {Math.round(H.stored.beat * 100)}% ({pts(H.stored.avg)} pts avg) and {pts(H.stored.edge)} pts.</> : null}
                </div>
              )}
              <p className="mt-3 text-xs text-slate-400">
                {SN.lead}
                {SN.which ? ` ${SN.which}` : ''}
                {' '}Most professional funds trail the S&P 500 over 10 years, so we show the real number.
                {H.basis === 'stored' ? ` Based on ${Number(H.n).toLocaleString()} graded #1 picks, mostly practice calls.` : ''}
              </p>
              {peek && (
                <p className="mt-2 text-xs text-slate-300">
                  <span className="font-semibold text-amber-300">A catch we found.</span>
                  {' '}Practice calls are made on past dates, and the #1's score there used each stock's track record including results that came later.
                  {' '}Rebuilt without that peek, on {Number(peek.n).toLocaleString()} test calls {H.basis === 'ranker' ? 'the old way\'s #1' : 'the #1'} beat our average idea by {pts(peek.lift || 0)} pts (t {Number(peek.lift_t || 0).toFixed(1)})
                  {' '}instead of {pts(stored.lift || 0)} pts (t {Number(stored.lift_t || 0).toFixed(1)}) on those same calls with the peek
                  {noPeek ? ', so the numbers above are the rebuilt ones.' : H.basis === 'ranker' ? '. Today\'s #1 doesn\'t use that score, and the numbers above are its own.' : ', so read the gap above as too generous.'} The live forward test below has no peek.
                </p>
              )}
              {sk.luck?.tries_ever > 0 && (
                <div className="mt-3 rounded-xl border border-slate-700/70 bg-slate-800/50 p-3">
                  <div className="text-[11px] font-medium text-slate-300">The luck check · we count every try</div>
                  <div className="mt-1 text-xs text-slate-300">
                    We've tested {Number(sk.luck.tries_ever).toLocaleString()} ways to pick the #1{sk.luck.n ? ` on ${Number(sk.luck.n).toLocaleString()} past calls they never saw` : ''}.
                    {' '}Try enough ways and one will look great by chance, so a result has to reach t {fmtBar(sk.luck.bar_ever)} (not the usual 2) before we call it more than luck.
                    {' '}{sk.luck.app_t_nw != null ? 'Counting each call as independent, ' : ''}{(sk.luck.clear || []).length} of {sk.luck.tries_ever} cleared it
                    {sk.ranker?.active
                      ? `${sk.luck.app_clears ? ', including the old way of picking the #1' : "; the old way of picking the #1 hasn't yet"} (${sk.ranker.mix !== false ? `today's #1 also mixes in ${RW.short} below` : `today's #1 now comes from ${RW.short} below`})`
                      : (sk.luck.app_clears
                        ? (peek && !peekClears ? `, including the way we pick the #1 as stored, but not once the peek above is removed (t ${Number(peek.lift_t || 0).toFixed(1)})` : ', including the way we pick the #1 you see today')
                        : "; the way we pick today's #1 hasn't yet")}
                    {sk.luck.app_clears && !sk.luck.app_clears_adj ? ' (not yet once each stock\'s risk is matched).' : '.'}
                  </div>
                  {(() => {
                    // At a glance (lib/luck.js): one row per check, all on the same honest version of the #1 (the
                    // no-peek rebuild when the stored one flatters). The full paragraphs sit behind "How each check works".
                    const G = luckGlance(sk, d.forward);
                    if (!G.rows.length) return null;
                    const MARK = {
                      pass: ['✓', 'text-green-400', 'passes'], mixed: ['~', 'text-amber-300', 'partly'],
                      fail: ['✗', 'text-rose-400', 'not yet'], early: ['…', 'text-slate-400', 'too early'],
                    };
                    return (
                      <div className="mt-2.5 rounded-lg bg-slate-900/60 p-2.5">
                        <div className="text-[11px] font-semibold text-slate-300">At a glance: {G.who}</div>
                        <ul className="mt-1.5 space-y-1.5">
                          {G.rows.map((r) => {
                            const [sym, col, word] = MARK[r.mark];
                            return (
                              <li key={r.key} className="flex gap-2 text-xs leading-snug">
                                <span className={`w-3 shrink-0 text-center font-bold ${col}`} aria-label={word}>{sym}</span>
                                <span className="min-w-0"><span className="text-slate-200">{r.label}</span><span className="text-slate-400"> · {r.value}</span></span>
                              </li>
                            );
                          })}
                        </ul>
                        <div className="mt-2 text-xs font-semibold text-slate-200">{G.verdict}</div>
                        {G.size && <div className="mt-1 text-xs leading-snug text-slate-400">{G.size.text}</div>}
                        <button type="button" onClick={() => setLuckOpen((o) => !o)} aria-expanded={luckOpen}
                          className="mt-2 text-xs font-semibold text-sky-300 underline underline-offset-2">
                          {luckOpen ? 'Hide how each check works' : 'How each check works ↓'}
                        </button>
                      </div>
                    );
                  })()}
                  {(luckOpen || !luckGlance(sk, d.forward).rows.length) && (<>
                  {(() => {
                    const pv = Object.entries(sk.luck.provisional || {})
                      .map(([name, low]) => [name, Math.min(...Object.values(low || {}).map(Number))])
                      .filter(([, c]) => Number.isFinite(c))
                      .sort((a, b) => b[1] - a[1]);
                    if (!pv.length) return null;
                    const label = (name) => name.replace(/\s*\((?:-?z_|vp|rvol|frog)[^)]*\)\s*$/, '');
                    const clearedPv = pv.filter(([name]) => (sk.luck.clear || []).includes(name)).length;
                    const shown = pv.slice(0, 3).map(([name, c]) => `${label(name)}: ${Math.floor(c * 100)}% filled`).join('; ');
                    return (
                      <div className="mt-2 text-xs text-slate-300">
                        <span className="font-semibold text-amber-300">Still filling in.</span>
                        {' '}{pv.length === 1 ? '1 of these ways reads' : `${pv.length} of these ways read`} numbers we're still adding to older calls
                        {' '}({shown}{pv.length > 3 ? '; …' : ''}). Until that's done, part of {pv.length === 1 ? 'its' : 'their'} score comes from placeholder values, so {pv.length === 1 ? 'it' : 'they'} can still move
                        {clearedPv > 0 ? `; ${clearedPv} of the ones that cleared the bar ${clearedPv === 1 ? 'is' : 'are'} among them.` : '.'}
                      </div>
                    );
                  })()}
                  {sk.luck.app_t_nw != null && sk.luck.app_dates > 0 && (
                    <div className="mt-2 text-xs text-slate-300">
                      <span className="font-semibold text-slate-200">Counting overlap honestly.</span>
                      {' '}Calls made close together ride the same market for most of their {sk.days || 90} days, so they aren't independent.
                      {sk.luck.n ? ` Those ${Number(sk.luck.n).toLocaleString()} calls` : ' The test calls'} were made on {Number(sk.luck.app_dates).toLocaleString()} different days
                      {sk.luck.app_n_eff ? `, worth about ${Number(sk.luck.app_n_eff).toLocaleString()} independent calls` : ''}.
                      {' '}Counted that way, {sk.ranker?.active ? 'the old way of picking the #1' : (peek ? 'the way we pick the #1, as stored,' : "the way we pick today's #1")} scores t {fmtT(sk.luck.app_t_nw, sk.luck.bar_ever)} (t {fmtT(sk.luck.app_t || 0, sk.luck.bar_ever)} the plain way)
                      {sk.luck.app_clears_nw ? ' and still clears the bar' : " and doesn't clear the bar"}; {(sk.luck.clear_nw || []).length} of {sk.luck.tries_ever} ways {(sk.luck.clear_nw || []).length === 1 ? 'does' : 'do'}.
                      {sk.ranker?.active && sk.ranker.oos?.lift_t_nw != null && (
                        <> {RW.rule ? 'The research rule' : 'The retrained model'} scores t {fmtT(sk.ranker.oos.lift_t_nw, sk.luck.bar_ever)} counted that way (t {fmtT(sk.ranker.oos.lift_t || 0, sk.luck.bar_ever)} the plain way){Number(sk.ranker.oos.lift_t_nw) >= Number(sk.luck.bar_ever || 99) ? ', clearing the bar' : ', short of the bar'}
                          {sk.ranker.risk_check && sk.ranker.oos.lift_adj_t_nw != null
                            ? <>; matched for each stock's risk, it scores t {fmtT(sk.ranker.oos.lift_adj_t_nw, sk.luck.bar_ever)} counted that way{Number(sk.ranker.oos.lift_adj_t_nw) >= Number(sk.luck.bar_ever || 99) ? ', clearing it.' : ', short of it.'}</>
                            : '.'}</>
                      )}
                    </div>
                  )}
                  {(() => {
                    // "How many independent stretches back this?" (research._block_t, reporting only)
                    const act = sk.ranker?.active && sk.ranker.oos?.im_q != null;
                    const L = sk.luck;
                    const src = act ? sk.ranker.oos : (L.app_im_q != null ? {
                      n: L.n, im_q: L.app_im_q, lift_t_im: L.app_lift_t_im, im_need: L.app_im_need, im_lifts: L.app_im_lifts,
                      im_from: L.app_im_from, im_to: L.app_im_to } : null);
                    const SV = stretchView(src, sk.days || 90);
                    if (!SV) return null;
                    const who = act ? (RW.rule ? "Today's #1 research rule" : 'The retrained model')
                      : sk.ranker?.active ? 'The old way of picking the #1' : (peek ? 'Our #1 as stored' : 'Our #1 pick');
                    return (
                      <div className="mt-2 text-xs text-slate-300">
                        <span className="font-semibold text-slate-200">Separate stretches.</span>
                        {' '}Thousands of test calls can still be only a few separate stretches of market. {who}: {SV.text.charAt(0).toLowerCase() + SV.text.slice(1)}
                      </div>
                    );
                  })()}
                  {sk.luck.app_lift_w != null && sk.luck.winsor && (() => {
                    const L = Number(sk.luck.app_lift || 0), W = Number(sk.luck.app_lift_w), sh = sk.luck.app_top10_share;
                    const who = sk.ranker?.active ? 'the old way of picking the #1' : (peek ? 'the #1 as stored' : 'our #1 pick');
                    const pct = (v) => `${v >= 0 ? '+' : ''}${Math.round(v * 100)}%`;
                    const verdict = L > 0.002
                      ? (W >= 0.7 * L ? ' So the lead is broad, not a few lucky calls.'
                        : W < 0.5 * L ? ' So much of the lead comes from a handful of huge calls.' : '')
                      : '';
                    const nw = (sk.luck.clear_w || []).length;
                    return (
                      <div className="mt-2 text-xs text-slate-300">
                        <span className="font-semibold text-slate-200">Without the extremes.</span>
                        {' '}A few calls move more than 100% in {sk.days || 90} days, and a handful like that can carry an average.
                        {' '}With every result capped at the 1% extremes (below {pct(sk.luck.winsor.lo)} or above {pct(sk.luck.winsor.hi)}), {sk.luck.n ? `on the same ${Number(sk.luck.n).toLocaleString()} test calls ` : ''}{who} beats our average idea by {pts(W)} pts instead of {pts(L)} pts (t {Number(sk.luck.app_lift_w_t || 0).toFixed(1)}, counting each call as independent)
                        {sh != null && L > 0 ? `; its 10 best calls make ${Math.round(sh * 100)}% of its lead` : ''}.
                        {verdict}
                        {peek && peek.lift_w != null && Number(peek.lift || 0) > 0 && ` Rebuilt without the peek, capped it's ${pts(Number(peek.lift_w))} pts instead of ${pts(Number(peek.lift))} pts${peek.top10_share != null ? `, and its 10 best calls make ${Math.round(Number(peek.top10_share) * 100)}% of that lead` : ''}${Number(peek.top10_share) > 0.5 ? ', so without the peek a handful of calls carry most of it' : ''}.`}
                        {' '}Capped, and counting each call as independent, {nw} of {sk.luck.tries_ever} ways {nw === 1 ? 'clears' : 'clear'} the bar{sk.luck.app_t_nw != null ? '; the overlap count above is the stricter test' : ''}.
                      </div>
                    );
                  })()}
                  {(sk.luck.app_blocks?.blocks || []).length > 1 && (() => {
                    // "Does it hold every year?" (research._time_blocks, reporting only): the same test calls split into
                    // chronological stretches, cut on call dates. An edge ahead in only one stretch may be an episode.
                    const A = sk.luck.app_blocks, P = sk.luck.app_pit_blocks;
                    const K = A.n_blocks || A.blocks.length;
                    const mon = (d) => {
                      const [y, m] = String(d).split('-').map(Number);
                      return `${['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'][m - 1]} '${String(y).slice(2)}`;
                    };
                    const who = sk.ranker?.active ? 'the old way of picking the #1' : (peek ? 'the #1 as stored' : 'our #1 pick');
                    const nc = (sk.luck.clear || []).length, ns = (sk.luck.steady || []).length;
                    return (
                      <>
                      <div className="mt-2 text-xs text-slate-300">
                        <span className="font-semibold text-slate-200">Through time.</span>
                        {' '}Split into {K} stretches of about {Math.round(A.blocks.reduce((s, b) => s + b.n, 0) / K).toLocaleString()} calls each, {who} was ahead of our average idea in {A.pos_blocks} of {K}:
                        {' '}{A.blocks.map((b) => `${mon(b.from)}–${mon(b.to)} ${pts(b.lift)}`).join(', ')} pts.
                        {peek && P?.pos_blocks != null && ` Rebuilt without the peek, ahead in ${P.pos_blocks} of ${P.n_blocks || K}, latest stretch ${pts(P.last_block_lift || 0)} pts.`}
                        {nc > 0 && ` Of the ${nc} ${nc === 1 ? 'way' : 'ways'} that cleared the bar counting each call as independent, ${ns} ${ns === 1 ? 'was' : 'were'} ahead in at least ${sk.luck.steady_min || 3} of ${K} stretches.`}
                        {' '}A result ahead in only one or two stretches may be one good spell, not an edge. Each stretch is only a few months, so one weak stretch alone isn't a failure.
                      </div>
                      {fadeView(A) && (() => {
                        // "Is the edge fading?" (research._decay / _cusum_backtest, reporting only)
                        const F = fadeView(A), FP = peek ? fadeView(P) : null;
                        return (
                          <div className="mt-2 text-xs text-slate-300">
                            <span className="font-semibold text-slate-200">Is the lead fading?</span>
                            {' '}For {who}: {F.text}
                            {FP && ` Rebuilt without the peek: ${FP.value}.`}
                            {' '}Leads found in past data tend to shrink once they're in use (McLean & Pontiff, 2016), and a weak spell for the market can look the same. Reporting only: this never changes today's #1.
                          </div>
                        );
                      })()}
                      </>
                    );
                  })()}
                  {sk.luck.pbo?.pbo != null && (() => {
                    // "Would we have picked the winner?" (research.pbo, CSCV; Bailey, Borwein, Lopez de Prado & Zhu 2017).
                    // Reporting only: the gate never reads it.
                    const P = sk.luck.pbo, L = sk.luck.pbo_learned;
                    const label = (name) => name.replace(/\s*\((?:-?z_|vp|rvol|frog)[^)]*\)\s*$/, '');
                    const top = Object.entries(P.winners || {})[0];
                    const v = Number(P.pbo);
                    const verdict = v <= 0.1 ? ' That is low, so picking the best-looking way mostly picks something real.'
                      : v < 0.35 ? ' Better than a coin flip, but not proof the best-looking way is the best.'
                        : ' That is close to a coin flip, so the top of our leaderboard is mostly reshuffled luck.';
                    return (
                      <div className="mt-2 text-xs text-slate-300">
                        <span className="font-semibold text-slate-200">Would we have picked the winner?</span>
                        {' '}We cut the test calls into {P.n_blocks} stretches of time and tried all {P.n_splits} ways of using half of them to choose the best of {P.n_methods} ways to pick the #1{Number(sk.luck.tries_ever) > Number(P.n_methods)
                          ? (Number(sk.luck.tries_ever) - Number(P.n_methods) === 1
                            ? ` (the ${Number(sk.luck.tries_ever)} above minus the old #1 as scored with the peek; its rebuilt, no-peek version takes part)`
                            : ` (of the ${Number(sk.luck.tries_ever)} above: those with test calls in every stretch, leaving out the old #1 as scored with the peek)`)
                          : ''}.
                        {' '}The chosen one landed in the bottom half on the other half {Math.round(v * 100)}% of the time
                        {' '}(median {pts(Number(P.oos_lift_med || 0))} pts there; behind our average idea in {Math.round(Number(P.p_loss || 0) * 100)}% of tries).
                        {verdict}
                        {L?.pbo != null && (sk.ranker?.active
                          ? (RW.rule
                            ? ` Among just the ${L.n_methods} retrained models that compete with the rule now ordering the #1: ${Math.round(Number(L.pbo) * 100)}%.`
                            : ` Among just the ${L.n_methods} retrained models the new ranker chooses from: ${Math.round(Number(L.pbo) * 100)}%.`)
                          : ` Among just the ${L.n_methods} retrained models a new ranker would choose from (switched off: it hasn't passed its test against the way we pick today's #1): ${Math.round(Number(L.pbo) * 100)}%.`)}
                        {top && ` Chosen most often: “${label(top[0])}”, ${top[1]} of ${P.n_splits}.`}
                        {' '}Many of our ways are near-copies of each other, which makes this look better than it is, and each stretch is only a few months, so read it as a rough guide.
                      </div>
                    );
                  })()}
                  {sk.luck.composite?.n > 0 && sk.luck.composite.best_single && (() => {
                    // "Many weak signals, one vote" (research.composite_members / composite_summary; DeMiguel, Garlappi &
                    // Uppal 2009). Rules chosen on each fold's training calls only; reporting only, never today's #1.
                    const C = sk.luck.composite, B = C.best_single;
                    const label = (name) => name.replace(/\s*\((?:-?z_|vp|rvol|frog)[^)]*\)\s*$/, '');
                    const tOf = (x) => Number(x.lift_t_nw != null ? x.lift_t_nw : x.lift_t || 0);
                    const t = tOf(C), tb = tOf(B), tm = Number(C.median_single_t || 0);
                    const nw = C.lift_t_nw != null ? ', counting overlap honestly' : '';
                    const kept = Object.entries(C.members || {}).slice(0, 3);
                    const verdict = t > tb
                      ? ' Steadier than any single way, a sign that combining them beats betting on one.'
                      : t > tm
                        ? ' Better than the typical single way but short of the best one, so averaging hasn\'t added an edge of its own yet.'
                        : ' No better than a typical single way, so for now averaging adds nothing.';
                    return (
                      <div className="mt-2 text-xs text-slate-300">
                        <span className="font-semibold text-slate-200">Many weak signals, one vote.</span>
                        {' '}Instead of betting on whichever way looks best, we also tried a plain average of the ways that looked good beforehand: for each of the {C.folds} test periods, using only calls made 90+ days before it, up to {C.max} ways with a lead of t {Number(C.min_t).toFixed(0)} or more, near-copies dropped, no fitted weights.
                        {' '}On the same {Number(C.n).toLocaleString()} test calls it beats our average idea by {pts(Number(C.lift || 0))} pts (t {t.toFixed(1)}{nw}){C.pos_blocks != null ? `, ahead in ${C.pos_blocks} of ${C.n_blocks} stretches` : ''}.
                        {' '}The typical single way scores t {tm.toFixed(1)}; the best, “{label(B.name)}”, t {tb.toFixed(1)}{B.pos_blocks != null ? ` (ahead in ${B.pos_blocks} of ${B.n_blocks || C.n_blocks})` : ''}. The average beat {C.beats_singles} of {C.singles} single ways.
                        {verdict}
                        {kept.length > 0 && ` Kept most often: ${kept.map(([n, k]) => `“${label(n)}” (${k} of ${C.folds})`).join(', ')}.`}
                        {C.fallback_folds > 0 && ` In ${C.fallback_folds} of ${C.folds} periods no way qualified, so it used our own #1 rebuilt without the peek.`}
                        {' '}Reporting only: it doesn't pick today's #1.
                      </div>
                    );
                  })()}
                  {(sk.luck.is_new || []).length > 0 && (() => {
                    // "Is it new?" (research.is_new, reporting only): does the strongest other way pick a different #1
                    // from ours, and is it ahead on the calls where it does? Compared with our #1 rebuilt without the peek.
                    const rows = sk.luck.is_new.filter((x) => x.same_as_app != null);
                    if (!rows.length) return null;
                    const label = (name) => name.replace(/\s*\((?:-?z_|vp|rvol|frog)[^)]*\)\s*$/, '');
                    const tOf = (x) => (x.lift_diff_t_nw != null ? x.lift_diff_t_nw : x.lift_diff_t);
                    const [b, ...rest] = rows;
                    const ours = sk.ranker?.active ? 'the old way of picking the #1' : 'ours';
                    const enough = Number(b.n_diff || 0) >= 100 && b.lift_diff != null;
                    const t = Number(tOf(b) || 0);
                    const verdict = !enough
                      ? ' Too few disagreements to judge yet.'
                      : t >= 2 ? " That's a sign it adds something our ranking doesn't already have, though one result isn't proof."
                        : Number(b.same_as_app) >= 0.5 ? ' So for now it mostly re-describes what the app already does.'
                          : " Where they disagree it isn't reliably better, so it isn't yet adding something new.";
                    return (
                      <div className="mt-2 text-xs text-slate-300">
                        <span className="font-semibold text-slate-200">New, or the app restated?</span>
                        {' '}The strongest other way we tested, “{label(b.name)}”, picks the same #1 as {ours}{peek ? ' (rebuilt without the peek)' : ''} on {Math.round(Number(b.same_as_app) * 100)}% of test calls.
                        {enough
                          ? <> On the {Number(b.n_diff).toLocaleString()} calls where they pick differently, its #1 {Number(b.lift_diff) >= 0 ? 'is ahead of' : 'trails'} {sk.ranker?.active ? 'the old way' : 'ours'} by {pts(Math.abs(Number(b.lift_diff))).replace('+', '')} pts (t {t.toFixed(1)}{b.lift_diff_t_nw != null ? ', counting overlap honestly' : ''}).</>
                          : <> They pick differently on only {Number(b.n_diff || 0).toLocaleString()} calls.</>}
                        {verdict}
                        {rest.length > 0 && <> Next strongest: {rest.map((x) => `“${label(x.name)}” agrees ${Math.round(Number(x.same_as_app) * 100)}% of the time`).join('; ')}.</>}
                      </div>
                    );
                  })()}
                  {(() => {
                    // "Does anything add to today's rule?" (research.vs_live, reporting only): the other ways set against
                    // the rule ranker v2 uses now, not the old app's #1. Shown only while that rule orders the live #1.
                    const A = sk.ranker?.active && sk.ranker?.kind === 'rule' ? addsToLiveView(sk.luck.vs_live) : null;
                    if (!A) return null;
                    return (
                      <div className="mt-2 text-xs text-slate-300" data-testid="adds-to-live">
                        <span className="font-semibold text-slate-200">Does anything add to today’s rule?</span>
                        {' '}{A.lead}{A.blend}{A.verdict}{A.rest}{A.honest}
                      </div>
                    );
                  })()}
                  {(() => {
                    // "Longs and shorts separately" (research.by_direction, reporting only): today's rule on bullish and
                    // bearish calls apart. Shown only while a fixed rule orders the live #1 and the run has the split.
                    const D = sk.ranker?.active && sk.ranker?.kind === 'rule' ? longsShortsView(sk.luck.by_dir) : null;
                    if (!D) return null;
                    return (
                      <div className="mt-2 text-xs text-slate-300" data-testid="longs-shorts">
                        <span className="font-semibold text-slate-200">Longs and shorts apart?</span>
                        {' '}{D.text}
                      </div>
                    );
                  })()}
                  </>)}
                  <div className="mt-1 text-[11px] text-slate-500">One lucky backtest is easy to show off. We show how many we ran.</div>
                </div>
              )}
              {(() => {
                // "Does it hold up in real time?" (research.realtime_store, reporting only): each way that cleared the
                // bar on practice calls, scored again on calls made in real time (no hindsight, no survivor-only list).
                const V = realtimeView(sk.realtime, 5, d?.forward?.by_days);
                if (!V) return null;
                const SV = skewView(sk.skew);
                const YV = yardstickView(sk.realtime, V.rows.map((r) => r.name));
                const hs = [...V.horizons].reverse();  // longest first, next to the practice column
                const cell = (x) => (x?.missing ? <span className="text-slate-500">not saved yet</span> : x?.lift == null ? <span className="text-slate-500">–</span> : (
                  <span className={!x.plain && !x.floored && x.t != null && Math.abs(x.t) >= 2 ? (x.lift > 0 ? 'text-green-400' : 'text-rose-400') : 'text-slate-200'}>
                    {pts(x.lift)}{x.t != null ? <span className="text-slate-500"> t {x.t.toFixed(1)}{x.floored ? '*' : ''}</span> : null}
                  </span>
                ));
                const cols = `grid gap-2 ${hs.length > 1 ? 'grid-cols-3' : 'grid-cols-2'}`;
                return (
                  <div className="mt-3 rounded-xl border border-slate-700/70 bg-slate-800/50 p-3">
                    <div className="text-[11px] font-medium text-slate-300">Does it hold up in real time?</div>
                    <p className="mt-1 text-xs text-slate-300">
                      Every number above comes from practice calls, written in autumn 2026 with hindsight and dated back to 2023–2026, on companies that still trade today.
                      {V.survivor ? ` ${V.survivor}` : ''}
                      {' '}Companies that fail tend to be small, risky or thinly traded, so ways that favour those stocks look better here than they would have.
                    </p>
                    <p className="mt-2 text-xs text-slate-300">
                      Calls made in real time have neither problem. Our strongest ways on practice calls, scored again on them
                      {' '}({hs.map((h) => `${Number(h.n).toLocaleString()} graded ${h.d} days on`).join(', ')}):
                    </p>
                    <div className="mt-2 rounded-lg bg-slate-900/60 p-2.5">
                      <div className={`${cols} text-[10px] text-slate-500`}>
                        <span>Practice, {sk.realtime.practice_days || 90} days</span>
                        {hs.map((h) => <span key={h.d}>Real time, {h.d} days</span>)}
                      </div>
                      <ul className="mt-1 divide-y divide-slate-800">
                        {V.rows.map((r) => (
                          <li key={r.name} className="py-1.5">
                            <div className="text-xs text-slate-200">
                              {r.label}
                              {r.cleared && <span className="ml-1.5 rounded bg-slate-700/70 px-1 py-px text-[10px] text-slate-300">cleared the bar</span>}
                            </div>
                            <div className={`${cols} mt-0.5 text-[11px] tabular-nums`}>
                              {cell({ lift: r.practice, t: r.practiceT, plain: true })}
                              {hs.map((h) => <span key={h.d}>{cell(r.byDays[h.d])}</span>)}
                            </div>
                          </li>
                        ))}
                      </ul>
                      <div className="mt-1 text-[10px] text-slate-500">
                        Points ahead of our average idea for the same call (the average of all its ideas, the #1 included). Real-time t is the more cautious of two counts (each call alone, or calls made close together grouped).
                        {V.floored && ' * Too few call days to measure how much calls made close together overlap, so this t counts every call as independent, which if anything overstates how sure we can be.'}
                        {V.shown && ` ${V.shown}`}
                        {V.missing > 0 && ` ${V.missing} of ${V.total} ways read numbers that real-time calls didn't save yet ("not saved yet"), so they can't be scored there until those are filled in.`}
                      </div>
                    </div>
                    <p className="mt-2 text-xs text-slate-300">
                      {V.sameSign.m > 0 && `So far ${V.sameSign.k} of ${V.sameSign.m} ways point the same way on real-time calls (${V.main.d} days) as on practice calls. `}
                      {V.verdict}
                    </p>
                    {SV && (
                      <div className="mt-2 rounded-lg bg-slate-900/60 p-2.5">
                        <div className="text-[11px] font-medium text-slate-300">Same inputs as in testing?</div>
                        <p className="mt-1 text-xs text-slate-300">{SV.intro}</p>
                        <p className="mt-1 text-xs text-slate-300">{SV.result}{SV.session}</p>
                        {SV.top1 && <p className="mt-1 text-xs text-slate-300">{SV.top1}</p>}
                        <div className="mt-1 text-[10px] text-slate-500">Checked once a day on a fresh random sample; “differed” means off by more than 1% of that input's usual spread across ideas.</div>
                      </div>
                    )}
                    {YV && (
                      <div className="mt-2 rounded-lg bg-slate-900/60 p-2.5">
                        <div className="text-[11px] font-medium text-slate-300">Same yardstick?</div>
                        <p className="mt-1 text-xs text-slate-300">{YV.intro}</p>
                        <p className="mt-1 text-xs text-slate-300">{YV.result}{YV.spread ? ` ${YV.spread}` : ''}</p>
                        <div className="mt-1 text-[10px] text-slate-500">
                          {YV.fill ? `${YV.fill} ` : ''}The table above keeps the price-only grade; this is a check on it.
                        </div>
                      </div>
                    )}
                    <div className="mt-1 text-[11px] text-slate-500">Reporting only: this never changes today's #1. Learned models aren't listed; each is checked on real-time calls separately before it can go live.</div>
                  </div>
                );
              })()}
              {sk.ranker?.active && sk.ranker.oos?.n > 0 && (() => {
                const r = sk.ranker, o = r.oos, old = r.old || {}, pit = r.old_pit;
                // "Smarter" only when it out-scores the old way's stored numbers; those carry look-ahead on practice
                // calls (d856c72), so when they look better we say why and show the old way rebuilt without it.
                const ahead = (o.lift || 0) >= (old.lift || 0) && (o.beat || 0) >= (old.beat || 0);
                // A fixed research rule (research.rule_candidates): nothing trained, but chosen after many tries, so it
                // went live only after the stricter bar and real-time calls (r.live, research.live_check with need=).
                const lv = r.live && r.live.candidate === r.model && r.live.n > 0 ? r.live : null;
                const gate = ruleGateText(o, sk.luck); // the rule's bar as research.rule_candidates applies it, and today's standing
                const head = RW.rule ? 'New: a research rule picks the #1' : (ahead ? 'New: a smarter #1 pick' : 'Updated #1 pick');
                return (
                <div className="mt-3 rounded-xl border border-green-500/30 bg-green-500/10 p-3">
                  <div className="text-[11px] font-medium text-green-300">{head} · {RW.dated} {new Date(r.since).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })}</div>
                  <div className="mt-1 text-xs text-slate-200">
                    Tested on {Number(o.n).toLocaleString()} past calls it never saw: its #1 pick beat the S&P {Math.round(o.beat * 100)}% of the time
                    and beat our average idea by {pts(o.lift)} pts.
                    {ahead || !pit?.n
                      ? <> The old way: {Math.round((old.beat || 0) * 100)}% and {pts(old.lift || 0)} pts.</>
                      : <> The old way scores {Math.round((old.beat || 0) * 100)}% and {pts(old.lift || 0)} pts as stored, but on practice calls that score peeked at results that came later; rebuilt without the peek it's {Math.round((pit.beat || 0) * 100)}% and {pts(pit.lift || 0)} pts.</>}
                    {sk.ranker.risk_check && sk.ranker.oos.beat_adj != null && (
                      <> Adjusted for risk (each stock's beta), the new #1 beat a risk-matched S&P {Math.round(sk.ranker.oos.beat_adj * 100)}% of the time, {pts(sk.ranker.oos.lift_adj)} pts ahead of our average idea.</>
                    )}
                    {' '}The numbers above update as new calls get graded.
                  </div>
                  {RW.rule && (
                    <div className="mt-2 text-xs text-slate-300">
                      <span className="font-semibold text-slate-200">Not a trained model.</span>
                      {' '}Today's #1 is ordered by one fixed rule from our research list{RW.label ? <>, “{RW.label}”</> : ''}, with nothing fitted to past results.
                      {' '}{gate.need}
                      {gate.now && <> {gate.now}</>}
                      {lv && lv.ours != null && lv.app != null && (
                        <> On {Number(lv.n).toLocaleString()} real-time calls{lv.days ? `, ${lv.days} days after each` : ''} (it needs {Number(lv.needed || 0).toLocaleString()}), its #1 did {pts(lv.ours)} pts vs the S&P 500 on average; the old way's #1 did {pts(lv.app)} pts on the same calls.{liveCountNote(lv) ? <> {liveCountNote(lv)}</> : null}</>
                      )}
                      {' '}It has no confidence badge: that test is run for trained models only.
                    </div>
                  )}
                  {RW.rule && lv && settledLine(lv) && (
                    <div className="mt-2 text-xs text-slate-300">
                      <span className="font-semibold text-slate-200">{settledLine(lv).head}</span> {settledLine(lv).text}
                    </div>
                  )}
                  {fadeView(o) && (
                    <div className="mt-2 text-xs text-slate-300">
                      <span className="font-semibold text-slate-200">Is its lead fading?</span> {fadeView(o).text}
                      {fadeView(pit?.n ? pit : old) ? ` The old way${pit?.n ? ', rebuilt without the peek,' : ''} on the same test calls: ${fadeView(pit?.n ? pit : old).value}.` : ''}
                    </div>
                  )}
                </div>
                );
              })()}
            </div>
          );
        })()}

        {d?.skill?.ranker?.confidence?.high?.n > 0 && (() => {
          const c = d.skill.ranker.confidence, pts = (v) => `${v >= 0 ? '+' : ''}${(Math.round((v || 0) * 1000) / 10).toFixed(1)}`;
          const top = Math.max(...['high', 'mid', 'low'].map((k) => Math.abs(c[k]?.lift || 0)), 0.005);
          const rows = [['high', 'Most confident'], ['mid', 'In between'], ['low', 'Least confident']];
          // Same rule as research.confidence_backed: the badge is shown only while the top third beats the bottom one.
          const backed = c.low?.n > 0 && (c.high?.lift || 0) > (c.low?.lift || 0);
          const noisy = ['high', 'mid', 'low'].every((k) => Math.abs(c[k]?.lift_t_nw ?? c[k]?.lift_t ?? 0) < 2);
          return (
            <div className="mt-2.5 rounded-2xl border border-slate-700/70 bg-slate-900/70 p-4">
              <div className="text-[11px] text-slate-400 font-semibold">When the AI is most sure · tested on past calls it never saw</div>
              <div className="mt-2 space-y-1.5">
                {rows.map(([k, label]) => (
                  <div key={k} className="flex items-center gap-3 text-sm">
                    <span className="w-32 text-slate-300">{label}</span>
                    <div className="flex-1 h-2 rounded-full bg-slate-800 overflow-hidden">
                      <div className={`h-full ${k === 'high' ? 'bg-green-500' : 'bg-blue-500/70'}`} style={{ width: `${Math.max(0, Math.min(100, (c[k]?.lift || 0) / top * 100))}%` }} />
                    </div>
                    <span className="w-16 text-right font-bold tabular-nums">{pts(c[k]?.lift)} pts</span>
                  </div>
                ))}
              </div>
              <p className="mt-3 text-xs text-slate-400">How much the #1 pick beat the average idea for the same belief over 90 days (points of return vs the S&P 500), split into thirds by how far its score stood out from that belief's other ideas.{c.basis === 'app, no look-ahead' ? " Scored the way it stood on each call's date, without the peek described above." : ''}</p>
              {backed
                ? <p className="mt-2 text-xs text-slate-400">Each #1 pick shows its confidence; live results by confidence appear in the forward test below once its calls are graded.</p>
                : <p className="mt-2 text-xs text-slate-300">So far, more sure has not meant better: the most confident third did {pts(c.high?.lift)} pts, the least confident {pts(c.low?.lift)} pts{noisy ? ', and none of these gaps is clear of luck' : ''}. So the #1 pick shows no confidence badge until the test backs it up.</p>}
              {!d.skill.ranker.active && d.skill.ranker.old_pit?.n > 0 && c.basis !== 'app, no look-ahead' && (
                <p className="mt-2 text-xs text-slate-400">This uses the #1's score as stored, which peeked at later results on practice calls (see the catch above), so these gaps are likely too big too.</p>
              )}
            </div>
          );
        })()}

        {d?.forward?.by_days && Object.keys(d.forward.by_days).length > 0 && (() => {
          const f = d.forward, pts = (v) => { const x = (Math.round((v || 0) * 1000) / 10).toFixed(1); return x === '-0.0' || x === '0.0' ? '0.0' : `${v > 0 ? '+' : ''}${x}`; };
          const day = (iso, plus = 0) => { const t = new Date(`${iso}T12:00:00Z`); t.setUTCDate(t.getUTCDate() + plus); return t.toLocaleDateString('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' }); };
          // Luck is judged on the overlap-honest t (calls made the same days share the same market moves), the
          // same way the scorecard above counts overlap; lift_t (every call independent) is the fallback.
          const tv = (r) => Number(r.lift_t_nw ?? r.lift_t ?? 0);
          // When the overlap couldn't be measured (overlap_floor), the t shown is the every-call-independent one, which
          // can only flatter the result (see the note below the boxes), so it never earns "unlikely to be luck".
          const floored = (r) => Boolean(r.overlap_floor) && Math.abs(tv(r)) >= 2;
          const sure = (r) => Math.abs(tv(r)) >= 2 && !r.overlap_floor;
          const cols = { 1: 'grid-cols-1', 2: 'grid-cols-2' }[Object.keys(f.by_days).length] || 'grid-cols-3';
          const lastDays = Object.keys(f.by_days).map(Number).sort((x, y) => y - x)[0];
          const last = f.by_days[String(lastDays)];
          const confDays = Object.keys(f.by_confidence || {}).map(Number).sort((x, y) => y - x)[0];
          const conf = confDays ? f.by_confidence[String(confDays)] : null;
          return (
            <div className="mt-2.5 rounded-2xl border border-slate-700/70 bg-slate-900/70 p-4">
              <div className="text-[11px] text-slate-400 font-semibold">Live forward test · real-time calls since {f.since ? day(f.since) : '—'}</div>
              <div className={`mt-2 grid ${cols} gap-2`}>
                {Object.entries(f.by_days).map(([days, r]) => (
                  <div key={days} className="rounded-xl bg-slate-800/60 p-2.5">
                    <div className="text-[11px] font-semibold text-slate-300">After {days} days</div>
                    <div className="text-[11px] text-slate-500">{Number(r.beliefs).toLocaleString()} calls</div>
                    <div className="mt-1 text-lg font-extrabold tabular-nums">{Math.round(r.top_beat * 100)}%</div>
                    <div className="text-[11px] text-slate-400">#1 beat the S&P</div>
                    <div className={`text-xs font-bold tabular-nums mt-1 ${r.lift > 0 && sure(r) ? 'text-green-400' : 'text-slate-300'}`}>{pts(r.lift)} pts vs our average idea</div>
                    <div className="text-[10px] text-slate-500">{sure(r) ? `unlikely to be luck (t ${tv(r).toFixed(1)})` : floored(r) ? `could still be luck (t ${tv(r).toFixed(1)} if every call were independent)` : `could still be luck (t ${tv(r).toFixed(1)})`}</div>
                  </div>
                ))}
              </div>
              {(() => { const who = forwardWho(d.skill, f); return who ? <p className="mt-2 text-[11px] text-slate-400">{who}</p> : null; })()}
              {last && last.lift_t_nw != null && last.days > 0 && (
                last.overlap_floor ? (
                  // The overlap couldn't be measured (too few call days inside one window): never claim the calls are
                  // all independent; say the t shown is the plain one and can only flatter the result.
                  <p className="mt-2 text-[11px] text-slate-400">
                    The luck check counts overlap: calls made close together ride the same market and news. These {Number(last.beliefs).toLocaleString()} calls were made on only {last.days} {last.days === 1 ? 'day' : 'days'}, too few to measure that overlap yet, so after {lastDays} days the t of {Number(last.lift_t_nw).toFixed(1)} counts every call as independent, which if anything overstates how sure we can be. We say "unlikely to be luck" at t 2 or more.
                  </p>
                ) : (
                <p className="mt-2 text-[11px] text-slate-400">
                  The luck check counts overlap: these {Number(last.beliefs).toLocaleString()} calls were made on {last.days} {last.days === 1 ? 'day' : 'days'}, and calls made close together ride the same market and news, so after {lastDays} days they're worth about {Number(last.n_eff ?? last.beliefs).toLocaleString()} independent calls.
                  {' '}Counted that way t is {Number(last.lift_t_nw).toFixed(1)} ({Number(last.lift_t || 0).toFixed(1)} if every call were independent); we say "unlikely to be luck" at t 2 or more.
                </p>
                )
              )}
              {last && (() => { const SV = stretchView(last, lastDays); return SV ? <p className="mt-2 text-[11px] text-slate-400">{SV.text}</p> : null; })()}
              {conf && (
                <div className="mt-3">
                  <div className="text-[11px] text-slate-400">By the #1 pick's confidence, after {confDays} days (vs our average idea)</div>
                  <div className="mt-1 grid grid-cols-3 gap-2 text-center">
                    {[['high', 'High'], ['medium', 'Medium'], ['low', 'Low']].map(([k, label]) => (
                      <div key={k} className="rounded-lg bg-slate-800/60 py-1.5">
                        <div className="text-[11px] text-slate-400">{label}</div>
                        <div className="text-sm font-bold tabular-nums">{conf[k] ? `${pts(conf[k].lift)} pts` : '—'}</div>
                        <div className="text-[10px] text-slate-500">{conf[k] ? `${conf[k].beliefs} calls` : 'none yet'}</div>
                      </div>
                    ))}
                  </div>
                  {/* The split covers only calls made since confidence labels began, so it doesn't add up to the
                      headline above. Say which calls, what they total, and that groups this small can't beat luck yet. */}
                  {conf.all && (() => {
                    const head = f.by_days[String(confDays)];
                    const groups = ['high', 'medium', 'low'].filter((k) => conf[k]);
                    const clear = groups.filter((k) => sure(conf[k]));
                    const flat = groups.filter((k) => floored(conf[k]));
                    // A group whose overlap couldn't be measured is named with its plain t, not called clear of luck.
                    const flatTxt = flat.length === 0 ? ''
                      : ` ${flat.map((k) => `${k[0].toUpperCase()}${k.slice(1)} reads t ${tv(conf[k]).toFixed(1)}`).join(', ')} only if every call were independent: ${flat.length === 1 ? 'its' : 'their'} overlap couldn't be measured yet, so that can overstate how sure we can be. ${groups.length > 1 ? ` With ${groups.length} groups, one reaching t 2 by chance isn't rare either.` : ''}`;
                    return (
                      <p className="mt-2 text-[11px] text-slate-400">
                        {head && conf.all.beliefs < head.beliefs
                          ? `Confidence labels began ${f.confidence_since ? `on ${day(f.confidence_since)}` : 'later'}, so this split covers only the ${conf.all.beliefs.toLocaleString()} graded calls that carry one, not all ${head.beliefs.toLocaleString()}. `
                          : ''}
                        On those calls together the #1 did {pts(conf.all.lift)} pts vs our average idea{head && conf.all.beliefs < head.beliefs ? `, against ${pts(head.lift)} pts on all ${head.beliefs.toLocaleString()}` : ''}.
                        {' '}{clear.length === 0
                          ? `No group is clear of luck yet (each needs t 2 or more, with calls made the same days counted together), so read the split as a first look.${flatTxt}`
                          : `Clear of luck so far: ${clear.map((k) => `${k} ${tv(conf[k]) > 0 ? 'ahead' : 'behind'} (t ${tv(conf[k]).toFixed(1)})`).join(', ')}${clear.length < groups.length ? '; the rest could still be luck' : ''}.${flatTxt}`}
                      </p>
                    );
                  })()}
                </div>
              )}
              <p className="mt-3 text-xs text-slate-400">
                No hindsight here: these calls were made before the outcome existed. Early numbers swing a lot; the 90-day result, the one the scorecard above uses, counts most
                {!f.by_days['90'] && f.since ? `. The first live calls reach 90 days on ${day(f.since, 91)}.` : '.'}
              </p>
              {(() => {
                const BM = betaMatchView(f.by_days);
                return BM && (
                  <div className="mt-3 border-t border-slate-700/70 pt-3 text-[11px] text-slate-400">
                    <div className="text-sm font-bold text-white">Is it just market risk?</div>
                    <p className="mt-1">A stock with a beta of 1.5 tends to move 1.5% when the S&amp;P moves 1%, so leaning on jumpy or calm stocks can look like skill. Here each idea is set against the S&amp;P at its own beta instead. The lead (the #1 over our average idea) is in points:</p>
                    <table className="mt-2 w-full text-left tabular-nums">
                      <thead><tr className="align-bottom text-slate-500">
                        <th className="py-0.5 pr-2 font-normal">After</th><th className="pr-2 font-normal">S&amp;P, average</th><th className="pr-2 font-normal">Beta, #1 / avg</th><th className="pr-2 font-normal">Lead as graded</th><th className="font-normal">Lead matched</th>
                      </tr></thead>
                      <tbody className="text-slate-200">
                        {BM.rows.map((r) => (
                          <tr key={r.days}><td className="whitespace-nowrap py-0.5 pr-2">{r.days} days</td><td className="pr-2">{r.spy}</td><td className="whitespace-nowrap pr-2">{r.beta} / {r.betaAvg}</td><td className="pr-2">{r.before}</td><td className="font-bold">{r.after}</td></tr>
                        ))}
                      </tbody>
                    </table>
                    {BM.verdicts.map((t) => <p key={t} className="mt-2">{t}</p>)}
                    <p className="mt-2">Before trading costs.{BM.cover} It allows for market risk only{tiltMatchView(f.by_days) ? '; size and the past year’s trend are next' : ', not for leaning on small, cheap or recently rising stocks'}. <Link to="/methods#beta" className="text-slate-300 underline">How it's worked out</Link></p>
                  </div>
                );
              })()}
              {(() => {
                // "Is it just size or trend?" (tiltmatch.py, reporting only): each idea against stocks of its size and
                // past-year return that our calls named the same day (a characteristic-matched benchmark).
                const TM = tiltMatchView(f.by_days);
                return TM && (
                  <div className="mt-3 border-t border-slate-700/70 pt-3 text-[11px] text-slate-400">
                    <div className="text-sm font-bold text-white">Is it just size or the past year's trend?</div>
                    <p className="mt-1">Over the decades small companies have tended to beat big ones, and stocks that rose over the past year to keep rising for a while, so a #1 that leans on them can look like skill. Here each idea is set against stocks of its size and past-year return that our calls named the same day: we split that day's stocks into thirds by size, each third into thirds by past-year return, and take its group's average return. The lead (the #1 over our average idea) is in points:</p>
                    <table className="mt-2 w-full text-left tabular-nums">
                      <thead><tr className="align-bottom text-slate-500">
                        <th className="py-0.5 pr-2 font-normal">After</th><th className="pr-2 font-normal">Size bet, #1 / avg</th><th className="pr-2 font-normal">Trend bet, #1 / avg</th><th className="pr-2 font-normal">Lead as graded</th><th className="font-normal">Lead matched</th>
                      </tr></thead>
                      <tbody className="text-slate-200">
                        {TM.rows.map((r) => (
                          <tr key={r.days}><td className="whitespace-nowrap py-0.5 pr-2">{r.days} days</td><td className="whitespace-nowrap pr-2">{r.size}</td><td className="whitespace-nowrap pr-2">{r.trend}</td><td className="pr-2">{r.before}</td><td className="font-bold">{r.after}</td></tr>
                        ))}
                      </tbody>
                    </table>
                    <p className="mt-2">{TM.leans} A bet is where the stock ranks among that day's, from −50 to +50, counted + when the call rides it (bullish on a bigger company or a past winner, bearish on a smaller one or a past loser).</p>
                    {TM.verdicts.map((t) => <p key={t} className="mt-2">{t}</p>)}
                    <p className="mt-2">Before trading costs.{TM.cover} Size is dollars traded a day, which goes closely with company size. Value (cheap or dear on earnings) isn't in our data, so it isn't matched. <Link to="/methods#tilts" className="text-slate-300 underline">How it's worked out</Link></p>
                  </div>
                );
              })()}
              {(() => {
                // Head to head (research.ranker_vs_app, reporting only): on calls the live rule ordered, its #1 against the
                // #1 the app's own score would have shown on the same call.
                const HH = headToHeadView(d?.skill?.realtime);
                return HH && (
                  <div className="mt-3 border-t border-slate-700/70 pt-3 text-[11px] text-slate-400">
                    <div className="text-sm font-bold text-white">Did the rule beat the old #1?</div>
                    <p className="mt-1">A fixed research rule now picks which idea is #1. On each call it ordered we also keep the idea our old way would have put first, so the two can be graded on the same call, same day, same market.</p>
                    {HH.pending ? <p className="mt-2">{HH.pending}</p> : (<>
                      <table className="mt-2 w-full text-left tabular-nums">
                        <thead><tr className="align-bottom text-slate-500">
                          <th className="py-0.5 pr-2 font-normal">After</th><th className="pr-2 font-normal">Calls</th><th className="pr-2 font-normal">Same #1</th><th className="pr-2 font-normal">Rule vs old, pts</th><th className="font-normal">Where they differ: calls · pts</th>
                        </tr></thead>
                        <tbody className="text-slate-200">
                          {HH.rows.map((r) => (
                            <tr key={r.days}><td className="whitespace-nowrap py-0.5 pr-2">{r.days} days</td><td className="pr-2">{r.calls}</td><td className="pr-2">{r.same}</td><td className="pr-2 font-bold">{r.gap}</td><td>{r.differ}</td></tr>
                          ))}
                        </tbody>
                      </table>
                      {HH.verdicts.map((t) => <p key={t} className="mt-2">{t}</p>)}
                      <p className="mt-2">Points of return vs the S&amp;P, before costs; calls where both picked the same idea count as 0.{HH.why}{HH.leftText} A separate 30-day check can switch the rule off on its own if it falls behind. <Link to="/methods#h2h" className="text-slate-300 underline">How it's worked out</Link></p>
                    </>)}
                  </div>
                );
              })()}
              {(() => {
                const AC = afterCostsView(f.by_days);
                return AC && (
                  <div className="mt-3 border-t border-slate-700/70 pt-3 text-[11px] text-slate-400">
                    <div className="text-sm font-bold text-white">After trading costs</div>
                    <p className="mt-1">The numbers above are before costs. A real trade buys at the ask and sells at the bid, so each idea pays its stock's quoted gap once, there and back. The lead (the #1 over our average idea) is in points:</p>
                    <table className="mt-2 w-full text-left tabular-nums">
                      <thead><tr className="align-bottom text-slate-500">
                        <th className="py-0.5 pr-2 font-normal">After</th><th className="pr-2 font-normal">#1's cost</th><th className="pr-2 font-normal">Avg idea's cost</th><th className="pr-2 font-normal">Lead before</th><th className="font-normal">Lead after</th>
                      </tr></thead>
                      <tbody className="text-slate-200">
                        {AC.rows.map((r) => (
                          <tr key={r.days}><td className="whitespace-nowrap py-0.5 pr-2">{r.days} days</td><td className="pr-2">{r.cost}</td><td className="pr-2">{r.costAvg}</td><td className="pr-2">{r.before}</td><td className="font-bold">{r.after}</td></tr>
                        ))}
                      </tbody>
                    </table>
                    <p className="mt-2">{AC.verdict}</p>
                    <p className="mt-2">{AC.typical}{AC.cover} Commissions, borrowing shares for bearish ideas and moving the price aren't in it. <Link to="/methods#costs" className="text-slate-300 underline">How it's measured</Link></p>
                  </div>
                );
              })()}
              {(() => {
                const RV = recordView(f.by_days);
                return RV && (
                  <div className="mt-3 border-t border-slate-700/70 pt-3 text-[11px] text-slate-400">
                    <div className="text-sm font-bold text-white">Check it yourself</div>
                    <p className="mt-1">Every call behind these boxes, in a file any spreadsheet opens: what was called and when, the #1 idea, the day it was graded, its return and the S&amp;P's. Check any row against public prices, or add up the columns. You should get:</p>
                    <table className="mt-2 w-full text-left tabular-nums">
                      <thead><tr className="text-slate-500">
                        <th className="py-0.5 font-normal">After</th><th className="pr-2 font-normal">Calls</th><th className="font-normal">#1 beat S&amp;P</th><th className="font-normal">#1 vs S&amp;P</th><th className="font-normal">vs avg idea</th>
                      </tr></thead>
                      <tbody className="text-slate-200">
                        {RV.rows.map((r) => (
                          <tr key={r.days}><td className="py-0.5 pr-2">{r.days} days</td><td className="pr-2">{r.calls}</td><td>{r.beat}</td><td>{r.avg}</td><td>{r.lead}</td></tr>
                        ))}
                      </tbody>
                    </table>
                    <a href={`${API_BASE}/v4/record.csv`} target="_blank" rel="noopener noreferrer" className="mt-2 inline-block rounded-xl border border-slate-600 px-3 py-2 text-xs font-semibold text-slate-100 hover:bg-slate-800">Download the calls (CSV)</a>
                    <p className="mt-2">{RV.leftText} Calls made close together ride the same market, so thousands of rows are far fewer independent tests. <Link to="/methods#csv" className="text-slate-300 underline">What each column means</Link></p>
                  </div>
                );
              })()}
            </div>
          );
        })()}

        <BrainLineages data={d?.lineages} ago={ago} now={now} ranker={d?.skill?.ranker} />

        {d?.trendlab?.results?.MuLine && (() => {
          const t = d.trendlab, rows = ['MuLine', 'ALMA', '20-day average'].filter((k) => t.results[k]);
          const best = (key) => Math.min(...rows.map((k) => t.results[k][key]));
          // Say the gaps in numbers: a 0.2-day head start with the same median lag is "about as fast", not "sooner".
          const m = t.results.MuLine, a = t.results.ALMA;
          // Gaps of the numbers as shown in the table (one decimal): 18.3 vs 15.4 reads "2.9 fewer", not 3.0 from 18.32 - 15.37.
          const r1 = (v) => Math.round(v * 10) / 10;
          const lag = a ? r1(a.avg_lag) - r1(m.avg_lag) : 0, fal = a ? r1(a.false_per_year) - r1(m.false_per_year) : 0;
          const same = Math.abs(lag) < 0.5;
          const speed = !a ? '' : same
            ? `MuLine turned about as fast as ALMA (${m.avg_lag.toFixed(1)} vs ${a.avg_lag.toFixed(1)} days late on average${m.median_lag === a.median_lag ? `, the same ${m.median_lag}-day median` : ''})`
            : `MuLine turned ${Math.abs(lag).toFixed(1)} days ${lag > 0 ? 'sooner' : 'later'} than ALMA on average`;
          const noise = !a ? '' : Math.abs(fal) < 0.5
            ? 'about as many false turns'
            : `${Math.abs(fal).toFixed(1)} ${fal > 0 ? 'fewer' : 'more'} false turns a year`;
          const verdict = a ? `${speed}, with ${noise}.${t.verdict_vs_alma === 'quicker and calmer' ? '' : ' Still tuning.'}` : '';
          return (
            <>
              <h2 className="mt-8 text-xl font-extrabold">MuLine vs the classics</h2>
              <p className="mt-1 text-sm text-slate-400">
                MuLine is our own trend line. We raced it against two well-known ones on {t.stocks} real stock histories:
                how many days after a real top or bottom (a {Math.round(t.swing * 100)}%+ reversal) each one turned, and how often it turned for nothing.
              </p>
              <div className="mt-2.5 rounded-2xl border border-slate-700/70 bg-slate-900/70 overflow-hidden">
                <div className="grid grid-cols-3 px-3.5 py-2 text-[11px] text-slate-400 font-semibold border-b border-slate-800">
                  <span>Line</span><span className="text-center">Days late</span><span className="text-right">False turns / yr</span>
                </div>
                {rows.map((k) => {
                  const r = t.results[k];
                  return (
                    <div key={k} className={`grid grid-cols-3 px-3.5 py-2 text-sm ${k === 'MuLine' ? 'bg-blue-500/10 font-bold' : ''}`}>
                      <span>{k}</span>
                      <span className={`text-center ${r.avg_lag === best('avg_lag') ? 'text-green-300' : ''}`}>{r.avg_lag.toFixed(1)}</span>
                      <span className={`text-right ${r.false_per_year === best('false_per_year') ? 'text-green-300' : ''}`}>{r.false_per_year.toFixed(1)}</span>
                    </div>
                  );
                })}
                <div className="px-3.5 py-2 text-xs text-slate-300 border-t border-slate-800">{verdict} Lower is better on both.</div>
              </div>
            </>
          );
        })()}

        <h2 className="mt-8 text-xl font-extrabold">It grades itself, honestly</h2>
        <p className="mt-1 text-sm text-slate-300">Each new brain is tested on beliefs it has never seen. If it can't beat the simple baseline, it gets no vote. Here's every version:</p>
        <div className="mt-3 space-y-2">
          {versions.length === 0 && <p className="text-sm text-slate-500">The first brain trains once enough picks are graded.</p>}
          {versions.length > 0 && (() => {
            const kept = versions.filter((v) => v.status === 'active').length;
            const total = Math.max(versions.length, d?.counts?.versions || 0);
            // Retrains on unchanged data are not new brains; say so instead of showing "new" brains that aren't.
            const newest = versions[versions.length - 1];
            const same = sameRuns;
            const fs = d?.forward?.since;
            const first90 = fs && !d?.forward?.by_days?.['90'] ? (() => { const t = new Date(`${String(fs).slice(0, 10)}T12:00:00Z`); t.setUTCDate(t.getUTCDate() + 91); return t.toLocaleDateString('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' }); })() : null;
            return (
              <>
                <p className="text-xs text-slate-400">{total} training runs so far · {kept ? `${kept} of the latest ${versions.length} earned a vote` : `none of the latest ${versions.length} has earned a vote`}. Newest first:</p>
                {d?.skill?.ranker?.active && d.skill.ranker.since && (
                  <p className="text-xs text-slate-400">These are the nightly brain's runs. {rankerWho(d.skill.ranker).rule
                    ? <>Today's #1 comes from a fixed research rule, not from these runs; it is re-checked on its own schedule (last {new Date(d.skill.ranker.since).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })}).</>
                    : <>The #1 pick model in the scorecard above is trained separately, on its own schedule (last retrained {new Date(d.skill.ranker.since).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })}), so its date can be newer than the runs below.</>}</p>
                )}
                {same >= 2 && (
                  <p className="text-xs text-slate-400">The last {same} retrains used the same {newest.n_train.toLocaleString()} graded calls. This brain learns from 90-day results, and no new ones have come in{first90 ? ` (the first real-time calls reach 90 days on ${first90})` : ' since'}. So read these as the same brain re-checked, not new ones.</p>
                )}
              </>
            );
          })()}
          {[...versions].reverse().slice(0, allVersions ? 50 : 3).map((v, i) => {
            const st = STATUS[v.status] || STATUS.retired;
            const prev = versions[versions.length - 2 - i]; // the version trained just before this one
            const sameData = prev && prev.n_train === v.n_train && prev.n_test === v.n_test;
            return (
              <div key={i} className="rounded-2xl border border-slate-700/70 bg-slate-900/70 px-3.5 py-2.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="shrink-0 whitespace-nowrap text-xs font-bold rounded-full px-2 py-0.5" style={{ color: st.color, background: `${st.color}22` }}>{st.label}</span>
                  <span className="text-right text-[11px] text-slate-500">{ago(v.at, now)} · {sameData ? 'same data as the one before' : `trained on ${v.n_train.toLocaleString()}, tested on ${v.n_test.toLocaleString()}`}</span>
                </div>
                <div className="mt-1.5 h-1.5 rounded-full bg-slate-800 overflow-hidden">
                  <div className="h-full rounded-full" style={{ width: `${Math.max(3, Math.min(100, 50 + v.score * 250))}%`, background: st.color }} />
                </div>
                <div className="mt-1 text-[11px] text-slate-400">{v.reason || st.note}</div>
              </div>
            );
          })}
        </div>

        {versions.length > 3 && (
          <button onClick={() => setAllVersions((x) => !x)} className="mt-2 w-full rounded-xl border border-slate-700 py-2 text-xs font-semibold text-slate-300 hover:bg-slate-800">
            {allVersions ? 'Show fewer' : `Show the latest ${versions.length}`}
          </button>
        )}

          </div>
        </details>

        {viewOnly ? (
          <div className="mt-8 rounded-2xl border border-slate-700/70 bg-slate-900/70 p-4 text-sm text-slate-300">
            <div className="font-bold text-white">This page only watches.</div>
            Nothing here can be changed by a viewer. It shows exactly what the live server reports and refreshes every 15 seconds.
            Want to check the numbers yourself? <a href={`${API_BASE}/v4/brain`} target="_blank" rel="noopener noreferrer" className="text-blue-300 underline">See the raw live data</a>.
          </div>
        ) : (
        <div className="mt-8 rounded-2xl border border-slate-800 bg-slate-900 p-5 text-center">
          <div className="font-display text-3xl">Teach it something.</div>
          <p className="mt-1 text-sm text-slate-300">Type a hunch. The market will grade it, and the brain learns from it.</p>
          <button onClick={() => navigate(account ? '/chat' : '/account')} className="mt-3 rounded-2xl bg-blue-600 hover:bg-blue-500 px-5 py-3 font-bold">{account ? 'Type a belief →' : 'Create a free account →'}</button>
        </div>
        )}
        <p className="mt-4 text-[11px] text-slate-500">
          Practice money only. Past results don't predict future ones. Not investment advice.{' '}
          <Link to="/methods" className="text-slate-300 underline">How the numbers work</Link>
          {' · '}<Link to="/review" className="text-slate-300 underline">Reviewing the app?</Link>
        </p>
      </div>
      {account && !viewOnly && <BottomNavigation />}
    </div>
  );
}
