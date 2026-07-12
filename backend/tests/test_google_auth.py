"""
Iteration 3: Google OAuth (Emergent-managed) integration tests.

Two flavors of tests:
  * `TestGoogleSessionLive` — hits the deployed backend via REACT_APP_BACKEND_URL
    and verifies the "unhappy" paths that don't need mocking (invalid session id,
    missing payload, existing email/password login still works, /me works with
    the token issued by /auth/google/session for a real (mocked) flow).

  * `TestGoogleSessionMocked` — imports the FastAPI app in-process and patches
    `httpx.AsyncClient` so the upstream Emergent session-data lookup returns a
    synthetic Google user. Exercises: happy-path exchange, upsert (no dupes),
    picture refresh, and that the JWT returned works against /auth/me.
"""
import os
import uuid
import asyncio
from unittest.mock import patch, MagicMock, AsyncMock

import pytest
import requests
from dotenv import load_dotenv

# Load public URL from frontend/.env like other iteration tests.
load_dotenv("/app/frontend/.env")
BASE_URL = os.environ["REACT_APP_BACKEND_URL"].rstrip("/")

# Existing seeded credentials
ADMIN_EMAIL = "admin@fleetms.com"
ADMIN_PASSWORD = "Fleet@2026"


# ---------------------------------------------------------------------------
# Live-URL fixtures
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def api_client():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    return s


