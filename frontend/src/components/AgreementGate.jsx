// One-time User Agreement screen for signed-in accounts that haven't accepted the current version (accounts made
// before the agreement existed, or after a new version). Wraps every route; /terms and /privacy stay readable.
import React, { useEffect, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { useAccount, logout } from '../lib/auth';
import { agreementStatus, acceptAgreement, gateDecision, hasPending, knownAccepted, rememberAccepted } from '../lib/agreement';
import { AGREEMENT_UPDATED } from '../legal/agreement';
import { PlanCard } from './LegalPages';

const OPEN = ['/terms', '/privacy', '/delete-account', '/welcome', '/verify', '/reset'];

export default function AgreementGate({ children }) {
  const acc = useAccount();
  const loc = useLocation();
  const id = acc?.id || null;
  const [state, setState] = useState(null); // {id, mode: 'ok' | 'ask'}
  const [tick, setTick] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState(null);

  useEffect(() => {
    if (!id) { setState(null); return undefined; }
    let live = true;
    (async () => {
      let s = null;
      try { s = await agreementStatus(); } catch { s = null; }
      if (!live) return;
      const d = gateDecision(s, hasPending(acc?.email));
      if (d === 'auto') {
        try { await acceptAgreement(id); if (live) setState({ id, mode: 'ok' }); } catch { if (live) setState({ id, mode: 'ask' }); }
        return;
      }
      if (d === 'ok' && s && !s.needed) rememberAccepted(id);
      setState({ id, mode: d === 'ask' ? 'ask' : 'ok' });
    })();
    return () => { live = false; };
  }, [id]); // eslint-disable-line react-hooks/exhaustive-deps

  if (!id || OPEN.includes(loc.pathname)) return children;
  // Until the check answers, devices that saw this account accept go straight in; others wait a moment.
  const mode = state?.id === id ? state.mode : (knownAccepted(id) ? 'ok' : 'wait');
  if (mode === 'ok') return children;
  if (mode === 'wait') return <div className="min-h-screen bg-slate-950 text-slate-400 flex items-center justify-center">Loading…</div>;

  const agree = async () => {
    setBusy(true); setErr(null);
    try { await acceptAgreement(id); setState({ id, mode: 'ok' }); } catch (e) { setErr(e.message); } finally { setBusy(false); }
  };
  return (
    <div className="min-h-screen mp-bg text-white">
      <div className="max-w-lg mx-auto px-4 pb-10" style={{ paddingTop: 'max(2rem, env(safe-area-inset-top))' }}>
        <h1 className="text-2xl font-extrabold tracking-tight">One thing before you continue</h1>
        <p className="mt-2 text-sm text-slate-300">
          We've added a User Agreement (updated {AGREEMENT_UPDATED}). Everyone with an account needs to accept it once.
        </p>
        <ul className="mt-4 space-y-2 text-sm text-slate-200">
          {[
            'MarketPlayground is for education and practice. It is not investment, legal or tax advice.',
            "We aren't a broker or investment adviser, and we owe you no fiduciary duty.",
            'AI ideas can be wrong, and practice results don\'t predict real ones.',
            'Trading can lose money, options especially, sometimes more than you expect. Every decision is yours.',
            'You must be 18 or older.',
          ].map((t) => <li key={t} className="flex gap-2"><span className="text-blue-300">•</span><span>{t}</span></li>)}
        </ul>
        <PlanCard className="mt-4" />
        <label className="mt-5 flex items-start gap-3 rounded-2xl border border-slate-700 bg-slate-900/70 p-3.5">
          <input type="checkbox" checked={tick} onChange={(e) => setTick(e.target.checked)} className="mt-0.5 w-5 h-5 shrink-0 accent-blue-500" />
          <span className="text-sm text-slate-200">
            I have read and agree to the <Link to="/terms" className="underline text-blue-300 font-semibold">User Agreement</Link>
            {' '}(see also the <Link to="/privacy" className="underline text-blue-300">Privacy notice</Link>), and I'm 18 or older.
          </span>
        </label>
        {err && <div className="mt-3 rounded-2xl bg-red-950/50 border border-red-500/40 px-3.5 py-2.5 text-sm text-red-200" role="alert">{err}</div>}
        <button onClick={agree} disabled={!tick || busy}
          className="mt-4 w-full rounded-2xl bg-blue-600 hover:bg-blue-500 disabled:opacity-50 py-3.5 font-bold">
          {busy ? 'One moment…' : 'Agree and continue'}
        </button>
        <button onClick={() => logout()} className="mt-3 w-full text-center text-sm text-slate-400 underline">
          Not now: log out
        </button>
      </div>
    </div>
  );
}
