"""User Agreement (agreement.py): one version constant shared with the app, recorded per account, re-asked on change."""
import re
from pathlib import Path

import pytest

from backend.v4 import agreement, db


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


def test_app_text_and_server_share_one_version():
    js = (Path(__file__).resolve().parents[3] / "frontend" / "src" / "legal" / "agreement.js").read_text()
    m = re.search(r"AGREEMENT_VERSION = '([^']+)'", js)
    assert m and m.group(1) == agreement.VERSION
    # The draft note for the lawyer is in the file, not on the page.
    assert js.splitlines()[0].startswith("// DRAFT FOR MURAD'S LAWYER TO REVIEW")


def test_record_only_the_current_version_and_reask_on_change(monkeypatch):
    assert agreement.status("a-1")["needed"] is True                       # an account from before the agreement
    with pytest.raises(agreement.AgreementError):
        agreement.record("a-1", "2020-01-01")                               # a stale screen can't accept
    s = agreement.record("a-1", agreement.VERSION)
    assert s["needed"] is False and s["accepted_version"] == agreement.VERSION and s["agreed_at"]
    first = s["agreed_at"]
    assert agreement.record("a-1", agreement.VERSION)["agreed_at"] >= first  # accepting again updates, one row
    assert db.query_one("SELECT COUNT(*) AS n FROM user_agreements")["n"] == 1
    monkeypatch.setattr(agreement, "VERSION", "2027-01-01")                 # a new version asks everyone again
    assert agreement.status("a-1")["needed"] is True


def test_endpoints_need_a_session_and_record_the_signed_in_account():
    c = _client()
    assert c.get("/v4/agreement").json() == {"version": agreement.VERSION}
    assert c.get("/v4/agreement/status").status_code == 401
    assert c.post("/v4/agreement/accept", json={"version": agreement.VERSION}).status_code == 401
    r = c.post("/v4/auth/signup", json={"email": "kim@example.com", "password": "correct horse"})
    assert r.status_code == 200, r.text
    hdr = {"Authorization": f"Bearer {r.json()['token']}"}
    acc_id = r.json()["account"]["id"]
    assert c.get("/v4/agreement/status", headers=hdr).json()["needed"] is True
    assert c.post("/v4/agreement/accept", json={"version": "old"}, headers=hdr).status_code == 409
    r = c.post("/v4/agreement/accept", json={"version": agreement.VERSION}, headers=hdr)
    assert r.status_code == 200 and r.json()["needed"] is False
    assert db.query_one("SELECT version FROM user_agreements WHERE account_id = ?", (acc_id,))["version"] == agreement.VERSION
    assert c.get("/v4/agreement/status", headers=hdr).json()["accepted_version"] == agreement.VERSION
