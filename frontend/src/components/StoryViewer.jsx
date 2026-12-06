// Story mode: one news story as full-screen cards you tap through, like a finance explainer reel.
// Hook -> what happened -> why it matters -> the twist -> who moves -> your call.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AnimatePresence, motion } from 'framer-motion';
import { X } from 'lucide-react';
import { getStory } from '../lib/api';
import { ago, believeUrl, doubtUrl, sessionLabel, Timing, VsMarket } from './MoversFeed';
import { amount, change, barWidths, signedPct, pctTone, TONE } from '../lib/figures';
import { LogoMark, Wordmark } from './ui/Logo';
import StoryPlays from './StoryPlays';

const CARD_MS = 7000;
const INTRO_MS = 1600; // a reel's brand card, when no voiceover sets its length
const _stories = new Map(); // headline -> story response, for this page load

// The hook is huge; a long word ("Semiconductors") must still fit a 365px-wide card.
function hookSize(t) {
  const longest = Math.max(0, ...String(t || '').split(/\s+/).map((w) => w.length));
  return longest > 12 ? 'text-4xl' : longest > 9 ? 'text-5xl' : 'text-6xl';
}

function Label({ children, tone = 'text-blue-400' }) {
  return <div className={`text-xs font-bold uppercase tracking-[0.2em] ${tone}`}>{children}</div>;
}

function Figure({ f, i }) {
  const a = amount(f.before), b = amount(f.after);
  const chg = change(a, b);
  const widths = barWidths(a, b);
  return (
    <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.25 + i * 0.2 }}
      className="rounded-2xl bg-white text-slate-900 p-4 shadow-xl">
      <div className="flex items-center justify-between gap-3">
        <div className="text-sm font-black uppercase tracking-wider">{f.label}</div>
        {/* neutral color: a bigger number isn't always good news (a cost estimate up 31%) */}
        {chg && <div className="shrink-0 rounded-lg bg-slate-900 px-2 py-0.5 text-lg font-black text-white">{chg.up ? '▲' : '▼'} {chg.text}</div>}
      </div>
      {[[f.before_label, f.before, widths[0], 'bg-slate-300'], [f.after_label, f.after, widths[1], 'bg-blue-600']].map(([lab, txt, w, color], j) => (
        <div key={j} className="mt-3">
          <div className="text-[11px] font-bold uppercase tracking-wider text-slate-500">{lab}</div>
          <div className="mt-1 flex items-center gap-3">
            <div className="h-5 flex-1 rounded-full bg-slate-100 overflow-hidden">
              <motion.div className={`h-full rounded-full ${color}`} initial={{ width: 0 }}
                animate={{ width: `${w}%` }} transition={{ delay: 0.4 + i * 0.2 + j * 0.25, duration: 0.7 }} />
            </div>
            <div className={`w-28 shrink-0 text-right text-lg font-black leading-tight tabular-nums ${j ? 'text-blue-700' : ''}`}>{String(txt || '').replace(/-/g, '\u2011').replace(/ (?=\S+$)/, '\u00a0')}</div>
          </div>
        </div>
      ))}
    </motion.div>
  );
}

function Pct({ v }) {
  if (v == null) return null;
  return <span className={`text-lg font-black tabular-nums ${TONE[pctTone(v)]}`}>{signedPct(v)}</span>;
}

// Under "Who it moves": what the "pts vs S&P" lines mean and the S&P's own move, so each one can be checked by hand
// (EMBC +6.9% on a -1.5% S&P day at β 0.3: 6.9 + 0.3 × 1.5 = +7.4 pts). The feed says this at its top; a story
// opened on its own (a shared /story link, a made-to-order story) has no feed above it.
function VsMarketNote({ companies, bench }) {
  const shown = (companies || []).filter((c) => c.vs_market != null);
  if (!shown.length) return null;
  const withBeta = shown.some((c) => c.vs_beta != null);
  const plain = shown.some((c) => c.vs_beta == null);
  return (
    <p className="mt-4 text-xs leading-snug text-slate-400">
      {bench?.change != null && <>S&amp;P 500 <span className={`font-semibold tabular-nums ${TONE[pctTone(bench.change)]}`}>{signedPct(bench.change)}</span> {sessionLabel(bench.change_day)}. </>}
      {withBeta
        ? <>Pts vs S&amp;P: the stock's move minus β × the S&amp;P's, where β is how far it has tended to move for each 1% the S&amp;P moves (past year).{plain && ' No β shown: the plain gap.'}</>
        : <>Pts vs S&amp;P: the stock's move minus the S&amp;P's.</>}
    </p>
  );
}

