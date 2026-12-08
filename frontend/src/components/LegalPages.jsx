// /terms (User Agreement) and /privacy. Text lives in legal/agreement.js (one place, versioned).
import React from 'react';
import { Link } from 'react-router-dom';
import Page, { Card } from './ui/Page';
import { AGREEMENT, AGREEMENT_UPDATED, PRIVACY, PRIVACY_UPDATED, PLAN_LINE } from '../legal/agreement';

export function LegalText({ sections }) {
  return (
    <div className="space-y-4">
      {sections.map(([h, ps], i) => (
        <section key={h}>
          <h2 className="text-base font-bold text-white">{i + 1}. {h}</h2>
          {ps.map((p) => <p key={p.slice(0, 40)} className="mt-1.5 text-sm leading-relaxed text-slate-300">{p}</p>)}
        </section>
      ))}
    </div>
  );
}

export function PlanCard({ className = '' }) {
  return (
    <div className={`rounded-2xl border border-slate-700/70 bg-slate-900/70 px-3.5 py-3 text-sm ${className}`}>
      <div className="text-[11px] font-medium text-slate-400">Plans</div>
      <div className="mt-1"><span className="font-semibold text-green-300">{PLAN_LINE.free}</span></div>
      <div className="text-slate-300">{PLAN_LINE.paid}</div>
    </div>
  );
}

export function TermsPage() {
  return (
    <Page title="User Agreement" subtitle={`Last updated ${AGREEMENT_UPDATED}`}>
      <Card className="mt-5 bg-amber-500/[0.07] border-amber-400/30">
        <p className="text-sm text-amber-100">
          In short: MarketPlayground is for education and practice. It isn't investment advice, we aren't your broker or
          adviser and owe you no fiduciary duty, AI ideas can be wrong, practice results aren't real results, trading can
          lose money, and every decision is yours. You must be 18 or older.
        </p>
      </Card>
      <PlanCard className="mt-3" />
      <Card className="mt-3"><LegalText sections={AGREEMENT} /></Card>
      <p className="mt-4 text-center text-xs text-slate-400">
        See also the <Link to="/privacy" className="underline text-blue-300">Privacy notice</Link> and{' '}
        <Link to="/methods" className="underline text-blue-300">how the numbers work</Link>.
      </p>
    </Page>
  );
}

export function PrivacyPage() {
  return (
    <Page title="Privacy" subtitle={`Last updated ${PRIVACY_UPDATED}`}>
      <Card className="mt-5"><LegalText sections={PRIVACY} /></Card>
      <p className="mt-4 text-center text-xs text-slate-400">
        See also the <Link to="/terms" className="underline text-blue-300">User Agreement</Link>.
      </p>
    </Page>
  );
}
