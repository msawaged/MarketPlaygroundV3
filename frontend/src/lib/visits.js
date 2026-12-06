// Visits by link tag (backend/v4/visits.py): a link like /close-call?ref=tt counts a visit for "tt", and the tag is
// kept on this device for 30 days so an account, a Close Call answer or a first idea made later counts for it too
// (each once per device). Counts only, no personal data; Murad sees them on Agent HQ.
import { request, userId } from './api';

const KEY = 'mp_ref';            // {"ref": "tt", "at": ms}
const DONE = 'mp_ref_done:';     // + ref + ':' + kind (account / close_call / idea) -> counted once on this device
const VISIT = 'mp_ref_visit:';   // + ref -> the day this device last counted a visit for it
const KEEP_MS = 30 * 86400000;
const TAG = /^[a-z0-9][a-z0-9_-]{0,23}$/;

function read(k) { try { return localStorage.getItem(k); } catch { return null; } }
function write(k, v) { try { localStorage.setItem(k, v); } catch { /* private mode */ } }

function send(ref, kind) {
  request('/v4/visit/event', { method: 'POST', body: { ref, kind, device_id: userId() } }).catch(() => {});
}

export function currentRef() {
  try {
    const v = JSON.parse(read(KEY) || 'null');
    return v && TAG.test(v.ref) && Date.now() - Number(v.at || 0) < KEEP_MS ? v.ref : null;
  } catch { return null; }
}

// Called once at startup (index.jsx): a ?ref= on the address counts a visit (once a day per device) and is kept.
export function initVisits() {
  if (typeof window === 'undefined') return;
  let ref = null;
  try { ref = (new URLSearchParams(window.location.search).get('ref') || '').trim().toLowerCase(); } catch { /* old browser */ }
  if (!ref || !TAG.test(ref)) return;
  write(KEY, JSON.stringify({ ref, at: Date.now() }));
  const day = new Date().toISOString().slice(0, 10);
  if (read(VISIT + ref) !== day) { write(VISIT + ref, day); send(ref, 'visit'); }
}

// After a new account ('account'), a Close Call answer ('close_call') or an idea ('idea'): counted once per device for the tag it came in on.
export function trackRefStep(kind) {
  const ref = currentRef();
  if (!ref || read(DONE + ref + ':' + kind)) return;
  write(DONE + ref + ':' + kind, '1');
  send(ref, kind);
}
