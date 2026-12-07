// Home: start with a belief, see what's hot, jump to your calls and tools.
import { LogoMark, Wordmark } from './ui/Logo';
import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import { ShoppingBasket, ArrowRight, Activity, CircleHelp } from 'lucide-react';
import BottomNavigation from './BottomNavigation';
import { recentBeliefs } from '../lib/recent';
import { useMovers } from './MoversFeed';
import { signedPct, pctTone, TONE } from '../lib/figures';
import { FaceIdCard } from './AccountPage';
import { useAccount, initials } from '../lib/auth';
import AlertsCard from './AlertsCard';
import InstallCard, { useInstallOffer } from './InstallCard';
import { snoozed as installSnoozed } from '../lib/install';
import { needsHomeScreen } from '../lib/push';

const ROTATE = [
  'plumbing demand is about to boom',
  'potatoes are in demand',
  'everyone is getting a pet',
  'air travel slows down next year',
  'AI needs way more electricity',
  'people are eating out less',
];

const MORE = [
  { path: '/close-call', icon: CircleHelp, title: 'Close Call', body: 'Yes or no: will it close above the line?' },
  { path: '/brain', icon: Activity, title: 'Watch the brain learn', body: 'Every belief makes it smarter' },
  { path: '/basket-builder', icon: ShoppingBasket, title: 'Build a basket', body: 'A goal, turned into a simple fund mix' },
];

