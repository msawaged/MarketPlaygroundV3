"""The App Store / Google Play app (mobile/, Capacitor) calls the API from capacitor://localhost (iPhone) and
https://localhost (Android). The browser inside the app enforces CORS, so those two must be allowed; strangers not."""
from fastapi.testclient import TestClient


def _preflight(client, origin):
    return client.options("/health", headers={
        "Origin": origin, "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "authorization,content-type",
    })


def test_store_app_origins_allowed_and_others_not(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    from backend.app import app
    client = TestClient(app)   # no `with`: startup background jobs don't run
    for origin in ("capacitor://localhost", "https://localhost", "https://marketplayground-web.onrender.com"):
        r = _preflight(client, origin)
        assert r.status_code == 200, origin
        assert r.headers.get("access-control-allow-origin") == origin
    r = _preflight(client, "https://evil.example.com")
    assert r.headers.get("access-control-allow-origin") is None
    r = _preflight(client, "capacitor://evil.example.com")
    assert r.headers.get("access-control-allow-origin") is None
