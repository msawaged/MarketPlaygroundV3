// Asked before every belief (unless the person chose "remember"): how do you want to trade this?
import React, { useState } from 'react';
import { TrendingUp, Target, Shuffle } from 'lucide-react';
import { GOALS, budgetFromText } from '../../lib/prefs';

const CHOICES = [  // `bits` kept for reference; the card shows only `line` (Dec 2026 trim)
  { id: 'shares', icon: TrendingUp, title: 'Shares', line: 'Own a piece of the company. Any amount, no end date.',
    bits: ['Any amount, even $10', 'No expiration', 'Best when you think something will grow'] },
  { id: 'options', icon: Target, title: 'Options', line: 'Bigger payoff for less money. They expire and can go to zero.',
    bits: ['Win on a rise or a fall', 'Has an end date', 'One contract often costs $100+'] },
  { id: 'auto', icon: Shuffle, title: 'Let the AI decide', line: 'Shares or options, whichever fits each idea.',
    bits: ['Good if you’re not sure', 'You can switch on each idea'] },
];

const BUDGETS = [100, 500, 1000, 5000];
const MAX_BUDGET = 100000; // the practice account starts with $100,000
const TIMES = [{ d: 0, l: 'AI decides' }, { d: 30, l: '1 month' }, { d: 90, l: '3 months' }, { d: 180, l: '6 months' }, { d: 365, l: '1 year' }];

function Chips({ label, items, value, onChange }) {
  return (
    <div className="mt-2.5">
      <div className="text-xs text-slate-500">{label}</div>
      <div className="mt-1.5 flex flex-wrap gap-1.5">
        {items.map((it) => (
          <button key={it.v} onClick={() => onChange(it.v)} aria-pressed={value === it.v}
            className={`text-xs font-medium rounded-full px-3 py-1.5 border ${value === it.v ? 'bg-white border-white text-slate-950' : 'border-slate-700 text-slate-300 hover:border-slate-500'}`}>
            {it.l}
          </button>
        ))}
      </div>
    </div>
  );
}

export default function HowToTrade({ belief, onPick, saved }) {
  const [remember, setRemember] = useState(false);
  const [pickStyle, setPickStyle] = useState(!(saved && saved.remember));
  const [goalStep, setGoalStep] = useState(false);
  // An amount written into the belief ("..., I have $3,000") starts the "How much?" step, so it isn't asked again.
  const said = Math.min(budgetFromText(belief), MAX_BUDGET);
  const [budget, setBudget] = useState(said);
  const [typed, setTyped] = useState(said ? String(said) : '');
  const [days, setDays] = useState(0);
  const pick = (instrument, goal = '') => onPick({ instrument, goal, remember, budget_usd: budget, horizon_days: days });
  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-900 p-4">
      <div className="font-semibold">How do you want to trade “{belief.length > 60 ? belief.slice(0, 57) + '…' : belief}”?</div>
      <Chips label="How much?" value={typed ? -1 : budget} onChange={(v) => { setTyped(''); setBudget(v); }}
        items={[...BUDGETS.map((b) => ({ v: b, l: `$${b.toLocaleString()}` })), { v: 0, l: 'Not sure' }]} />
      <label className={`mt-2 flex items-center gap-2 rounded-xl border px-3 py-2 ${typed ? 'border-slate-500' : 'border-slate-700'}`}>
        <span className="text-xs text-slate-400 shrink-0">Or type your own amount</span>
        <span className="ml-auto text-slate-400 font-bold">$</span>
        <input type="text" inputMode="decimal" placeholder="e.g. 750" value={typed} aria-label="Your own amount in dollars"
          onChange={(e) => {
            const raw = e.target.value.replace(/[^0-9.]/g, '').slice(0, 9);
            setTyped(raw);
            const n = Math.round(Number(raw));
            setBudget(n >= 10 ? Math.min(n, MAX_BUDGET) : 0);
          }}
          className="w-28 bg-transparent text-right font-bold text-white placeholder:text-slate-500 focus:outline-none" />
      </label>
      {said > 0 && typed === String(said) && <p className="text-[11px] text-slate-500 mt-1">From what you wrote. Change it or pick another amount.</p>}
      {typed && Math.round(Number(typed)) < 10 && <p className="text-[11px] text-amber-200 mt-1">The smallest amount is $10.</p>}
      {Number(typed) > MAX_BUDGET && <p className="text-[11px] text-amber-200 mt-1">A practice account starts with ${MAX_BUDGET.toLocaleString()}, so this uses ${MAX_BUDGET.toLocaleString()}. Each idea then checks it against your spare cash.</p>}
      <Chips label="For how long?" value={days} onChange={setDays} items={TIMES.map((t) => ({ v: t.d, l: t.l }))} />
      {!pickStyle ? (
        <div className="mt-3">
          <button onClick={() => onPick({ instrument: saved.instrument || 'auto', goal: saved.goal || '', remember: true, budget_usd: budget, horizon_days: days })}
            className="w-full rounded-xl bg-blue-600 hover:bg-blue-500 py-3 text-sm font-bold">Show me ways to play it</button>
          <button onClick={() => setPickStyle(true)} className="mt-2 text-xs text-slate-400">Change how I trade (now: {saved.instrument === 'options' ? 'options' : saved.instrument === 'shares' ? 'shares' : 'AI picks'})</button>
        </div>
      ) : !goalStep ? (
        <div className="mt-3 grid gap-2">
          {CHOICES.map((c) => (
            <button key={c.id} onClick={() => (c.id === 'options' ? setGoalStep(true) : pick(c.id))}
              className="text-left rounded-xl border border-slate-700 hover:border-slate-500 px-3 py-2.5">
              <div className="text-sm font-bold flex items-center gap-1.5"><c.icon className="w-4 h-4 text-slate-500" aria-hidden />{c.title}</div>
              <div className="text-xs text-slate-400 mt-0.5">{c.line}</div>
            </button>
          ))}
        </div>
      ) : (
        <div className="mt-2.5">
          <div className="text-xs text-slate-300">With options, what matters most?</div>
          <div className="mt-2 grid grid-cols-2 gap-2">
            {GOALS.map((g) => (
              <button key={g.id} onClick={() => pick('options', g.id)}
                className="text-left rounded-xl border border-slate-700 hover:border-slate-500 px-3 py-2">
                <div className="text-sm font-semibold">{g.label}</div>
                <div className="text-[11px] text-slate-400 leading-snug">{g.hint}</div>
              </button>
            ))}
          </div>
          <div className="mt-2 flex gap-4">
            <button onClick={() => pick('options')} className="text-xs font-semibold text-blue-300">Any options strategy</button>
            <button onClick={() => setGoalStep(false)} className="text-xs text-slate-400">Back</button>
          </div>
        </div>
      )}
      {pickStyle && <label className="mt-3 flex items-center gap-2 text-xs text-slate-400">
        <input type="checkbox" checked={remember} onChange={(e) => setRemember(e.target.checked)} className="accent-blue-500" />
        Remember how I trade (I’ll still ask amount and time)
      </label>}
    </div>
  );
}
