// "Moving now": today's news as hunches, with the companies each one moves and how they're trading today.
import React, { Suspense, lazy, useEffect, useState } from 'react';
import { Play } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import { getMovers } from '../lib/api';
import { signedPct, pctTone, TONE } from '../lib/figures';
import { oppositeOf } from '../lib/text';
import StoryPlays from './StoryPlays';

const StoryViewer = lazy(() => import('./StoryViewer'));

let _cache = null; // one fetch per page load is plenty; the server refreshes every ~30 min

export function useMovers() {
  const [state, setState] = useState(() => (_cache ? { loading: false, data: _cache } : { loading: true, data: null }));
  useEffect(() => {
    if (_cache) return undefined;
    let alive = true;
    getMovers()
      .then((d) => { _cache = d; if (alive) setState({ loading: false, data: d }); })
      .catch(() => alive && setState({ loading: false, data: null }));
    return () => { alive = false; };
  }, []);
  return state;
}

export function ago(iso) {
  const t = Date.parse(iso || '');
  if (!t) return '';
  const m = Math.max(0, Math.round((Date.now() - t) / 60000));
  if (m < 60) return `${m || 1}m ago`;
  const h = Math.round(m / 60);
  return h < 24 ? `${h}h ago` : `${Math.round(h / 24)}d ago`;
}

export const believeUrl = (hunch) => `/chat?b=${encodeURIComponent(hunch)}&go=1`;
export const doubtUrl = (hunch) => `/chat?b=${encodeURIComponent(oppositeOf(hunch))}&go=1`;

// "today" only when the move is from today's New York session; on a weekend or before the open it's "on Fri".
export function sessionLabel(day) {
  if (!day) return 'today';
  const nyToday = new Date().toLocaleDateString('en-CA', { timeZone: 'America/New_York' });
  if (day >= nyToday) return 'today';
  const d = new Date(`${day}T12:00:00Z`);
  const days = (Date.parse(`${nyToday}T12:00:00Z`) - d.getTime()) / 86400000;
  return 'on ' + d.toLocaleDateString('en-US', days < 6 ? { weekday: 'short', timeZone: 'UTC' } : { month: 'short', day: 'numeric', timeZone: 'UTC' });
}

// An ETF (QQQ, XLE) is a fund, not a stock: "fund +0.9%" (movers.is_fund).
export function Pct({ v, day, vs, beta, timing, fund }) {
  if (v == null) return null;
  return (
    <>
      <span className="block text-[11px] text-slate-500 tabular-nums">
        {fund ? 'fund' : 'stock'} <span className={`font-semibold ${TONE[pctTone(v)]}`}>{signedPct(v)}</span> {sessionLabel(day)}
      </span>
      <VsMarket v={vs} beta={beta} />
      <Timing t={timing} />
    </>
  );
}

// The price move shown can be from a session that ended before the story came out (overnight and weekend news),
// so it can't be the market's reaction to it. Said plainly, so "story helps" next to a red number isn't read as
// the story already being wrong. 'unclear': the feed posted it later than the news (a write-up of the move itself, or
// a link dated earlier), so the feed's time can't say which came first (movers.move_timing).
export const TIMING = { before: 'before this news', during: 'partly before this news', unclear: 'news may predate this post' };

export function Timing({ t, className = 'text-[11px]' }) {
  if (!TIMING[t]) return null;
  return <span className={`block ${className} italic text-slate-500`}>{TIMING[t]}</span>;
}

// The part of the stock's move the S&P 500 doesn't explain, on the same session: on a day the whole market falls, a
// "story helps" stock down 3% may still be ahead of it. With a beta (vs_beta), the move minus beta x the S&P's, and the
// β is one tap away ("at β 1.8") so the numbers can be checked; without one, the plain gap. Points, so it never reads as a second price change.
export function vsPts(v) {
  const s = signedPct(v);
  return s == null ? null : s.replace('%', '') + ' pts';
}

export function betaTxt(b) {
  return b == null ? null : `β ${Number(b).toFixed(1)}`;
}

export function VsMarket({ v, beta = null, className = 'text-[11px]', inline = false }) {
  // The feed keeps the β off the row (facelift trim) but a phone has no hover, so a tap shows it: without it, "-4.5%"
  // beside "+0.8 pts" on a -1.5% S&P day looks like a wrong subtraction. inline: always "at β x" (Story mode, where a
  // tap moves the story on and the note under "Who it moves" explains β).
  const [open, setOpen] = useState(false);
  if (v == null) return null;
  const pts = <span className={`font-semibold ${TONE[pctTone(v)]}`}>{vsPts(v)}</span>;
  if (beta == null || inline) return <span className={`block ${className} text-slate-500 tabular-nums`}>{pts} vs S&amp;P{beta != null && <> at {betaTxt(beta)}</>}</span>;
  return (
    <button type="button" onClick={(e) => { e.stopPropagation(); setOpen((o) => !o); }} aria-expanded={open}
      title={`Allowing for ${betaTxt(beta)}`}
      className={`block text-left ${className} text-slate-500 tabular-nums underline decoration-dotted decoration-slate-600 underline-offset-2`}>
      {pts} vs S&amp;P{open && <> at {betaTxt(beta)}</>}
    </button>
  );
}

