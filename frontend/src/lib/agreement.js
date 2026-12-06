// User Agreement on the client (backend/v4/agreement.py). The sign-up box is ticked before the account exists, and
// with email confirmation the account gets its first session only after the link is tapped, so the tick is kept on
// this device ("pending") and recorded on the server as soon as there is a session. Accounts with no record get the
// one-time accept screen (components/AgreementGate.jsx).
import { request } from './api';
import { AGREEMENT_VERSION } from '../legal/agreement';

const PENDING = 'mp_agree_pending';
const OK = 'mp_agreed:'; // + account id -> the version this device saw accepted (skips a flash of the screen)

function read(k) { try { return localStorage.getItem(k); } catch { return null; } }
function write(k, v) { try { v == null ? localStorage.removeItem(k) : localStorage.setItem(k, v); } catch { /* private mode */ } }

// The tick belongs to the email it was given for, so someone else signing in on this device doesn't inherit it.
function key(email) { return `${AGREEMENT_VERSION}|${String(email || '').trim().toLowerCase()}`; }
export function markPending(email) { write(PENDING, key(email)); }
export function clearPending() { write(PENDING, null); }
export function hasPending(email) { return !!email && read(PENDING) === key(email); }

export function knownAccepted(accountId) { return !!accountId && read(OK + accountId) === AGREEMENT_VERSION; }

export async function agreementStatus() {
  return request('/v4/agreement/status');
}

export async function acceptAgreement(accountId) {
  const s = await request('/v4/agreement/accept', { method: 'POST', body: { version: AGREEMENT_VERSION } });
  if (accountId) write(OK + accountId, AGREEMENT_VERSION);
  clearPending();
  return s;
}

/**
 * What the gate should do for this account: 'ok' (accepted, or the check couldn't run: never lock someone out over a
 * network blip; it asks again next time), 'auto' (ticked at sign-up on this device: record it), or 'ask'.
 * `status` is /v4/agreement/status, or null when the request failed.
 */
export function gateDecision(status, pending) {
  if (!status) return 'ok';
  if (!status.needed) return 'ok';
  return pending ? 'auto' : 'ask';
}

export function rememberAccepted(accountId) { if (accountId) write(OK + accountId, AGREEMENT_VERSION); }
