// MarketPlayground chat: type (or say) a belief, get trade ideas that express it.
import { LogoMark } from './ui/Logo';
import React, { useEffect, useRef, useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { useLocation } from 'react-router-dom';

import { processBelief, getHeadlines } from '../lib/api';
import { useMovers } from './MoversFeed';
import BottomNavigation from './BottomNavigation';
import StrategyCard from './chat/StrategyCard';
import Term from './ui/Term';
import { recentBeliefs, rememberBelief } from '../lib/recent';
import { getPrefs, setPrefs } from '../lib/prefs';
import HowToTrade from './chat/HowToTrade';
import WrongIf from './chat/WrongIf';
import HowSure from './chat/HowSure';
import { trackRefStep } from '../lib/visits';

const EXAMPLES = [
  'Plumbing demand is about to boom',
  'Potatoes are in demand',
  'Air travel slows down next year',
  'Everyone is getting a pet',
  'AI chip demand keeps growing',
  'People are eating out less',
];

const RISK = [
  { id: 'conservative', label: 'Careful' },
  { id: 'moderate', label: 'Balanced' },
  { id: 'aggressive', label: 'Bold' },
];

const STAGES = ['Reading your belief', 'Finding who it affects', 'Checking live prices', 'Building strategies'];

const RISK_LABEL = { conservative: 'Careful', moderate: 'Balanced', aggressive: 'Bold' };


function loadRisk() {
  try { return localStorage.getItem('mp_risk') || 'moderate'; } catch { return 'moderate'; }
}

export default function ChatInterface() {
  const location = useLocation();
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [stage, setStage] = useState(0);
  const [risk, setRisk] = useState(loadRisk);
  const [listening, setListening] = useState(false);
  const [recent, setRecent] = useState(recentBeliefs);
  const autoSent = useRef(false);
  const [news, setNews] = useState([]);
  const moving = useMovers().data?.items || [];
  useEffect(() => { if (!moving.length) getHeadlines(4).then((d) => setNews(d?.headlines || [])).catch(() => {}); }, [moving.length]);
  const endRef = useRef(null);
  const inputRef = useRef(null);

  useEffect(() => { try { localStorage.setItem('mp_risk', risk); } catch { /* private mode */ } }, [risk]);
  // Follow the conversation down, but not on an empty chat: there it scrolled past the headline and "How it works",
  // so a first-time visitor landed mid-way through the belief builder with its top cut off.
  useEffect(() => {
    if (!messages.length && !loading) return;
    endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [messages, loading]);

  // Prefill from a link like /chat?b=potatoes%20are%20in%20demand (Trending page uses this)
  useEffect(() => {
    const q = new URLSearchParams(location.search);
    const b = q.get('b');
    if (!b) return;
    if (q.get('go') === '1') { if (!autoSent.current) { autoSent.current = true; send(b); } return; }
    setInput(b); inputRef.current?.focus();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [location.search]);

  useEffect(() => {
    if (!loading) return undefined;
    setStage(0);
    const id = setInterval(() => setStage((s) => Math.min(s + 1, STAGES.length - 1)), 2200);
    return () => clearInterval(id);
  }, [loading]);

  // Ask how they want to trade before every new belief, unless they chose "remember".
  const answerHow = (msgId, belief, choice) => {
    const p = { instrument: choice.instrument, goal: choice.goal || '', budget_usd: choice.budget_usd || 0, horizon_days: choice.horizon_days || 0 };
    if (choice.remember) setPrefs({ instrument: p.instrument, goal: p.goal, remember: true });
    else setPrefs({ instrument: p.instrument, goal: p.goal });
    setMessages((m) => m.filter((x) => x.id !== msgId));
    send(belief, undefined, p, { asked: true });
  };

  // "Let the AI decide": say what it actually chose, so an all-options answer isn't called a mix.
  const autoMixLine = (picks = []) => {
    const kinds = picks.map((p) => (p.structure === 'Buy Stock' ? 'shares' : p.structure === 'Sell / Avoid' ? 'out' : 'options'));
    const opt = kinds.filter((k) => k === 'options').length, sh = kinds.filter((k) => k === 'shares').length;
    if (opt && sh) return "Here's the best mix of shares and options.";
    if (sh) return 'Shares fit each of these best.';
    if (opt && picks.every((p) => p.structure === 'Buy Stock' || p.structure === 'Sell / Avoid' || p.direction === 'bearish' || p.direction === 'volatile'))
      return `Shares only make money on a rise, so these use options to bet on ${
        !picks.some((p) => p.direction === 'bearish') ? 'a big move' : picks.some((p) => p.direction === 'volatile') ? 'a fall or a big move' : 'a fall'}.`;
    if (opt) return 'Options fit each of these better than shares.';
    return "Here's how you could trade that.";
  };

  const send = async (text, riskOverride, prefsOverride, opts = {}) => {
    const belief = (text ?? input).trim();
    if (!belief || loading) return;
    const useRisk = riskOverride || risk;
    const saved = getPrefs();
    // Amount and time are asked for every new idea; a remembered trading style only skips the shares/options step.
    if (!prefsOverride && !riskOverride) {
      setInput('');
      const id = Date.now();
      setMessages((m) => [...m.filter((x) => x.role !== 'ask'), { id: id - 1, role: 'user', text: belief, risk: null },
        { id, role: 'ask', belief }]);
      return;
    }
    // Safer/Bolder and a clarifying answer pass the card's own prefs, so the amount and time the person set carry over
    // (before Dec 12 2026 they fell back to the remembered style: a $1,000 / 3-month idea came back with neither).
    const usePrefs = prefsOverride || saved;
    setInput('');
    rememberBelief(belief);
    setRecent(recentBeliefs());
    if (!opts.asked) setMessages((m) => [...m, { id: Date.now(), role: 'user', text: belief, risk: riskOverride ? useRisk : null }]);
    setLoading(true);
    try {
      const data = await processBelief(belief, { riskProfile: useRisk, prefs: usePrefs });
      if (!data?.strategy || !data?.picks?.length) {
        setMessages((m) => [...m, { id: Date.now() + 1, role: 'ai', suggest: true, text: data?.reason || "I couldn't turn that into a trade idea. Try saying what you think will grow, shrink, or change." }]);
      } else {
        trackRefStep('idea');
        setMessages((m) => [...m, {
          id: Date.now() + 1, role: 'ai', data, belief, risk: useRisk, prefs: usePrefs,
          text: opts.reply ? opts.reply : opts.asked ? ({ shares: "Here it is with shares.", options: "Here it is with options.", auto: autoMixLine(data.picks) }[usePrefs?.instrument] || "Here's how you could trade that.") : prefsOverride ? "Here it is with the strategy you picked." : riskOverride ? `Here's a ${RISK_LABEL[useRisk].toLowerCase()} version.` : "Here's how you could trade that.",
        }]);
      }
    } catch (e) {
      const offline = e instanceof TypeError; // fetch network failure
      setMessages((m) => [...m, {
        id: Date.now() + 1, role: 'error',
        text: offline ? "Can't reach MarketPlayground right now. Check your connection and try again." : e.message,
        retry: belief,
      }]);
    } finally {
      setLoading(false);
    }
  };

  const speak = () => {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) {
      setMessages((m) => [...m, { id: Date.now(), role: 'ai', text: "Voice input isn't supported in this browser. Try Chrome or Safari." }]);
      return;
    }
    const rec = new SR();
    rec.lang = 'en-US';
    rec.interimResults = false;
    rec.onresult = (ev) => setInput(ev.results[0][0].transcript);
    rec.onend = () => setListening(false);
    rec.onerror = () => setListening(false);
    setListening(true);
    rec.start();
  };

  const empty = messages.length === 0;

  return (
    <div className="h-screen flex flex-col mp-bg text-white">
      <div className="shrink-0" style={{ paddingTop: 'env(safe-area-inset-top)' }}>
        <header className="px-4 py-2.5 border-b border-slate-800 flex items-center gap-3">
          <a href="/select-tool" aria-label="Home" className="shrink-0"><LogoMark size={28} /></a>
          <span className="font-semibold">Believe</span>
          <span className="ml-auto text-xs text-slate-500 hidden min-[380px]:inline"><Term k="risk level">Risk</Term></span>
          <div className="flex rounded-lg border border-slate-800 p-0.5" role="radiogroup" aria-label="Risk level">
            {RISK.map((r) => (
              <button
                key={r.id}
                role="radio"
                aria-checked={risk === r.id}
                onClick={() => setRisk(r.id)}
                className={`px-2 py-1 text-xs font-medium rounded-md ${risk === r.id ? 'bg-slate-800 text-white' : 'text-slate-500'}`}
              >
                {r.label}
              </button>
            ))}
          </div>
        </header>
      </div>

      <main className="flex-1 overflow-y-auto px-4 pt-4 pb-40" style={{ WebkitOverflowScrolling: 'touch' }}>
        {empty && (
          <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} className="max-w-lg mx-auto pt-4">
            <h2 className="text-[2.6rem] leading-none">What do you<br />believe?</h2>
            <p className="mt-3 text-slate-400">A hunch is enough. We find the stocks it moves and how to trade them.</p>

            {recent.length > 0 && (
              <>
                <div className="mt-6 text-xs text-slate-500">Your recent beliefs</div>
                <div className="mt-2 flex flex-wrap gap-2">
                  {recent.map((r) => (
                    <button key={r} onClick={() => send(r)} className="text-sm px-3 py-1.5 rounded-full border border-slate-800 text-slate-300 hover:border-slate-600 max-w-full truncate">
                      ↻ {r}
                    </button>
                  ))}
                </div>
              </>
            )}

            {moving.length > 0 && (
              <>
                <div className="mt-6 text-xs text-slate-500">From today's news</div>
                <div className="mt-2 space-y-2">
                  {moving.slice(0, 3).map((m) => (
                    <button key={m.headline} onClick={() => send(m.hunch)}
                      className="w-full text-left rounded-xl bg-slate-900 border border-slate-800 px-3.5 py-2.5 hover:border-slate-600">
                      <div className="text-sm text-slate-100 leading-snug">{m.hunch}</div>
                      <div className="text-[11px] text-slate-500 mt-0.5">{m.companies.map((c) => c.ticker).join(' · ')}</div>
                    </button>
                  ))}
                </div>
              </>
            )}

            {!moving.length && news.length > 0 && (
              <>
                <div className="mt-6 text-xs text-slate-500">In the news: what do you believe?</div>
                <div className="mt-2 space-y-2">
                  {news.map((n) => (
                    <button key={n.headline} onClick={() => { setInput(`${n.headline}. I think this means `); inputRef.current?.focus(); }}
                      className="w-full text-left rounded-xl bg-slate-900 border border-slate-800 px-3.5 py-2.5 hover:border-slate-600">
                      <div className="text-sm text-slate-100 leading-snug">{n.headline}</div>
                      <div className="text-[11px] text-slate-500 mt-0.5">{n.source}{n.symbols?.length ? ` · ${n.symbols.join(', ')}` : ''}</div>
                    </button>
                  ))}
                </div>
              </>
            )}

            <div className="mt-6 text-xs text-slate-500">Try one</div>
            <div className="mt-2 flex flex-wrap gap-2">
              {EXAMPLES.map((ex) => (
                <button
                  key={ex}
                  onClick={() => send(ex)}
                  className="text-sm px-3 py-1.5 rounded-full border border-slate-800 text-slate-300 hover:border-slate-600 hover:text-white"
                >
                  {ex}
                </button>
              ))}
            </div>
          </motion.div>
        )}

        <div className="max-w-lg mx-auto space-y-4">
          <AnimatePresence initial={false}>
            {messages.map((m) => (
              <motion.div key={m.id} initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }}>
                {m.role === 'user' ? (
                  <div className="flex justify-end">
                    <div className="max-w-[85%] rounded-2xl rounded-br-md bg-blue-600 px-4 py-3 text-sm">
                      {m.text}
                      {m.risk && <span className="ml-2 text-[10px] font-medium bg-white/20 rounded-full px-2 py-0.5">{RISK_LABEL[m.risk]}</span>}
                    </div>
                  </div>
                ) : m.role === 'ask' ? (
                  <HowToTrade belief={m.belief} saved={getPrefs()} onPick={(c) => answerHow(m.id, m.belief, c)} />
                ) : m.role === 'error' ? (
                  <div className="rounded-2xl border border-red-500/40 bg-red-950/40 px-4 py-3 text-sm text-red-200">
                    {m.text}
                    {m.retry && (
                      <button onClick={() => send(m.retry)} className="block mt-2 text-xs font-semibold text-white underline">Try again</button>
                    )}
                  </div>
                ) : (
                  <div>
                    <div className="max-w-[85%] rounded-2xl rounded-bl-md bg-slate-800 border border-slate-700 px-4 py-3 text-sm text-slate-100">{m.text}</div>
                    {m.suggest && (
                      <div className="mt-2 flex flex-wrap gap-2">
                        {EXAMPLES.slice(0, 3).map((ex) => (
                          <button key={ex} onClick={() => send(ex)} className="text-xs px-3 py-1.5 rounded-full bg-slate-800 border border-slate-700 text-slate-200 hover:border-blue-400">Try: {ex}</button>
                        ))}
                      </div>
                    )}
                    {m.data && (
                      <StrategyCard data={m.data} belief={m.belief} riskProfile={m.risk || risk} onRerun={(r) => send(m.belief, r, m.prefs || undefined, { reply: `Here's a ${RISK_LABEL[r].toLowerCase()} version.` })}
                        onRefine={(o) => send(`${m.belief} (${o})`, m.risk || undefined, m.prefs || undefined, { reply: "Here's how you could trade that." })}
                        prefs={m.prefs} onTune={(p) => send(m.belief, m.risk || undefined, { ...p, budget_usd: m.prefs?.budget_usd || 0, horizon_days: m.prefs?.horizon_days || 0 })} />
                    )}
                    {m.data?.belief_id && (m.data.picks || []).some((p) => p.shown) && (
                      <HowSure key={`sure-${m.data.belief_id}`} beliefId={m.data.belief_id} direction={m.data.interpretation?.direction} horizonDays={m.data.interpretation?.horizon_days} inChat />
                    )}
                    {m.data?.belief_id && (m.data.picks || []).some((p) => p.shown) && (
                      <WrongIf key={m.data.belief_id} beliefId={m.data.belief_id} picks={(m.data.picks || []).filter((p) => p.shown).slice(0, 3)} direction={m.data.interpretation?.direction} horizonDays={m.data.interpretation?.horizon_days} compact inChat />
                    )}
                  </div>
                )}
              </motion.div>
            ))}
          </AnimatePresence>

          {loading && (
            <div className="rounded-2xl rounded-bl-md bg-slate-800/90 border border-slate-700 px-4 py-3 text-sm max-w-xs" role="status" aria-live="polite">
              <ul className="space-y-1.5">
                {STAGES.map((label, i) => (
                  <li key={label} className={`flex items-center gap-2.5 ${i < stage ? 'text-slate-400' : i === stage ? 'text-white' : 'text-slate-600'}`}>
                    {i < stage ? (
                      <span className="w-4 h-4 rounded-full bg-green-500/20 text-green-400 text-[10px] flex items-center justify-center">✓</span>
                    ) : i === stage ? (
                      <motion.span className="w-4 h-4 rounded-full border-2 border-blue-400 border-t-transparent" animate={{ rotate: 360 }} transition={{ repeat: Infinity, duration: 0.8, ease: 'linear' }} />
                    ) : (
                      <span className="w-4 h-4 rounded-full border border-slate-600" />
                    )}
                    {label}
                  </li>
                ))}
              </ul>
            </div>
          )}
          <div ref={endRef} />
        </div>
      </main>

      <div className="fixed left-0 right-0 bottom-16 z-30 px-3" style={{ paddingBottom: 'env(safe-area-inset-bottom)' }}>
        <form
          onSubmit={(e) => { e.preventDefault(); send(); }}
          className="max-w-lg mx-auto flex items-center gap-2 bg-slate-900 border border-slate-700 rounded-full px-2 py-1.5"
        >
          <button
            type="button"
            onClick={speak}
            aria-label={listening ? 'Listening' : 'Speak your belief'}
            className={`w-9 h-9 rounded-full flex items-center justify-center ${listening ? 'bg-red-500 animate-pulse' : 'text-slate-400 hover:text-white'}`}
          >
            <svg className="w-4 h-4" fill="currentColor" viewBox="0 0 24 24" aria-hidden="true">
              <path d="M12 14c1.66 0 3-1.34 3-3V5c0-1.66-1.34-3-3-3S9 3.34 9 5v6c0 1.66 1.34 3 3 3z" />
              <path d="M17 11c0 2.76-2.24 5-5 5s-5-2.24-5-5H5c0 3.53 2.61 6.43 6 6.92V21h2v-3.08c3.39-.49 6-3.39 6-6.92h-2z" />
            </svg>
          </button>
          <label htmlFor="belief-input" className="sr-only">Your belief</label>
          <input
            id="belief-input"
            ref={inputRef}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="What do you believe?"
            maxLength={1000}
            className="flex-1 min-w-0 bg-transparent text-base text-white placeholder-slate-500 focus:outline-none"
            disabled={loading}
          />
          <button
            type="submit"
            disabled={!input.trim() || loading}
            aria-label="Send"
            className="w-9 h-9 rounded-full flex items-center justify-center bg-blue-600 hover:bg-blue-500 disabled:bg-slate-800 disabled:text-slate-600"
          >
            <svg className="w-4 h-4" fill="currentColor" viewBox="0 0 24 24" aria-hidden="true"><path d="M2.01 21L23 12 2.01 3 2 10l15 2-15 2z" /></svg>
          </button>
        </form>
      </div>

      <BottomNavigation />
    </div>
  );
}
