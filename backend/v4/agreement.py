"""
User Agreement (clickwrap): every account must accept the current version.

- VERSION is the one switch. Change it (and the text in frontend/src/legal/agreement.js, whose AGREEMENT_VERSION
  backend/v4/tests/test_agreement.py keeps equal to this) and everyone is asked to accept again at their next visit.
- Stored in its own table, user_agreements (account_id, version, agreed_at UTC ISO), so the account and sign-in code
  (auth.py) is untouched. Accounts with no row, or an older version, get a one-time accept screen in the app before
  they can continue.
- Sign-up: the form requires the box ticked and records the acceptance as soon as the new account has a session.
  NOT yet enforced inside auth.signup itself (the server could still create an account from a direct API call without
  it); that needs a change to auth.py, which the scheduled Builder may not make. See docs/agent_handoff.md.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from . import db

VERSION = "2026-12-06"


class AgreementError(Exception):
    pass


def row(account_id: str) -> Optional[dict]:
    return db.query_one("SELECT version, agreed_at FROM user_agreements WHERE account_id = ?", (account_id,))


def status(account_id: str) -> dict:
    r = row(account_id) or {}
    return {"version": VERSION, "accepted_version": r.get("version"), "agreed_at": r.get("agreed_at"),
            "needed": r.get("version") != VERSION}


def record(account_id: str, version: Optional[str]) -> dict:
    """Accept `version` for the account. Only the current version can be accepted (a stale screen re-asks)."""
    if (version or "").strip() != VERSION:
        raise AgreementError("The User Agreement was updated. Please reload the page and read the new version.")
    at = datetime.now(timezone.utc).isoformat()
    db.execute("""INSERT INTO user_agreements (account_id, version, agreed_at) VALUES (?,?,?)
                  ON CONFLICT (account_id) DO UPDATE SET version = excluded.version, agreed_at = excluded.agreed_at""",
               (account_id, VERSION, at))
    return status(account_id)