function cards(data, navigate, reel = false, launched = false) {
  const { story: s, item, benchmark: bench } = data;
  const big = 'text-[1.7rem] leading-snug font-bold text-white';
  // not in a reel: scripts/make_reel.js voices one line per card in a fixed order
  const numbersApart = !reel && s.figures?.length > 0 && String(s.happened || '').length + 70 * s.figures.length > 330;
  // A reel opens on a quick brand card, so viewers see this is Story mode, a feature of the app.
  const intro = (
    <div key="intro" className="flex h-full flex-col items-center justify-center text-center">
      <motion.div initial={{ scale: 0.6, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} transition={{ type: 'spring', stiffness: 220, damping: 16 }}>
        <LogoMark size={112} className="drop-shadow-[0_10px_40px_rgba(37,99,235,0.55)]" />
      </motion.div>
      <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.15 }} className="mt-5 text-4xl">
        <Wordmark />
      </motion.div>
      <motion.div initial={{ opacity: 0, scale: 0.8 }} animate={{ opacity: 1, scale: 1 }} transition={{ delay: 0.3, type: 'spring', stiffness: 220 }}
        className="mt-5 rounded-full bg-blue-600 px-5 py-2 text-lg font-black uppercase tracking-[0.15em]">Story mode</motion.div>
      <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.45 }} className="mt-3 text-base text-slate-300">
        The news: what you need to know
      </motion.div>
    </div>
  );
  const out = [
    ...(reel ? [intro] : []),
    <div key="hook" className="flex h-full flex-col justify-center">
      <Label>{item.custom ? 'Your story' : 'Moving now'}</Label>
      <motion.div initial={{ scale: 0.85, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} transition={{ type: 'spring', stiffness: 160 }}
        className={`mt-4 ${hookSize(s.hook_big)} font-black leading-[0.95] tracking-tight break-words pb-[0.12em] bg-gradient-to-br from-white to-blue-400 bg-clip-text text-transparent`}>
        {s.hook_big}
      </motion.div>
      <motion.p initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.35 }} className="mt-5 text-xl text-slate-200">{s.hook_line}</motion.p>
      <div className="mt-8 text-xs text-slate-500">{[item.source, ago(item.created_at)].filter(Boolean).join(' · ')}</div>
    </div>,
    <div key="happened" className="flex h-full flex-col justify-center gap-5">
      <Label>What happened</Label>
      <p className={big}>{s.happened}</p>
      {!numbersApart && s.figures.map((f, i) => <Figure key={i} f={f} i={i} />)}
    </div>,
    // a long "what happened" plus its figures doesn't fit a phone screen: the figures get their own card
    ...(numbersApart ? [
      <div key="numbers" className="flex h-full flex-col justify-center gap-5">
        <Label>The numbers</Label>
        {s.figures.map((f, i) => <Figure key={i} f={f} i={i} />)}
      </div>,
    ] : []),
    <div key="why" className="flex h-full flex-col justify-center gap-5">
      <Label>Why it matters</Label>
      <p className={big}>{s.why}</p>
    </div>,
    <div key="twist" className="flex h-full flex-col justify-center">
      <div className="text-3xl font-black uppercase text-white">But here's the</div>
      <motion.div initial={{ rotate: -4, scale: 0.6, opacity: 0 }} animate={{ rotate: -2, scale: 1, opacity: 1 }} transition={{ type: 'spring', stiffness: 200, delay: 0.15 }}
        className="mt-2 self-start bg-amber-400 px-3 py-1 text-6xl font-black uppercase text-slate-950">Twist</motion.div>
      <motion.p initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.5 }} className={`mt-8 ${big}`}>{s.twist}</motion.p>
    </div>,
  ];
  if (item.companies?.length) {
    out.push(
      <div key="who" className="flex h-full flex-col justify-center">
        <Label>Who it moves</Label>
        <ul className="mt-5 space-y-3">
          {item.companies.map((c, i) => (
            <motion.li key={c.ticker} initial={{ opacity: 0, x: 24 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.1 + i * 0.12 }}
              className="flex items-center gap-4 rounded-2xl border border-slate-700 bg-slate-900/80 px-4 py-3">
              <div className="min-w-0 flex-1">
                <div className="text-2xl font-black text-white">{c.ticker}{c.link === 'indirect' && <span className="ml-2 align-middle rounded-full border border-slate-600 px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-wider text-slate-300">indirect</span>}</div>
                {c.why && <div className="text-sm text-slate-400 line-clamp-2">{c.why}</div>}
              </div>
              <div className="text-right leading-tight">
                {c.direction && <div className={`text-xs font-bold ${c.direction === 'up' ? 'text-green-300' : 'text-red-300'}`}>{c.direction === 'up' ? '▲ story helps' : '▼ story hurts'}</div>}
                {c.change != null && <div className="text-[10px] text-slate-500">{c.fund ? 'fund' : 'stock'} {sessionLabel(c.change_day)}</div>}
                <Pct v={c.change} />
                <VsMarket v={c.vs_market} beta={c.vs_beta} className="text-[10px]" />
                <Timing t={c.move_timing} className="text-[10px]" />
              </div>
            </motion.li>
          ))}
        </ul>
        <VsMarketNote companies={item.companies} bench={bench} />
      </div>,
    );
  }
  if (item.sources?.length) {
    out.push(
      <div key="sources" className="flex h-full flex-col justify-center">
        <Label>Where this comes from</Label>
        <p className="mt-3 text-slate-300">Written by AI for your search from {item.sources.length === 1 ? 'this real headline' : `these ${item.sources.length} real headlines`}:</p>
        <ul className="mt-4 space-y-2">
          {item.sources.slice(0, 5).map((h) => (
            <li key={h.headline} className="rounded-xl border border-slate-700 bg-slate-900/80 px-3 py-2">
              {h.url ? <a href={h.url} target="_blank" rel="noopener noreferrer" className="text-sm leading-snug text-white hover:text-blue-200">{h.headline}</a>
                : <span className="text-sm leading-snug text-white">{h.headline}</span>}
              <div className="text-[11px] text-slate-500">{[h.source, ago(h.created_at)].filter(Boolean).join(' · ')}</div>
            </li>
          ))}
        </ul>
        {item.sources.length > 5 && <p className="mt-2 text-xs text-slate-500">and {item.sources.length - 5} more</p>}
      </div>,
    );
  }
  if (reel) {
    out.push(
      <div key="cta" className="flex h-full flex-col justify-center">
        <Label>Your call</Label>
        <p className="mt-5 text-3xl font-black leading-tight text-white">“{item.hunch.replace(/\.$/, '')}.”</p>
        <motion.div initial={{ scale: 0.8, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} transition={{ delay: 0.4, type: 'spring', stiffness: 180 }}
          className="mt-8 text-4xl font-black text-white">Believe it<span className="text-slate-500"> or </span>doubt it?</motion.div>
        <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.9 }}
          className="mt-8 rounded-2xl bg-blue-600 px-5 py-4 text-center">
          {launched ? (<>
            <div className="text-lg font-black">Make your call free</div>
            <div className="text-sm text-blue-100">MarketPlayground · link in bio</div>
          </>) : (<>
            <div className="text-lg font-black">MarketPlayground is coming soon</div>
            <div className="text-sm text-blue-100">Follow for launch day</div>
          </>)}
        </motion.div>
        <p className="mt-4 text-center text-xs text-slate-500">Practice money only. Not investment advice.</p>
      </div>,
    );
    return out;
  }
  out.push(
    <div key="call" className="flex h-full flex-col justify-center">
      <Label>Your call</Label>
      <p className={`mt-5 font-black leading-tight text-white ${item.custom ? 'text-2xl' : 'text-3xl'}`}>“{item.hunch.replace(/\.$/, '')}.”</p>
      {item.custom ? <div className="mt-4"><StoryPlays q={item.q} dark compact /></div>
        : <p className="mt-3 text-slate-400">Believe it or doubt it. Either way, we'll show you the companies it moves and ways to trade it.</p>}
      <button onClick={(e) => { e.stopPropagation(); navigate(believeUrl(item.hunch)); }}
        className={`${item.custom ? 'mt-5' : 'mt-8'} w-full rounded-2xl bg-blue-600 py-4 text-lg font-black text-white hover:bg-blue-500`}>I believe it →</button>
      <button onClick={(e) => { e.stopPropagation(); navigate(doubtUrl(item.hunch)); }}
        className="mt-3 w-full rounded-2xl border border-slate-600 py-4 text-lg font-bold text-slate-200 hover:bg-slate-800">I doubt it</button>
      <p className="mt-4 text-center text-xs text-slate-500">Practice money only. Not investment advice.</p>
    </div>,
  );
  return out;
}