// On SPY's ex-dividend date (four a year) its price opens lower by the dividend and the index doesn't, so the backend adds
// it back; say so, or the line looks wrong beside a SPY quote.
export function DividendNote({ bench }) {
  if (!bench?.dividend) return null;
  return <> (SPY, the fund we measure it with, plus the ${Number(bench.dividend).toFixed(2)} dividend that came off its price)</>;
}

// One line for the top of the feed: what the whole market did, so each stock's move has a yardstick.
export function MarketLine({ bench }) {
  if (bench?.change == null) return null;
  return (
    <p className="mt-1 text-xs text-slate-400">
      S&amp;P 500 <span className={`font-semibold tabular-nums ${TONE[pctTone(bench.change)]}`}>{signedPct(bench.change)}</span> {sessionLabel(bench.change_day)}<DividendNote bench={bench} />.
      {' '}"vs S&amp;P" is each stock's move minus β × the S&amp;P's, where β is how far it has tended to move per 1% S&amp;P move (past year). Tap one to see its β.
    </p>
  );
}

// Leads with the news and the companies it touches (a stock research card), not a statement to vote on.
// storyData: a story already in hand (a custom story made for a search), opened without fetching; openNow opens it.
export function MoverCard({ item, i = 0, storyData = null, openNow = false }) {
  const navigate = useNavigate();
  const [story, setStory] = useState(openNow);
  const [srcOpen, setSrcOpen] = useState(false);
  const ai = item.hunch && item.hunch !== item.headline;
  return (
    <>
    {story && <Suspense fallback={null}><StoryViewer headline={item.headline} preloaded={storyData} onClose={() => setStory(false)} /></Suspense>}
    <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.04 }}
      className={`rounded-2xl border p-4 ${item.custom ? 'border-blue-500/50 bg-blue-950/30' : 'border-slate-800 bg-slate-900'}`}>
      <div className="text-[11px] text-slate-500">{[item.source, item.custom ? (item.created_at && `newest ${ago(item.created_at)}`) : ago(item.created_at)].filter(Boolean).join(' · ')}</div>
      <div className="mt-1 text-base font-semibold leading-snug">
        {item.url ? <a href={item.url} target="_blank" rel="noopener noreferrer" className="hover:text-blue-200">{item.headline}</a> : item.headline}
      </div>
      {ai && <p className="mt-1 text-sm text-slate-400"><span className="text-slate-500">What it could mean: </span>{String(item.hunch).trim().replace(/[.!?…\s]+$/, '')}.</p>}
      {item.sources?.length > 0 && (
        <div className="mt-2">
          <button onClick={() => setSrcOpen((v) => !v)} aria-expanded={srcOpen} className="text-xs font-semibold text-blue-300 hover:text-blue-200">
            {srcOpen ? 'Hide' : 'Show'} the {item.sources.length === 1 ? 'headline' : `${item.sources.length} headlines`} it's based on
          </button>
          {srcOpen && (
            <ul className="mt-1.5 divide-y divide-slate-800 rounded-xl border border-slate-800 bg-slate-950/50">
              {item.sources.map((h) => (
                <li key={h.headline} className="px-3 py-2">
                  {h.url ? <a href={h.url} target="_blank" rel="noopener noreferrer" className="text-sm leading-snug hover:text-blue-200">{h.headline}</a>
                    : <span className="text-sm leading-snug">{h.headline}</span>}
                  <div className="text-[11px] text-slate-500">{[h.source, ago(h.created_at)].filter(Boolean).join(' · ')}</div>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      <ul className="mt-3 divide-y divide-slate-800 rounded-xl border border-slate-800 bg-slate-950/50">
        {item.companies.map((c) => (
          <li key={c.ticker} className="flex items-center gap-3 px-3 py-2">
            <span className="w-14 shrink-0 leading-tight"><span className="block font-medium">{c.ticker}</span>{c.link === 'indirect' && <span className="text-[9px] font-medium text-slate-500">indirect</span>}</span>
            <span className="min-w-0 flex-1 text-xs text-slate-400 line-clamp-2">{c.why}</span>
            <span className="shrink-0 text-right leading-tight">
              {c.direction && (
                <span className={`inline-block rounded-full px-1.5 py-0.5 text-[10px] font-bold ${c.direction === 'up' ? 'bg-green-500/15 text-green-300' : 'bg-red-500/15 text-red-300'}`}>
                  {c.direction === 'up' ? '▲ story helps' : '▼ story hurts'}
                </span>
              )}
              <Pct v={c.change} day={c.change_day} vs={c.vs_market} beta={c.vs_beta} timing={c.move_timing} fund={c.fund} />
            </span>
          </li>
        ))}
      </ul>

      {item.custom && <div className="mt-3"><StoryPlays q={item.q} /></div>}
      <div className="mt-3 flex gap-2">
        <button onClick={() => setStory(true)} className="flex items-center justify-center gap-1.5 rounded-xl border border-slate-700 hover:border-slate-500 px-3.5 py-2.5 text-sm font-medium">
          <Play className="h-3.5 w-3.5 fill-current" aria-hidden /> 30s story
        </button>
        <button onClick={() => navigate(believeUrl(item.hunch))} className="flex-1 rounded-xl bg-blue-600 hover:bg-blue-500 py-2.5 text-sm font-semibold">
          Invest in this →
        </button>
      </div>
      {ai && (
        <button onClick={() => navigate(doubtUrl(item.hunch))} className="mt-2.5 text-xs text-slate-500 hover:text-slate-200">
          Think it's overblown? See the other side
        </button>
      )}
    </motion.div>
    </>
  );
}
