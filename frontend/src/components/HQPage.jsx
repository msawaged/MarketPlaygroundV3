// Agent HQ (owner only): every agent at one table, and one meeting thread with Murad.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import Page, { Card } from './ui/Page';
import { hqBoard, hqPost } from '../lib/api';

const COLORS = { cto: 'bg-blue-500', chair: 'bg-white', builder: 'bg-orange-500', health: 'bg-emerald-500', reel: 'bg-pink-500', scout: 'bg-amber-500', brain: 'bg-violet-500', polish: 'bg-cyan-500', growth: 'bg-lime-500', web: 'bg-sky-300' };
const ago = (iso) => {
  if (!iso) return 'not yet';
  const m = Math.round((Date.now() - new Date(iso)) / 60000);
  if (m < 60) return `${Math.max(1, m)} min ago`;
  const h = Math.round(m / 60);
  return h < 36 ? `${h} h ago` : `${Math.round(h / 24)} days ago`;
};
const clock = (d) => d.toLocaleString('en-US', { hour: 'numeric', minute: '2-digit' });
const dayDiff = (d) => { const a = new Date(d); a.setHours(0, 0, 0, 0); const b = new Date(); b.setHours(0, 0, 0, 0); return Math.round((a - b) / 86400000); };
// A past time with its day: "Today 9:30 PM", "Yesterday ...", "Fri ..." within the week, else the date ("Nov 13, 4:40 PM"),
// so a reply from 8 days ago doesn't read like last night's.
const when = (iso) => {
  if (!iso) return '';
  const d = new Date(iso), dd = dayDiff(d);
  if (dd === 0) return `Today ${clock(d)}`;
  if (dd === -1) return `Yesterday ${clock(d)}`;
  if (dd > -7 && dd < 0) return `${d.toLocaleString('en-US', { weekday: 'short' })} ${clock(d)}`;
  return d.toLocaleString('en-US', { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' });
};
// A future run, in this phone's own time zone: "in 9 min", "in 3 h (12:51 AM)", "Mon 7:47 AM".
const until = (iso) => {
  if (!iso) return '';
  const d = new Date(iso), m = Math.max(1, Math.round((d - Date.now()) / 60000));
  if (m < 60) return `in ${m} min`;
  if (m < 12 * 60) return `in ${Math.round(m / 60)} h (${clock(d)})`;
  const dd = dayDiff(d);
  return `${dd === 0 ? 'today' : dd === 1 ? 'tomorrow' : d.toLocaleString('en-US', { weekday: 'short' })} ${clock(d)}`;
};
// What an agent's reply answers: Murad's own message (quoted), a topic, or nothing (a routine update after a run).
const reLabel = (t) => (t.re_id != null ? (t.re_body ? `re your “${t.re_body}”` : `re your message #${t.re_id}`)
  : t.re ? `re: ${t.re}` : 'update');
const NEEDS_SHOWN = 4;
// Hours as a span: "20 h", "3 days".
const span = (h) => (h < 36 ? `${Math.round(h)} h` : `${Math.round(h / 24)} days`);
const initials = (n) => n.replace(/[^A-Za-z ]/g, '').split(' ').filter(Boolean).slice(0, 2).map((w) => w[0]).join('').toUpperCase();

function Avatar({ k, name, size = 'w-10 h-10' }) {
  return <div className={`${size} shrink-0 rounded-full ${COLORS[k] || 'bg-slate-500'} flex items-center justify-center text-xs font-black text-slate-950`}>{initials(name)}</div>;
}

export default function HQPage() {
  const [b, setB] = useState(null);
  const [err, setErr] = useState('');
  const [to, setTo] = useState('all');
  const [text, setText] = useState('');
  const [sending, setSending] = useState(false);
  const [open, setOpen] = useState(null);
  const [allNeeds, setAllNeeds] = useState(false);
  const end = useRef(null);

  const load = useCallback(() => {
    hqBoard().then((r) => { setB(r); setErr(''); }).catch((e) => setErr(e.message || 'Could not load.'));
  }, []);
  useEffect(() => { load(); const id = setInterval(load, 60000); return () => clearInterval(id); }, [load]);
  useEffect(() => { end.current?.scrollIntoView({ block: 'end' }); }, [b?.thread?.length]);

  const send = async (e) => {
    e.preventDefault();
    if (!text.trim()) return;
    setSending(true);
    try { await hqPost(text.trim(), to); setText(''); load(); } catch (x) { setErr(x.message); }
    finally { setSending(false); }
  };

  if (err && !b) return <Page title="Agent HQ"><Card className="mt-6 text-sm text-amber-200">{/sign in/i.test(err) ? <>Sign in with your owner account, then come back. <a className="text-blue-300 underline" href="/account">Sign in</a></> : /owner/i.test(err) ? 'This account isn\'t the owner account. Sign out and sign in with your main email.' : err}</Card></Page>;
  if (!b) return <Page title="Agent HQ"><div className="mt-6 h-64 rounded-3xl bg-slate-800/50 animate-pulse" /></Page>;

  const name = (k) => (k === 'all' ? 'Everyone' : b.agents.find((a) => a.key === k)?.name || k);
  // Who reads a message to `to`, and when: the chair reads every message each hour; the agent itself at its next run.
  const chair = b.agents.find((a) => a.key === 'chair');
  const target = b.agents.find((a) => a.key === to);
  // The message box sits under the table and the thread; on a phone that's several screens down.
  const toComposer = () => { const el = document.getElementById('hq-input'); el?.scrollIntoView({ behavior: 'smooth', block: 'center' }); el?.focus({ preventScroll: true }); };
  const needs = allNeeds ? b.needs : b.needs.slice(0, NEEDS_SHOWN);
  const quiet = b.agents.filter((a) => a.quiet_h != null);
  const readNote = to === 'cto'
    ? 'The CTO only reads HQ when you chat with it in the build chat.'
    : [chair?.next_run && `The meeting chair checks for messages ${until(chair.next_run)}${to === 'all' ? ' and wakes whoever needs to act.' : '.'}`,
       to !== 'all' && to !== 'chair' && target?.next_run && `${target.name}'s next run: ${until(target.next_run)}.`]
      .filter(Boolean).join(' ') || 'Agents pick this up on their next run.';

  return (
    <Page title="Agent HQ" subtitle="Everyone at one table. Talk to all of them or one. They read it when they start and answer when they finish.">
      <button type="button" onClick={toComposer} className="mt-4 w-full rounded-2xl bg-blue-600 px-4 py-2.5 text-sm font-bold">Write to the team ↓</button>
      {b.needs.length > 0 && (
        <Card className="mt-4 border-amber-400/50 bg-amber-500/[0.07]">
          <div className="text-xs text-amber-300 font-medium">Needs you ({b.needs.length}){b.needs.length > NEEDS_SHOWN && !allNeeds ? ` · newest ${NEEDS_SHOWN}` : ''}</div>
          <ul className="mt-2 space-y-2 text-sm">
            {needs.map((n, i) => (
              <li key={i} className="flex gap-2"><Avatar k={n.agent} name={n.name} size="w-6 h-6" /><span><b>{n.name}:</b> {n.need} {n.at && <span className="text-[11px] text-slate-400 whitespace-nowrap">· {ago(n.at)}</span>}</span></li>
            ))}
          </ul>
          {b.needs.length > NEEDS_SHOWN && (
            <button type="button" onClick={() => setAllNeeds(!allNeeds)} className="mt-2 text-xs font-semibold text-amber-200 underline">
              {allNeeds ? 'Show fewer' : `Show all ${b.needs.length}`}
            </button>
          )}
        </Card>
      )}

      {b.installs && (
        <Card className="mt-4 !p-3">
          <div className="text-xs text-slate-400 font-semibold">Home-screen app · last {b.installs.days} days</div>
          <div className="mt-2 grid grid-cols-4 gap-2 text-center tabular-nums">
            {[['Offered', b.installs.shown], ['Added', Math.max(b.installs.accepted, b.installs.installed)], ['Not now', b.installs.dismissed], ['Opened from it', b.installs.opened_standalone]].map(([k, v]) => (
              <div key={k}><div className="text-lg font-extrabold">{v}</div><div className="text-[10px] leading-tight text-slate-400">{k}</div></div>
            ))}
          </div>
          <p className="mt-2 text-[11px] text-slate-500">Devices per day, no names kept. iPhone can't report an add, so watch "Opened from it" there.</p>
        </Card>
      )}

      {b.refs && (
        <Card className="mt-4 !p-3">
          <div className="text-xs text-slate-400 font-semibold">Visits by link tag · last {b.refs.days} days</div>
          {b.refs.tags.length ? (
            <table className="mt-2 w-full text-sm tabular-nums">
              <thead>
                <tr className="text-[10px] leading-tight text-slate-400">
                  <th className="text-left font-normal pb-1">Tag</th>
                  <th className="text-right font-normal pb-1">Visits</th>
                  <th className="text-right font-normal pb-1">Accounts</th>
                  <th className="text-right font-normal pb-1">Close Calls</th>
                  <th className="text-right font-normal pb-1">Ideas</th>
                </tr>
              </thead>
              <tbody>
                {b.refs.tags.slice(0, 12).map((t) => (
                  <tr key={t.ref} className="border-t border-slate-800">
                    <td className="py-1 pr-2 font-semibold break-words">{t.ref}</td>
                    <td className="py-1 text-right">{t.visit}</td>
                    <td className="py-1 text-right">{t.account}</td>
                    <td className="py-1 text-right">{t.close_call}</td>
                    <td className="py-1 text-right">{t.idea}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <p className="mt-2 text-sm text-slate-300">No tagged visits yet.</p>
          )}
          <p className="mt-2 text-[11px] text-slate-500">
            Counts people who open a link ending in <span className="font-mono text-slate-400">?ref=</span>tag (for example{' '}
            <span className="font-mono text-slate-400">/close-call?ref=tt</span> in a TikTok bio, <span className="font-mono text-slate-400">?ref=qr-library</span> on a poster; share cards are <span className="font-mono text-slate-400">card</span>).
            Visits: devices a day. Accounts made, Close Calls answered and ideas made count each device once, up to 30 days after its visit. No names kept.
          </p>
        </Card>
      )}

      <div className="mt-6 text-xs text-slate-400 font-semibold">The table</div>
      {quiet.length > 0 && (
        <p className="mt-2 rounded-2xl border border-amber-400/40 bg-amber-500/[0.07] px-3 py-2 text-xs text-amber-100">
          <b>Quiet longer than their schedule:</b> {quiet.map((a) => `${a.name} (${span(a.quiet_h)})`).join(', ')}.
          {' '}Each is asked to write a status every run, so it either had nothing to report or isn't running. Tap one for details.
        </p>
      )}
      <div className="mt-2 grid grid-cols-1 gap-3">
        {b.agents.map((a) => {
          const s = a.status || {};
          const isOpen = open === a.key;
          return (
            <button key={a.key} onClick={() => setOpen(isOpen ? null : a.key)} className="text-left rounded-2xl border border-slate-700 bg-slate-900/60 p-3 hover:border-blue-400/60">
              <div className="flex items-center gap-3">
                <Avatar k={a.key} name={a.name} />
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold truncate">{a.name}</span>
                    <span className="shrink-0 text-[11px] text-slate-400">{ago(s.updated_at)}</span>
                  </div>
                  <div className="text-xs text-slate-400 truncate">{s.working_on || a.role}</div>
                </div>
              </div>
              <div className="mt-2 flex flex-wrap gap-1.5 text-[11px]">
                <span className="px-2 py-0.5 rounded-full bg-slate-800 text-slate-300">{a.schedule}</span>
                {a.next_run && <span className="px-2 py-0.5 rounded-full bg-slate-800 text-slate-300">next run {until(a.next_run)}</span>}
                {a.quiet_h != null && <span className="px-2 py-0.5 rounded-full bg-amber-500/20 text-amber-200">quiet {span(a.quiet_h)}</span>}
                {a.unread > 0 && <span className="px-2 py-0.5 rounded-full bg-blue-500/20 text-blue-200">{a.unread} unread from you</span>}
                {(s.needs_from_murad || []).length > 0 && <span className="px-2 py-0.5 rounded-full bg-amber-500/20 text-amber-200">needs you</span>}
              </div>
              {isOpen && (
                <div className="mt-3 space-y-1.5 text-sm text-slate-300 border-t border-slate-800 pt-3">
                  <div><span className="text-slate-500">Job: </span>{a.role}</div>
                  <div><span className="text-slate-500">Last run: </span>{s.last_run || 'Hasn\'t checked in yet.'}</div>
                  {a.quiet_h != null && (
                    <div className="text-amber-200">
                      Its schedule is “{a.schedule}”, but its last report was {when(s.updated_at)}, {span(a.quiet_h)} ago. It may have
                      had nothing to report, or it may have stopped: its scheduled task shows whether its runs went through.
                    </div>
                  )}
                  {s.next && <div><span className="text-slate-500">Next: </span>{s.next}</div>}
                  <div className="pt-1"><span onClick={(e) => { e.stopPropagation(); setTo(a.key); document.getElementById('hq-input')?.focus(); }} className="text-blue-300 font-semibold">Message {a.name} →</span></div>
                </div>
              )}
            </button>
          );
        })}
      </div>

      <div className="mt-8 text-xs text-slate-400 font-semibold">Meeting</div>
      <Card className="mt-2 !p-3">
        <div className="max-h-[55vh] overflow-y-auto space-y-3 pr-1">
          {b.thread.length === 0 && <p className="text-sm text-slate-400">No messages yet. Say something to everyone below.</p>}
          {b.thread.map((t, i) => (t.kind === 'murad' ? (
            <div key={i} className="flex justify-end">
              <div className="max-w-[85%] rounded-2xl rounded-br-md bg-blue-600 px-3 py-2 text-sm">
                <div className="text-[10px] text-blue-100/80 mb-0.5">You → {name(t.to)} · {when(t.at)}</div>
                <div className="whitespace-pre-wrap">{t.body}</div>
              </div>
            </div>
          ) : (
            <div key={i} className="flex gap-2">
              <Avatar k={t.agent} name={t.name} size="w-7 h-7" />
              <div className={`max-w-[85%] rounded-2xl rounded-bl-md px-3 py-2 text-sm ${t.kind === 'status' ? 'bg-slate-800/60 text-slate-300' : 'bg-slate-800'}`}>
                <div className="text-[10px] text-slate-400 mb-0.5">{t.name} · {t.kind === 'status' ? 'finished a run' : reLabel(t)} · {when(t.at)}</div>
                <div className="whitespace-pre-wrap">{t.body}</div>
              </div>
            </div>
          )))}
          <div ref={end} />
        </div>
        <form onSubmit={send} className="mt-3 border-t border-slate-800 pt-3">
          <div className="flex gap-1.5 overflow-x-auto pb-2">
            {[{ key: 'all', name: 'Everyone' }, ...b.agents].map((a) => (
              <button type="button" key={a.key} onClick={() => setTo(a.key)} className={`shrink-0 text-xs px-3 py-1.5 rounded-full border ${to === a.key ? 'border-blue-400 bg-blue-500/20 text-white' : 'border-slate-700 text-slate-300'}`}>{a.name}</button>
            ))}
          </div>
          <div className="flex gap-2">
            <textarea id="hq-input" rows={2} value={text} onChange={(e) => setText(e.target.value)} placeholder={`Message ${name(to)}…`}
              className="flex-1 min-w-0 resize-none rounded-2xl bg-slate-800/80 border border-slate-700 px-3 py-2 text-sm text-white placeholder-slate-500 focus:border-blue-400 outline-none" />
            <button disabled={sending || !text.trim()} className="rounded-2xl bg-blue-600 px-4 font-bold disabled:opacity-40">Send</button>
          </div>
          <p className="mt-2 text-[11px] text-slate-500">{readNote}{to !== 'cto' && ' For something urgent, tell the CTO in the build chat.'}</p>
        </form>
      </Card>
    </Page>
  );
}