export default function StoryViewer({ headline, onClose, reel = false, cardMs: baseMs = CARD_MS, durations = null, launched = false, preloaded = null }) {
  const navigate = useNavigate();
  const [data, setData] = useState(() => preloaded || _stories.get(headline) || null);
  const [err, setErr] = useState('');
  const [idx, setIdx] = useState(0);
  const [paused, setPaused] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const downAt = useRef(0);

  useEffect(() => {
    if (data) return undefined;
    let alive = true;
    getStory(headline)
      .then((d) => { _stories.set(headline, d); if (alive) setData(d); })
      .catch((e) => alive && setErr(e?.message || "Couldn't load this story."));
    return () => { alive = false; };
  }, [headline, data]);

  useEffect(() => {
    const prev = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    const onKey = (e) => { if (e.key === 'Escape') onClose(); };
    window.addEventListener('keydown', onKey);
    return () => { document.body.style.overflow = prev; window.removeEventListener('keydown', onKey); };
  }, [onClose]);

  const list = data ? cards(data, navigate, reel, launched) : [];
  const last = list.length - 1;
  // A reel can give each card its own length (e.g. to fit a voiceover line); otherwise every card gets baseMs.
  const cardMs = (durations && durations[idx]) || (reel && idx === 0 ? INTRO_MS : baseMs);
  const go = useCallback((d) => {
    setElapsed(0);
    setIdx((i) => {
      const n = i + d;
      if (n < 0) return 0;
      if (n > last) { onClose(); return i; }
      return n;
    });
  }, [last, onClose]);

  // auto-advance like a story; hold to pause; the last card waits for a choice
  useEffect(() => {
    if (!data || paused || (idx >= last && !reel)) return undefined;
    const t = setInterval(() => setElapsed((e) => {
      if (e + 100 >= cardMs) {
        if (reel && idx >= last) { window.__reelDone = true; return cardMs; } // recording: stop on the last card
        go(1); return 0;
      }
      return e + 100;
    }), 100);
    return () => clearInterval(t);
  }, [data, paused, idx, last, go, reel, cardMs]);
  useEffect(() => { if (reel && data) window.__reelStart = performance.now(); }, [reel, data]);
  // when each card appeared, so a recorder can line up a voiceover with the cards
  useEffect(() => { if (reel && data) (window.__reelMarks = window.__reelMarks || [])[idx] = performance.now(); }, [reel, data, idx]);
  useEffect(() => { if (reel && err) window.__reelError = err; }, [reel, err]);

  const onDown = () => { downAt.current = Date.now(); setPaused(true); };
  const onUp = (e) => {
    setPaused(false);
    if (e.target.closest?.('button,a')) return; // buttons on a card do their own thing
    if (Date.now() - downAt.current > 350) return; // that was a hold, not a tap
    const x = e.clientX ?? e.changedTouches?.[0]?.clientX ?? 0;
    go(x < window.innerWidth * 0.3 ? -1 : 1);
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-950 text-white select-none" role="dialog" aria-label="Story">
      <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_top,rgba(37,99,235,0.25),transparent_60%)]" />
      <div className="relative mx-auto flex h-full max-w-md flex-col px-5 pt-[max(env(safe-area-inset-top),12px)] pb-[max(env(safe-area-inset-bottom),16px)]">
        <div className="flex gap-1.5 pt-2">
          {(list.length ? list : [0]).map((_, i) => (
            <div key={i} className="h-1 flex-1 overflow-hidden rounded-full bg-white/20">
              <div className="h-full bg-white" style={{ width: i < idx ? '100%' : i === idx ? `${idx >= last && !reel ? 100 : Math.min(100, (elapsed / cardMs) * 100)}%` : '0%' }} />
            </div>
          ))}
        </div>
        <div className="mt-3 flex items-center justify-between">
          <div className="text-sm font-bold">Market<span className="text-blue-400">Playground</span></div>
          {reel ? <div className="rounded-full border border-blue-500/40 bg-blue-600/15 px-2.5 py-0.5 text-[11px] font-bold uppercase tracking-wider text-blue-300">Story mode</div>
            : <button onClick={onClose} aria-label="Close story" className="rounded-full p-2 hover:bg-white/10"><X className="h-5 w-5" /></button>}
        </div>
        <div className="relative flex-1" {...(reel ? {} : { onPointerDown: onDown, onPointerUp: onUp, onPointerLeave: () => setPaused(false) })}>
          {!data && !err && (
            <div className="flex h-full flex-col items-center justify-center gap-3 text-slate-400">
              <div className="h-8 w-8 animate-spin rounded-full border-2 border-blue-500 border-t-transparent" />
              <div>Writing the story…</div>
            </div>
          )}
          {err && <div className="flex h-full items-center justify-center text-center text-slate-300">{err}</div>}
          <AnimatePresence mode="wait">
            {data && (
              <motion.div key={idx} className="absolute inset-0" initial={{ opacity: 0, x: 30 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -30 }} transition={{ duration: 0.22 }}>
                {list[idx]}
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </div>
    </div>
  );
}
