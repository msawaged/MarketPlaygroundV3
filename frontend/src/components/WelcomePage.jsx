// First screen for anyone who isn't logged in.
import React, { useEffect, useState } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { LogoMark, Wordmark } from './ui/Logo';
import { getShareCard, yesnoScorecard } from '../lib/api';
import { wantsCloseCall, teaser } from '../lib/closeCallTeaser';

// Someone tapped a shared call (/c/<id> lands here with ?ref=card&c=<id>): show that call, as graded so far, in place
// of the example. Stored grades only; a miss looks like a win, unchecked days say so.
function SharedCall({ c }) {
  const tone = { ahead: 'border-green-500/40 bg-green-500/10 text-green-200', behind: 'border-red-500/40 bg-red-500/10 text-red-200', pending: 'border-slate-700 bg-slate-950/70 text-slate-400' };
  const pts = (v) => `${v > 0 ? '+' : ''}${(v * 100).toFixed(1)} pts`;
  return (
    <div className="w-full rounded-2xl bg-slate-900 border border-slate-800 p-4 text-left" aria-label="Shared call">
      <div className="text-xs text-slate-500">Shared call{c.made_label ? ` · made ${c.made_label}` : ''}</div>
      <div className="mt-1 font-semibold break-words">“{c.text}”</div>
      {c.pick && <div className="mt-1 text-sm text-slate-400">{(c.picks && c.picks.length ? c.picks : [c.pick.ticker]).join(', ')}{c.direction_word ? ` · calling ${c.direction_word}` : ''}{c.sure != null ? ` · said ${c.sure}% sure` : ''}</div>}
      <div className="mt-3 grid gap-2" style={{ gridTemplateColumns: `repeat(${Math.min(c.checks.length, 5)}, minmax(0, 1fr))` }}>
        {c.checks.slice(0, 5).map((k) => (
          <div key={k.days} className={`rounded-2xl border px-2.5 py-2 ${tone[k.status]}`}>
            <div className="text-[11px] font-semibold text-slate-400">{k.days} days</div>
            <div className="text-sm font-bold whitespace-nowrap">{k.status === 'pending' ? 'not yet' : pts(k.vs_spy)}</div>
          </div>
        ))}
      </div>
      <div className="mt-2 text-xs text-slate-400">{c.direction === 'volatile' ? 'How much more it moved than the S&P 500, up or down.' : 'vs the S&P 500, in the direction called.'}{c.measured_on ? ` Graded on ${c.measured_on}.` : ''} Practice money.</div>
    </div>
  );
}

// Came for Close Call (a bio link like /close-call?ref=tt): show the brain's real open questions with the market's
// odds, so the first screen is the thing they tapped for, not a generic pitch.
const dayTxt = (iso) => new Date(`${iso}T12:00:00`).toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' });
function CloseCallPreview({ t }) {
  return (
    <div className="w-full rounded-2xl border border-slate-800 bg-slate-900 text-left" aria-label="Today's Close Call questions">
      <div className="px-4 pt-3 pb-2 text-xs text-slate-500">{t.title}</div>
      {t.rows.map((r) => (
        <div key={r.key} className="flex items-center justify-between gap-3 px-4 py-2.5 border-t border-slate-800 text-sm">
          <span className="min-w-0">
            <span className="block">{r.question} <span className="whitespace-nowrap">on {dayTxt(r.expiration)}{r.early ? ' (1 pm close)' : ''}?</span></span>
            {r.spot && <span className="block text-[11px] text-slate-500 tabular-nums">{r.spot}</span>}
          </span>
          <span className="shrink-0 text-right">
            <span className="block text-[11px] text-slate-500">market said</span>
            <span className="block font-semibold tabular-nums text-blue-300">{r.odds}</span>
          </span>
        </div>
      ))}
      {t.settled && t.settled.length > 0 && (
        <>
          <div className="px-4 pt-3 pb-2 border-t border-slate-800 text-xs text-slate-500">{t.settledTitle}</div>
          {t.settled.map((r) => (
            <div key={r.key} className="flex items-center justify-between gap-3 px-4 py-2.5 border-t border-slate-800 text-sm">
              <span className="min-w-0">
                <span className="block">{r.question}?</span>
                <span className="block text-[11px] text-slate-500 tabular-nums">{r.asked && <><span className="whitespace-nowrap">{r.asked}</span>{' · '}</>}<span className="whitespace-nowrap">market said {r.odds}</span>{' · '}<span className="whitespace-nowrap">{r.closed}</span></span>
              </span>
              <span className="shrink-0 text-right">
                <span className="block text-[11px] text-slate-500">came true</span>
                <span className="block font-semibold text-slate-100">{r.answer}</span>
              </span>
            </div>
          ))}
        </>
      )}
      <div className="px-4 py-3 border-t border-slate-800 text-xs text-slate-400">
        Odds and prices are from when the brain asked, read from real option prices. {t.record || 'Graded after each closing day.'} Practice money.
      </div>
    </div>
  );
}

