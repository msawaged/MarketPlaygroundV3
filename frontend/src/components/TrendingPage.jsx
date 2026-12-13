// What people believe right now, across everyone using MarketPlayground.
import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import { getTrending } from '../lib/api';
import BottomNavigation from './BottomNavigation';
import { themeLabel } from '../lib/text';
import { useMovers, MoverCard, MarketLine, ago } from './MoversFeed';
import { useAccount } from '../lib/auth';
import { signedPct } from '../lib/figures';
import { SearchBox, SearchResults, useNewsQuery } from './NewsSearch';

// "Updated 2h ago" alone reads as a stale feed on a quiet weekend, when the server has in fact re-checked the news
// minutes ago and kept them because nothing new was worth a story (it keeps the last stories; checked_at moves, built_at doesn't).
function updatedLine(d) {
  const built = Date.parse(d.built_at || ''), checked = Date.parse(d.checked_at || '');
  if (checked && built && checked - built > 10 * 60000) {
    return `Stories updated ${ago(d.built_at)} · last checked for news ${ago(d.checked_at)}`;
  }
  return `Updated ${ago(d.built_at)}`;
}

function pct(v) {
  if (v == null) return null;
  return signedPct(v);
}

export default function TrendingPage() {
  const navigate = useNavigate();
  const [state, setState] = useState({ loading: true, error: null, data: null });
  const [allNews, setAllNews] = useState(false);
  const [allThemes, setAllThemes] = useState(false);

  useEffect(() => {
    let alive = true;
    getTrending(14)
      .then((data) => alive && setState({ loading: false, error: null, data }))
      .catch((e) => alive && setState({ loading: false, error: e.message, data: null }));
    return () => { alive = false; };
  }, []);

  const account = useAccount();
  const [query, setQuery] = useNewsQuery();
  const movers = useMovers();
  const items = movers.data?.items || [];
  const themes = state.data?.themes || [];
  const tryIt = (theme, example) => navigate(`/chat?b=${encodeURIComponent(example || `${theme} demand will grow`)}`);

  return (
    <div className="min-h-screen mp-bg text-white pb-28">
      <div className="max-w-lg mx-auto px-4 pt-8" style={{ paddingTop: 'max(2rem, env(safe-area-inset-top))' }}>
        {!account && (
          <div className="mb-8 rounded-2xl border border-slate-800 bg-slate-900 p-4">
            <div className="font-bold">Invest in what you believe.</div>
            <p className="mt-1 text-sm text-slate-300">Tap any story to see the companies to back. Free, with practice money.</p>
            <div className="mt-3 flex gap-2">
              <button onClick={() => navigate('/account')} className="flex-1 rounded-xl bg-blue-600 hover:bg-blue-500 py-2.5 text-sm font-bold">Create a free account</button>
              <button onClick={() => navigate('/account?mode=login')} className="rounded-xl border border-slate-600 px-4 py-2.5 text-sm font-bold">Log in</button>
            </div>
          </div>
        )}
        <h1 className="text-[2.6rem] leading-none">Moving now</h1>
        <p className="mt-2 text-slate-400">Today's news and the companies it moves.</p>
        <SearchBox q={query} setQ={setQuery} />
        {query ? <SearchResults q={query} setQ={setQuery} /> : (<>
        {movers.data?.built_at && <p className="mt-3 text-[11px] text-slate-500">{updatedLine(movers.data)}</p>}
        {items.length > 0 && <MarketLine bench={movers.data?.benchmark} />}
        {movers.loading && <div className="mt-6 text-slate-400">Reading today's news…</div>}
        {!movers.loading && items.length === 0 && (
          <div className="mt-6 rounded-2xl border border-slate-700 bg-slate-900 p-4 text-sm text-slate-400">The news feed is quiet right now. Check back soon.</div>
        )}
        <div className="mt-4 space-y-3">
          {items.slice(0, allNews ? undefined : 5).map((it, i) => <MoverCard key={it.headline} item={it} i={i} />)}
        </div>
        {!allNews && items.length > 5 && (
          <button onClick={() => setAllNews(true)} className="mt-3 w-full rounded-xl border border-slate-800 py-3 text-sm text-slate-300 hover:border-slate-600">Show {items.length - 5} more stories</button>
        )}

        <h2 className="mt-12 text-3xl">What people believe</h2>
        <p className="mt-1 text-slate-400">The hunches people here are backing{state.data?.window ? ` (${state.data.window})` : ''}.</p>

        {state.loading && <div className="mt-8 text-slate-400">Loading…</div>}
        {state.error && (
          <div className="mt-8 rounded-xl border border-red-500/40 bg-red-950/40 p-4 text-sm text-red-200">
            Couldn't load trending beliefs: {state.error}
          </div>
        )}
        {!state.loading && !state.error && themes.length === 0 && (
          <div className="mt-8 rounded-2xl border border-slate-700 bg-slate-900 p-5">
            <div className="font-semibold">No shared beliefs yet</div>
            <p className="mt-1 text-sm text-slate-400">Be the first: pick a hunch above, or type your own.</p>
            <button onClick={() => navigate('/chat')} className="mt-4 rounded-lg bg-blue-600 px-4 py-2 text-sm font-bold">Share a belief</button>
          </div>
        )}

        <div className="mt-6 space-y-3">
          {themes.slice(0, allThemes ? undefined : 4).map((t, i) => (
            <motion.div
              key={t.theme}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: i * 0.04 }}
              className="rounded-2xl border border-slate-800 bg-slate-900 p-4"
            >
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="text-lg font-semibold">{themeLabel(t.theme)}</span>
                    <span className={`text-[11px] font-bold px-2 py-0.5 rounded-full ${t.direction === 'bearish' ? 'bg-red-500/15 text-red-400' : t.direction === 'bullish' ? 'bg-green-500/15 text-green-400' : t.direction === 'volatile' ? 'bg-violet-500/15 text-violet-300' : 'bg-slate-700 text-slate-300'}`}>
                      {t.direction === 'bearish' ? 'Bearish' : t.direction === 'bullish' ? 'Bullish' : t.direction === 'volatile' ? 'Big move' : 'Neutral'}
                    </span>
                  </div>
                  {t.example && <p className="mt-1 text-sm text-slate-400 line-clamp-2">{t.example}</p>}
                </div>
                <div className="text-right shrink-0">
                  <div className="text-xl font-semibold tabular-nums">{t.people ?? t.beliefs}</div>
                  <div className="text-[11px] text-slate-500">{(t.people ?? t.beliefs) === 1 ? 'person' : 'people'}</div>
                </div>
              </div>

              {t.tickers?.length > 0 && (
                <div className="mt-3 flex flex-wrap gap-2">
                  {t.tickers.map((k) => (
                    <span key={k.ticker} className="rounded-md border border-slate-800 px-2 py-0.5 text-sm">
                      <span className="font-medium">{k.ticker}</span>
                      {k.graded > 0 && k.avg_vs_spy != null && (
                        <span className={`ml-1.5 text-xs ${k.avg_vs_spy >= 0 ? 'text-green-400' : 'text-red-400'}`}>{pct(k.avg_vs_spy)} vs S&amp;P</span>
                      )}
                    </span>
                  ))}
                </div>
              )}

              <button onClick={() => tryIt(t.theme, t.example)} className="mt-3 text-sm font-semibold text-blue-300 hover:text-blue-200">
                Try this belief →
              </button>
            </motion.div>
          ))}
        </div>



        {!allThemes && themes.length > 4 && (
          <button onClick={() => setAllThemes(true)} className="mt-3 w-full rounded-xl border border-slate-800 py-3 text-sm text-slate-300 hover:border-slate-600">Show all {themes.length}</button>
        )}

        {themes.some((t) => t.tickers?.some((k) => k.graded > 0 && k.avg_vs_spy != null)) && (
          <p className="mt-6 text-[11px] text-slate-500">
            "vs S&amp;P" is how a pick did against the S&amp;P 500, in the direction people expected, {state.data?.label_days || 90} days after it was suggested. Past results don't predict future ones.
          </p>
        )}
        </>)}
      </div>
      {account && <BottomNavigation />}
    </div>
  );
}