# ---------------------------------------------------------------------------
# TestGoogleSessionLive — hits real deployed backend, no mocking required.
# ---------------------------------------------------------------------------
class TestGoogleSessionLive:
    def test_invalid_session_id_returns_401(self, api_client):
        r = api_client.post(
            f"{BASE_URL}/api/auth/google/session",
            json={"session_id": "nope123-does-not-exist"},
        )
        assert r.status_code == 401, r.text
        data = r.json()
        assert "detail" in data
        assert "Invalid or expired Google session" in data["detail"]

    def test_missing_session_id_returns_422(self, api_client):
        r = api_client.post(f"{BASE_URL}/api/auth/google/session", json={})
        # FastAPI/Pydantic validation error
        assert r.status_code in (400, 422), r.text

    def test_blank_session_id_still_calls_upstream_and_401s(self, api_client):
        # Blank string passes Pydantic (str type) but upstream rejects → 401.
        r = api_client.post(
            f"{BASE_URL}/api/auth/google/session", json={"session_id": ""},
        )
        # Either 401 (upstream rejected) OR 400 (email missing) OR 422 if str_min_length
        assert r.status_code in (400, 401, 422), r.text

    def test_existing_email_password_login_still_works(self, api_client):
        r = api_client.post(
            f"{BASE_URL}/api/auth/login",
            json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
        )
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["email"] == ADMIN_EMAIL
        assert data["role"] == "fleet_manager"
        assert isinstance(data.get("token"), str) and len(data["token"]) > 20

    def test_me_endpoint_with_password_login(self, api_client):
        # sanity — password login token still exchanges for /me.
        login = api_client.post(
            f"{BASE_URL}/api/auth/login",
            json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
        )
        token = login.json()["token"]
        r = requests.get(
            f"{BASE_URL}/api/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r.status_code == 200
        assert r.json()["email"] == ADMIN_EMAIL


# ---------------------------------------------------------------------------
# TestGoogleSessionMocked — in-process, mock upstream Emergent session-data.
# ---------------------------------------------------------------------------
def _fake_async_client_factory(payload: dict, status_code: int = 200):
    """Build a MagicMock that behaves like `httpx.AsyncClient(timeout=15)`
    when used as `async with httpx.AsyncClient(...) as h: await h.get(...)`.
    """
    fake_response = MagicMock()
    fake_response.status_code = status_code
    fake_response.json = MagicMock(return_value=payload)

    inner = MagicMock()
    inner.get = AsyncMock(return_value=fake_response)

    ctx = MagicMock()
    ctx.__aenter__ = AsyncMock(return_value=inner)
    ctx.__aexit__ = AsyncMock(return_value=False)

    factory = MagicMock(return_value=ctx)
    return factory


@pytest.fixture(scope="module")
def app_client():
    """FastAPI TestClient with the real server module (mongo connection lives)."""
    from fastapi.testclient import TestClient
    from backend import server  # /app/backend/server.py
    with TestClient(server.app) as c:
        yield c


@pytest.fixture(scope="module")
def synthetic_email():
    # unique per test run, prefixed for cleanup
    return f"TEST_google.{uuid.uuid4().hex[:8]}@example.com"


class TestGoogleSessionMocked:
    def test_successful_exchange_creates_user_and_cookie(
        self, app_client, synthetic_email
    ):
        import httpx
        payload = {
            "id": "google-oauth2|100000000000000000000",
            "email": synthetic_email,
            "name": "Google Test User",
            "picture": "https://example.com/p.png",
            "session_token": "st_" + uuid.uuid4().hex,
        }
        with patch.object(
            httpx, "AsyncClient", _fake_async_client_factory(payload, 200)
        ):
            r = app_client.post(
                "/api/auth/google/session",
                json={"session_id": "fake-session-id-abc"},
            )
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["email"] == synthetic_email.lower()
        assert data["name"] == "Google Test User"
        assert data["role"] == "captain"
        assert data["picture"] == "https://example.com/p.png"
        assert isinstance(data["token"], str) and len(data["token"]) > 20
        # Cookie set
        assert "access_token" in r.cookies

    def test_second_exchange_does_not_duplicate_user(
        self, app_client, synthetic_email
    ):
        import httpx
        import jwt as pyjwt
        from backend import server as srv

        # First call (may already have happened in previous test; do a fresh one
        # to grab the current user_id).
        payload_a = {
            "id": "google-oauth2|100000000000000000000",
            "email": synthetic_email,
            "name": "Google Test User",
            "picture": "https://example.com/first.png",
            "session_token": "st_a",
        }
        with patch.object(
            httpx, "AsyncClient", _fake_async_client_factory(payload_a, 200)
        ):
            r_a = app_client.post(
                "/api/auth/google/session",
                json={"session_id": "fake-session-id-a"},
            )
        assert r_a.status_code == 200
        uid_a = pyjwt.decode(
            r_a.json()["token"], srv.JWT_SECRET, algorithms=[srv.JWT_ALGO]
        )["sub"]

        # Second call with same email but a NEW picture — must upsert (no dup).
        new_pic = "https://example.com/p2.png"
        payload_b = {
            "id": "google-oauth2|100000000000000000000",
            "email": synthetic_email,
            "name": "Google Test User Renamed",
            "picture": new_pic,
            "session_token": "st_b",
        }
        with patch.object(
            httpx, "AsyncClient", _fake_async_client_factory(payload_b, 200)
        ):
            r_b = app_client.post(
                "/api/auth/google/session",
                json={"session_id": "fake-session-id-b"},
            )
        assert r_b.status_code == 200
        data = r_b.json()
        # Picture refreshed on subsequent sign-in
        assert data["picture"] == new_pic
        # Same user id (JWT sub) → upsert-by-email works, no duplicate row.
        uid_b = pyjwt.decode(
            data["token"], srv.JWT_SECRET, algorithms=[srv.JWT_ALGO]
        )["sub"]
        assert uid_a == uid_b, f"Duplicate user created: {uid_a} != {uid_b}"

        # And the /me view of that user must reflect google auth provider.
        me = app_client.get(
            "/api/auth/me", headers={"Authorization": f"Bearer {data['token']}"}
        )
        assert me.status_code == 200
        m = me.json()
        assert m["email"] == synthetic_email.lower()
        assert m.get("auth_provider") == "google"
        assert "password_hash" not in m

    def test_token_from_google_session_works_against_me(
        self, app_client, synthetic_email
    ):
        import httpx
        payload = {
            "id": "google-oauth2|100000000000000000000",
            "email": synthetic_email,
            "name": "Google Test User Renamed",
            "picture": "https://example.com/p2.png",
            "session_token": "st_" + uuid.uuid4().hex,
        }
        with patch.object(
            httpx, "AsyncClient", _fake_async_client_factory(payload, 200)
        ):
            r = app_client.post(
                "/api/auth/google/session",
                json={"session_id": "fake-session-id-2"},
            )
        token = r.json()["token"]
        me = app_client.get(
            "/api/auth/me", headers={"Authorization": f"Bearer {token}"}
        )
        assert me.status_code == 200, me.text
        m = me.json()
        assert m["email"] == synthetic_email.lower()
        assert m["auth_provider"] == "google"
        # password_hash must NOT be echoed
        assert "password_hash" not in m

    def test_upstream_returns_non_200_gives_401(self, app_client):
        import httpx
        # Upstream returns 401 or 404 → our code should surface 401.
        with patch.object(
            httpx, "AsyncClient",
            _fake_async_client_factory({"error": "expired"}, 404),
        ):
            r = app_client.post(
                "/api/auth/google/session",
                json={"session_id": "expired-session-id"},
            )
        assert r.status_code == 401
        assert "Invalid or expired Google session" in r.json()["detail"]

    def test_upstream_returns_200_but_email_missing_gives_400(self, app_client):
        import httpx
        with patch.object(
            httpx, "AsyncClient",
            _fake_async_client_factory({"id": "x", "email": ""}, 200),
        ):
            r = app_client.post(
                "/api/auth/google/session",
                json={"session_id": "no-email-session"},
            )
        assert r.status_code == 400
        assert "Email missing" in r.json()["detail"]


# ---------------------------------------------------------------------------
# Cleanup (best-effort) — delete TEST_ prefixed google users after run.
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module", autouse=True)
def _cleanup_test_users(app_client):
    yield
    # Best-effort: delete synthetic users via same TestClient loop by calling a
    # small internal helper. We only need cleanup for cosmetic reasons; if it
    # fails, harmless test_ prefixed docs remain in the collection.
    try:
        from backend import server as srv
        import pymongo
        c = pymongo.MongoClient(os.environ["MONGO_URL"])
        c[os.environ["DB_NAME"]].users.delete_many(
            {"email": {"$regex": "^test_google\\.", "$options": "i"}}
        )
        c.close()
    except Exception:
        pass