// Came from a "Invest in this" / "See the other side" tap (next=/chat?b=<belief>): show that belief, so the first
// screen is about the idea they tapped, not an unrelated example.
export function beliefFromNext(next) {
  try {
    const u = new URL(next, 'https://x.invalid');
    if (u.pathname !== '/chat') return '';
    const b = (u.searchParams.get('b') || '').trim();
    return b.length > 200 ? `${b.slice(0, 197).trimEnd()}…` : b;
  } catch { return ''; }
}

const localToday = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };

export default function WelcomePage() {
  const navigate = useNavigate();
  const loc = useLocation();
  const next = new URLSearchParams(loc.search).get('next') || '/select-tool';
  const shared = new URLSearchParams(loc.search).get('c');
  const [card, setCard] = useState(null);
  useEffect(() => { if (shared) getShareCard(shared).then(setCard).catch(() => {}); }, [shared]);
  const forCC = !shared && wantsCloseCall(next);
  const belief = !shared && !forCC ? beliefFromNext(next) : '';
  const [cc, setCc] = useState(null);
  useEffect(() => { if (forCC) yesnoScorecard().then((sc) => setCc(teaser(sc, localToday()))).catch(() => {}); }, [forCC]);
  const go = (mode) => navigate(`/account?${mode ? `mode=${mode}&` : ''}next=${encodeURIComponent(next)}`);
  return (
    <div className="min-h-screen mp-bg text-white flex flex-col">
      <div className="max-w-sm w-full mx-auto px-6 flex-1 flex flex-col" style={{ paddingTop: 'max(2rem, env(safe-area-inset-top))', paddingBottom: 'max(1.5rem, env(safe-area-inset-bottom))' }}>
        <div className="flex items-center gap-2"><LogoMark size={28} title="MarketPlayground" /><Wordmark className="text-[15px]" /></div>
        <div className="flex-1 flex flex-col justify-center py-10">
          <h1 className="text-[3.2rem] leading-[0.95]">{card ? <>What's<br />your call?</> : forCC ? <>Will it close<br /><span className="mp-gradient-text">above?</span></> : <>Got an idea?<br /><span className="mp-gradient-text">Trade it.</span></>}</h1>
          <p className="mt-4 text-slate-400">{forCC ? 'Close Call: pick a stock, a price and a day. See the market\'s odds, answer yes or no, practice free.' : 'Type a hunch about the world. Get the real stocks it moves. Practice free.'}</p>
          <div className="mt-8">
            {card ? <SharedCall c={card} /> : forCC ? (cc && <CloseCallPreview t={cc} />) : belief ? (
            <div className="w-full rounded-2xl border border-slate-800 bg-slate-900 px-4 py-3 text-left" aria-label="Your idea">
              <div className="text-xs text-slate-500">Your idea</div>
              <div className="mt-1 text-[15px] break-words">“{belief}”</div>
              <div className="mt-2 text-sm text-slate-400">Next: the real stocks it moves, ready to try with practice money.</div>
            </div>
            ) : (
            /* An example, so nobody mistakes this for a yes/no betting app */
            <div className="w-full rounded-2xl border border-slate-800 bg-slate-900 text-left" aria-label="Example">
              <div className="px-4 py-3 border-b border-slate-800 text-[15px]">“People will travel more next summer”</div>
              {[['Delta Air Lines', 'DAL'], ['Booking', 'BKNG']].map(([n, t]) => (
                <div key={t} className="flex items-center justify-between px-4 py-2.5 text-sm">
                  <span>{n} <span className="text-slate-500">{t}</span></span>
                  <span className="text-blue-300">Buy shares</span>
                </div>
              ))}
            </div>
            )}
          </div>
        </div>
        <div className="flex flex-col gap-2.5">
          <button onClick={() => go('')} className="py-3.5 rounded-xl bg-blue-600 hover:bg-blue-500 font-semibold">Create a free account</button>
          <button onClick={() => go('login')} className="py-3.5 rounded-xl border border-slate-700 hover:border-slate-500 font-semibold">Log in</button>
        </div>
        <div className="mt-5 flex flex-wrap justify-center gap-x-4 gap-y-1 text-sm text-slate-400 whitespace-nowrap">
          <button onClick={() => navigate('/trending')} className="hover:text-white">Today's news</button>
          <button onClick={() => navigate('/brain')} className="hover:text-white">Watch the brain</button>
          <a href="/terms" className="hover:text-white">Terms</a>
          <a href="/privacy" className="hover:text-white">Privacy</a>
        </div>
      </div>
    </div>
  );
}
