"""On Postgres a long statement must not make every other DB call wait (it used to: one process-wide lock), while
the number of statements running at once stays bounded (memory, connections). SQLite keeps one at a time."""
import threading
import time
from contextlib import contextmanager

from backend.v4 import db


class _Cur:
    description = None
    rowcount = 1

    def __init__(self, state):
        self.state = state

    def execute(self, sql, params=None):
        with self.state["mu"]:
            self.state["now"] += 1
            self.state["peak"] = max(self.state["peak"], self.state["now"])
        try:
            if "slow" in sql:
                self.state["release"].wait(5)
        finally:
            with self.state["mu"]:
                self.state["now"] -= 1


def _fake_pg(monkeypatch):
    state = {"mu": threading.Lock(), "now": 0, "peak": 0, "release": threading.Event()}

    class _Conn:
        def cursor(self):
            return _Cur(state)

    @contextmanager
    def connect():
        yield _Conn()

    monkeypatch.setattr(db, "is_postgres", lambda: True)
    monkeypatch.setattr(db, "connect", connect)
    monkeypatch.setattr(db, "ensure_schema", lambda: None)
    return state


def _bg(sql):
    t = threading.Thread(target=db.execute, args=(sql,), daemon=True)
    t.start()
    return t


def test_postgres_long_statement_does_not_block_others(monkeypatch):
    state = _fake_pg(monkeypatch)
    slow = _bg("SELECT slow")
    time.sleep(0.1)
    t0 = time.monotonic()
    db.execute("SELECT 1")
    assert time.monotonic() - t0 < 0.5  # before: waited for the slow one (one global lock)
    state["release"].set()
    slow.join(2)


def test_postgres_statements_at_once_are_bounded(monkeypatch):
    state = _fake_pg(monkeypatch)
    ts = [_bg("SELECT slow") for _ in range(db._PG_SLOTS + 3)]
    time.sleep(0.3)
    assert state["peak"] == db._PG_SLOTS
    state["release"].set()
    for t in ts:
        t.join(2)
    assert state["now"] == 0
    # every slot came back
    for _ in range(db._PG_SLOTS):
        assert db._pg_slots.acquire(timeout=0.1)
    for _ in range(db._PG_SLOTS):
        db._pg_slots.release()


def test_slot_is_released_when_a_statement_fails(monkeypatch):
    _fake_pg(monkeypatch)

    def boom(cur, sql, params):
        raise RuntimeError("bad sql")

    monkeypatch.setattr(db, "_run", boom)
    for _ in range(db._PG_SLOTS + 2):
        try:
            db.execute("SELECT broken")
        except RuntimeError:
            pass
    assert db._pg_slots.acquire(timeout=0.1)
    db._pg_slots.release()


def test_slow_statement_is_logged(monkeypatch, capsys):
    state = _fake_pg(monkeypatch)
    monkeypatch.setattr(db, "_SLOW_SECONDS", 0.05)
    t = _bg("SELECT slow FROM outcomes")
    time.sleep(0.2)
    state["release"].set()
    t.join(2)
    out = capsys.readouterr().out
    assert "[db] slow statement: ran" in out and "SELECT slow FROM outcomes" in out


def test_sqlite_still_one_at_a_time(monkeypatch):
    """SQLite has one writer per file: statements still take the process lock."""
    monkeypatch.setattr(db, "is_postgres", lambda: False)
    db.query_one("SELECT 1 AS x")
    held, release = threading.Event(), threading.Event()

    def hold():
        with db._lock:
            held.set()
            release.wait(5)

    th = threading.Thread(target=hold, daemon=True)
    th.start()
    held.wait(2)
    done = threading.Event()
    q = threading.Thread(target=lambda: (db.query_one("SELECT 1 AS x"), done.set()), daemon=True)
    q.start()
    assert not done.wait(0.3)
    release.set()
    assert done.wait(2)
    th.join(2)
