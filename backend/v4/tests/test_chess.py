"""mulabs.co chess trainer progress (chess.py, /v4/chess/*): needs sign-in, one account can't see another's, size limit,
a stale copy (lower n) never overwrites a newer one (409 + the stored copy), deleting the account deletes the row."""
import pytest

from backend.v4 import chess, db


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
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_status_is_public_and_progress_needs_sign_in():
    c = _client()
    assert c.get("/v4/chess/status").json() == {"ok": True}
    assert c.get("/v4/chess/progress").status_code == 401
    assert c.put("/v4/chess/progress", json={"data": {"n": 1}}).status_code == 401
    assert c.get("/v4/chess/progress", headers={"Authorization": "Bearer nope"}).status_code == 401


def test_save_load_and_accounts_are_separate():
    c = _client()
    a, b = _signup(c, "ann@example.com"), _signup(c, "bo@example.com")
    assert c.get("/v4/chess/progress", headers=a).json() == {"data": None, "n": 0, "updated_at": None}
    r = c.put("/v4/chess/progress", json={"data": {"n": 3, "xp": 40}}, headers=a)
    assert r.status_code == 200 and r.json()["n"] == 3 and r.json()["data"] == {"n": 3, "xp": 40}
    got = c.get("/v4/chess/progress", headers=a).json()
    assert got["data"] == {"n": 3, "xp": 40} and got["updated_at"]
    assert c.get("/v4/chess/progress", headers=b).json()["data"] is None   # B never sees A's progress
    c.put("/v4/chess/progress", json={"data": {"n": 1, "xp": 5}}, headers=b)
    assert c.get("/v4/chess/progress", headers=a).json()["data"]["xp"] == 40


def test_lower_n_is_refused_with_the_stored_copy():
    c = _client()
    a = _signup(c, "ann@example.com")
    c.put("/v4/chess/progress", json={"data": {"n": 7, "xp": 70}}, headers=a)
    r = c.put("/v4/chess/progress", json={"data": {"n": 5, "xp": 50}}, headers=a)
    assert r.status_code == 409
    assert r.json()["n"] == 7 and r.json()["data"] == {"n": 7, "xp": 70}
    assert c.get("/v4/chess/progress", headers=a).json()["n"] == 7
    assert c.put("/v4/chess/progress", json={"data": {"n": 7, "xp": 71}}, headers=a).status_code == 200  # same n: ok
    assert c.put("/v4/chess/progress", json={"data": {"n": 8}}, headers=a).json()["n"] == 8


def test_bad_bodies_and_size_limit():
    c = _client()
    a = _signup(c, "ann@example.com")
    for body in ({"data": None}, {"data": []}, {"data": {"n": "3"}}, {"data": {"n": -1}}, {"data": {"n": True}},
                 {"data": {"n": 1.5}}, {}):
        assert c.put("/v4/chess/progress", json=body, headers=a).status_code == 400, body
    assert c.put("/v4/chess/progress", content=b"not json", headers=a).status_code == 400
    big = {"n": 1, "pad": "x" * chess.MAX_BYTES}
    assert c.put("/v4/chess/progress", json={"data": big}, headers=a).status_code == 413
    just = {"n": 1, "pad": "x" * (chess.MAX_BYTES - 100)}
    assert c.put("/v4/chess/progress", json={"data": just}, headers=a).status_code == 200
    with pytest.raises(chess.ChessError) as e:                              # the exact limit, without the HTTP wrapper
        chess.put("acc-x", {"n": 1, "pad": "x" * (chess.MAX_BYTES - 10)})
    assert e.value.status == 413


def test_deleting_the_account_deletes_its_progress():
    c = _client()
    a, b = _signup(c, "ann@example.com"), _signup(c, "bo@example.com")
    c.put("/v4/chess/progress", json={"data": {"n": 2}}, headers=a)
    c.put("/v4/chess/progress", json={"data": {"n": 4}}, headers=b)
    assert c.post("/v4/auth/delete", json={"password": "wrong one"}, headers=a).status_code == 401
    assert db.query_one("SELECT COUNT(*) AS n FROM chess_progress")["n"] == 2      # wrong password: nothing deleted
    assert c.post("/v4/auth/delete", json={"password": "correct horse"}, headers=a).status_code == 200
    rows = db.query("SELECT n FROM chess_progress")
    assert [r["n"] for r in rows] == [4]                                          # only B's row is left


def test_mulabs_origins_allowed(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    from fastapi.testclient import TestClient
    from backend.app import app
    client = TestClient(app)
    for origin in ("https://mulabs.co", "https://www.mulabs.co"):
        r = client.options("/v4/chess/progress", headers={
            "Origin": origin, "Access-Control-Request-Method": "PUT",
            "Access-Control-Request-Headers": "authorization,content-type"})
        assert r.status_code == 200 and r.headers.get("access-control-allow-origin") == origin
    r = client.options("/v4/chess/progress", headers={"Origin": "https://mulabs.co.evil.com",
                                                      "Access-Control-Request-Method": "PUT"})
    assert r.headers.get("access-control-allow-origin") is None