export default function ToolSelectorPage() {
  const navigate = useNavigate();
  const [text, setText] = useState('');
  const [i, setI] = useState(0);
  const moving = useMovers().data?.items || [];
  const [faceAsk, setFaceAsk] = useState(() => { try { return !localStorage.getItem('mp_faceid_asked'); } catch { return false; } });
  const [alertAsk, setAlertAsk] = useState(() => { try { return !localStorage.getItem('mp_alerts_asked'); } catch { return false; } });
  const alertDone = () => { try { localStorage.setItem('mp_alerts_asked', '1'); } catch { /* private mode */ } setAlertAsk(false); };
  const faceDone = () => { try { localStorage.setItem('mp_faceid_asked', '1'); } catch { /* private mode */ } setFaceAsk(false); };
  const recent = recentBeliefs();
  const acc = useAccount();
  // The home-screen offer comes after someone has made a call on this device (never on a first visit), one ask at a time.
  const [installAsk, setInstallAsk] = useState(true);
  const installOffer = useInstallOffer({ respectSnooze: true });
  const [installSeen, setInstallSeen] = useState(false);   // stays up after a yes, to show "Added", until the card closes
  const showInstall = installAsk && (installSeen || (!!installOffer && recent.length > 0 && !(acc && faceAsk)));
  useEffect(() => { if (showInstall && !installSeen) setInstallSeen(true); }, [showInstall, installSeen]);

  useEffect(() => {
    const id = setInterval(() => setI((x) => (x + 1) % ROTATE.length), 2600);
    return () => clearInterval(id);
  }, []);

  const go = (b) => {
    const belief = (b ?? text).trim();
    navigate(belief ? `/chat?b=${encodeURIComponent(belief)}&go=1` : '/chat');
  };

  return (
    <div className="min-h-screen mp-bg text-white pb-28 overflow-x-hidden">
      <div className="max-w-lg mx-auto px-5" style={{ paddingTop: 'max(1.5rem, env(safe-area-inset-top))' }}>
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <LogoMark size={28} />
            <Wordmark className="text-[15px]" />
          </div>
          {acc ? (
            <button onClick={() => navigate('/account')} aria-label="Your account" className="w-9 h-9 rounded-full bg-slate-800 border border-slate-700 flex items-center justify-center text-sm font-semibold">
              {initials(acc)}
            </button>
          ) : (
            <button onClick={() => navigate('/account?mode=login')} className="text-sm font-semibold text-white border border-slate-700 rounded-full px-4 py-1.5 hover:border-slate-500">
              Log in
            </button>
          )}
        </div>

        <h1 className="mt-10 text-[3.4rem] leading-[0.95]">
          Your hunch.<br /><span className="mp-gradient-text">Real stocks.</span>
        </h1>
        <p className="mt-3 text-slate-400">Say what you think will happen. We find the stocks it moves.</p>

        {/* The belief box */}
        <form onSubmit={(e) => { e.preventDefault(); go(); }} className="mt-7 rounded-2xl border border-slate-700 bg-slate-900 p-4 focus-within:border-slate-500 transition-colors">
          <label htmlFor="home-belief" className="text-xs text-slate-500 font-medium">I believe…</label>
          <div className="relative mt-0.5">
            <input
              id="home-belief"
              value={text}
              onChange={(e) => setText(e.target.value)}
              maxLength={1000}
              className="w-full bg-transparent text-xl text-white focus:outline-none py-1.5"
              autoComplete="off"
            />
            {!text && (
              <div className="pointer-events-none absolute inset-0 flex items-center text-xl text-slate-600 overflow-hidden">
                <AnimatePresence mode="wait">
                  <motion.span key={i} initial={{ y: 14, opacity: 0 }} animate={{ y: 0, opacity: 1 }} exit={{ y: -14, opacity: 0 }} transition={{ duration: 0.3 }} className="truncate">
                    {ROTATE[i]}
                  </motion.span>
                </AnimatePresence>
              </div>
            )}
          </div>
          <button type="submit" className="mt-3 w-full rounded-xl bg-blue-600 hover:bg-blue-500 active:scale-[0.99] transition py-3 font-semibold flex items-center justify-center gap-2">
            Show me how to trade it <ArrowRight className="w-4 h-4" aria-hidden />
          </button>
        </form>

        {/* Recent */}
        {recent.length > 0 && (
          <div className="mt-3 flex flex-wrap gap-2">
            {recent.slice(0, 3).map((r) => (
              <button key={r} onClick={() => go(r)} className="text-sm px-3 py-1.5 rounded-full border border-slate-800 text-slate-300 hover:border-slate-600 max-w-full truncate">↻ {r}</button>
            ))}
          </div>
        )}

        {acc && faceAsk && (
          <div className="mt-6">
            <FaceIdCard compact onDone={faceDone} />
            <button onClick={faceDone} className="mt-1 w-full text-center text-xs text-slate-500 hover:text-slate-300">Not now</button>
          </div>
        )}

        {showInstall && (
          <div className="mt-6"><InstallCard ask onDone={() => setInstallAsk(false)} /></div>
        )}

        {/* On iPhone the alerts card's only step is Add to Home Screen, so it waits while that ask is snoozed, and never
            follows straight after the install card in the same visit. */}
        {alertAsk && !(acc && faceAsk) && !showInstall && !installSeen && !(needsHomeScreen() && installSnoozed()) && (
          <div className="mt-6 relative">
            <AlertsCard compact onDone={alertDone} />
            <button onClick={alertDone} aria-label="Not now" className="absolute top-2 right-3 text-xs text-slate-400 hover:text-slate-200">Not now</button>
          </div>
        )}

        {/* Moving now: today's news as hunches */}
        {moving.length > 0 && (
          <div className="mt-9">
            <div className="flex items-baseline justify-between">
              <h2 className="text-2xl">Moving now</h2>
              <button onClick={() => navigate('/trending')} className="text-sm text-slate-400 hover:text-white">See all</button>
            </div>
            <div className="mt-3 flex gap-2.5 overflow-x-auto pb-1 -mx-5 px-5 snap-x">
              {moving.slice(0, 5).map((m) => (
                <button key={m.headline} onClick={() => navigate('/trending')}
                  className="snap-start shrink-0 w-64 text-left rounded-2xl border border-slate-800 bg-slate-900 p-3.5 hover:border-slate-600">
                  <div className="text-sm font-medium leading-snug line-clamp-2">{m.headline}</div>
                  <div className="mt-2.5 flex flex-wrap gap-x-3 gap-y-1 text-xs tabular-nums">
                    {m.companies.slice(0, 3).map((c) => (
                      <span key={c.ticker}>
                        <span className="font-semibold text-white">{c.ticker}</span>
                        {c.change != null && <span className={TONE[pctTone(c.change)]}> {signedPct(c.change)}</span>}
                      </span>
                    ))}
                  </div>
                </button>
              ))}
            </div>
          </div>
        )}

        {/* Everything else, as one quiet list */}
        <div className="mt-9 divide-y divide-slate-800 border-y border-slate-800">
          {MORE.map((t) => {
            const Icon = t.icon;
            return (
              <button key={t.path} onClick={() => navigate(t.path)} className="w-full flex items-center gap-3 py-3.5 text-left group">
                <Icon className="w-5 h-5 text-slate-500 shrink-0" aria-hidden />
                <span className="flex-1 min-w-0">
                  <span className="block font-medium">{t.title}</span>
                  <span className="block text-sm text-slate-500 truncate">{t.body}</span>
                </span>
                <ArrowRight className="w-4 h-4 text-slate-600 group-hover:text-slate-300" aria-hidden />
              </button>
            );
          })}
        </div>

        <p className="mt-8 text-xs text-slate-600">For education, not investment advice. A MuLabs product.</p>
      </div>
      <BottomNavigation />
    </div>
  );
}
