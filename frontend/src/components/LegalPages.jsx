// /terms (User Agreement), /privacy and /delete-account (the public how-to Google Play asks for). Text lives in legal/agreement.js (one place, versioned).
import React from 'react';
import { Link } from 'react-router-dom';
import Page, { Card } from './ui/Page';
import { AGREEMENT, AGREEMENT_UPDATED, PRIVACY, PRIVACY_UPDATED, PLAN_LINE, CONTACT_EMAIL } from '../legal/agreement';
import { useAccount } from '../lib/auth';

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
        See also the <Link to="/terms" className="underline text-blue-300">User Agreement</Link> and{' '}
        <Link to="/delete-account" className="underline text-blue-300">how to delete your account</Link>.
      </p>
    </Page>
  );
}

// Public page (no sign-in needed to read it): Google Play requires a web link where people can ask to delete their
// account without the app. Two ways: do it yourself on the Account page, or email us. Same facts as the Privacy notice.
export function DeleteAccountPage() {
  const account = useAccount();
  const subject = encodeURIComponent('Delete my MarketPlayground account');
  return (
    <Page title="Delete your account" subtitle="MarketPlayground, by MuLabs">
      <Card className="mt-5">
        <h2 className="text-base font-bold text-white">Do it yourself (takes a minute)</h2>
        <ol className="mt-2 list-decimal space-y-1.5 pl-5 text-sm leading-relaxed text-slate-300">
          <li>Sign in at this website or in the MarketPlayground app (iPhone or Android).</li>
          <li>Open <span className="font-semibold text-white">Account</span>.</li>
          <li>At the bottom, tap <span className="font-semibold text-white">Delete my account</span>, type your password and confirm.</li>
        </ol>
        <Link to="/account" className="mt-4 block w-full rounded-2xl bg-blue-600 py-3 text-center font-bold text-white">
          {account ? 'Go to my Account page' : 'Sign in to delete it'}
        </Link>
      </Card>
      <Card className="mt-3">
        <h2 className="text-base font-bold text-white">Or ask us by email</h2>
        <p className="mt-2 text-sm leading-relaxed text-slate-300">
          Can't sign in, or don't have the app any more? Email{' '}
          <a href={`mailto:${CONTACT_EMAIL}?subject=${subject}`} className="underline text-blue-300 break-all">{CONTACT_EMAIL}</a>{' '}
          from the email address on your account and ask us to delete it. We'll delete it and reply to confirm.
        </p>
      </Card>
      <Card className="mt-3">
        <h2 className="text-base font-bold text-white">What gets deleted, what stays</h2>
        <ul className="mt-2 list-disc space-y-1.5 pl-5 text-sm leading-relaxed text-slate-300">
          <li>Deleted right away: your email, name, password, passkeys (Face ID / Touch ID), your alerts and any brokerage connection, and you're signed out on every device.</li>
          <li>Stays, with nothing linking it to you: the beliefs you wrote and their grades, because the shared learning uses them. On public pages they never showed your name or email.</li>
          <li>Practice money is never real money, so there's nothing to pay out or withdraw.</li>
        </ul>
      </Card>
      <p className="mt-4 text-center text-xs text-slate-400">
        Details in the <Link to="/privacy" className="underline text-blue-300">Privacy notice</Link>.
      </p>
    </Page>
  );
}
