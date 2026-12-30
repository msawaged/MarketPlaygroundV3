"""
Chess trainer progress for mulabs.co (Murad's request, Dec 30, 2026; brief in docs/agent_handoff.md and branch
chess-trainer-handoff, handoff/chess/HANDOFF.md).

The trainer is a static page on mulabs.co. It works without an account (progress in the browser's localStorage);
signed in with a MarketPlayground account, its progress object is also kept here, one row per account.

- The page's progress object `S` carries a counter `S.n` that goes up with every change. The server keeps whichever
  copy has the higher n: a save with a lower n than the stored one is refused (409) and gets the stored copy back, so a
  stale device never overwrites newer progress. Equal n is accepted (the same device saving again).
- At most MAX_BYTES of JSON per account.
- Sign-in is the app's own (auth.require through the bearer token); auth.py is untouched. Deleting an account deletes
  its row (router.auth_delete calls delete()).
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from . import db

MAX_BYTES = 256 * 1024


class ChessError(Exception):
    def __init__(self, msg: str, status: int = 400, stored: Optional[dict] = None):
        super().__init__(msg)
        self.status = status
        self.stored = stored


def get(account_id: str) -> dict:
    r = db.query_one("SELECT data, n, updated_at FROM chess_progress WHERE account_id = ?", (account_id,))
    if not r:
        return {"data": None, "n": 0, "updated_at": None}
    return {"data": db.loads(r["data"]), "n": int(r["n"]), "updated_at": r["updated_at"]}


def _counter(data: Any) -> int:
    if not isinstance(data, dict):
        raise ChessError("data must be an object.", 400)
    n = data.get("n")
    if isinstance(n, bool) or not isinstance(n, int) or n < 0:
        raise ChessError("data.n must be a whole number, 0 or more.", 400)
    return n


def put(account_id: str, data: Any) -> dict:
    n = _counter(data)
    text = db.dumps(data)
    if len(text.encode("utf-8")) > MAX_BYTES:
        raise ChessError(f"Progress is larger than {MAX_BYTES // 1024} KB.", 413)
    at = datetime.now(timezone.utc).isoformat()
    # One statement, so two devices saving at once can't let the lower n win.
    db.execute("""INSERT INTO chess_progress (account_id, data, n, updated_at) VALUES (?,?,?,?)
                  ON CONFLICT (account_id) DO UPDATE SET data = excluded.data, n = excluded.n,
                      updated_at = excluded.updated_at
                  WHERE chess_progress.n <= excluded.n""", (account_id, text, n, at))
    stored = get(account_id)
    if stored["n"] > n:
        raise ChessError("A newer copy of your progress is already saved.", 409, stored)
    return stored


def delete(account_id: str) -> None:
    db.execute("DELETE FROM chess_progress WHERE account_id = ?", (account_id,))
