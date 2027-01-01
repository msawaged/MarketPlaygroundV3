"""Deleting an account (/v4/auth/delete) also removes the alert (push) addresses saved under it, so a deleted account
gets no more alerts, while another account's stay. Needed for the app stores' account-deletion rules."""
import pytest

from backend.v4 import db, push


@pytest.fixture(autouse=True)
def _db(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("MP_SMTP_HOST", raising=False)
    monkeypatch.setenv("MP_SQLITE_PATH", str(tmp_path / "t.db"))
    db.reset_for_tests()
    yield


def _client():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from backend.v4.router import router
    app = FastAPI(); app.include_router(router, prefix="/v4")
    return TestClient(app)


def _signup(c, email):
    r = c.post("/v4/auth/signup", json={"email": email, "password": "correct horse"})
    assert r.status_code == 200, r.text
    return r.json()["token"]


def _sub(n):
    return {"endpoint": f"https://push.example.com/{n}", "keys": {"p256dh": "k" * 20, "auth": "a" * 10}}


def _acc_id(email):
    return db.query_one("SELECT id FROM accounts WHERE email = ?", (email,))["id"]


def test_forget_account_only_removes_that_accounts_alerts():
    push.subscribe(_sub(1), account_id="acc-a")
    push.subscribe(_sub(2), account_id="acc-a")
    push.subscribe(_sub(3), account_id="acc-b")
    push.subscribe(_sub(4))                                   # signed-out device: no account
    assert push.forget_account("acc-a") == 2
    left = sorted(r["endpoint"] for r in db.query("SELECT endpoint FROM push_subs"))
    assert left == ["https://push.example.com/3", "https://push.example.com/4"]
    assert push.forget_account("") == 0 and push.forget_account("acc-a") == 0


def test_deleting_the_account_stops_its_alerts():
    c = _client()
    ta, tb = _signup(c, "ann@example.com"), _signup(c, "bo@example.com")
    push.subscribe(_sub(1), account_id=_acc_id("ann@example.com"))
    push.subscribe(_sub(2), account_id=_acc_id("bo@example.com"))
    bad = c.post("/v4/auth/delete", json={"password": "wrong one"}, headers={"Authorization": f"Bearer {ta}"})
    assert bad.status_code == 401
    assert db.query_one("SELECT COUNT(*) AS n FROM push_subs")["n"] == 2          # wrong password: nothing removed
    ok = c.post("/v4/auth/delete", json={"password": "correct horse"}, headers={"Authorization": f"Bearer {ta}"})
    assert ok.status_code == 200
    assert [r["endpoint"] for r in db.query("SELECT endpoint FROM push_subs")] == ["https://push.example.com/2"]
