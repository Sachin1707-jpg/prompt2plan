import base64
from datetime import datetime, timedelta, timezone
from email import message_from_bytes
import logging
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient
import httpx
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import settings
from app.core.encryption import (
    decrypt_token,
    encrypt_token,
    generate_fernet_key,
    hash_oauth_state,
    is_valid_fernet_key,
)
from app.core.exceptions import GmailConfigError
from app.core.firebase_auth import get_current_user
from app.database.models import Base, Conversation, EmailDraft, GmailConnection, OAuthState, User
from app.database.session import get_db
from app.main import app


def _make_response(status_code: int, json_body: dict | None = None, text: str = "") -> httpx.Response:
    req = httpx.Request("POST", "https://example.test")
    if json_body is not None:
        return httpx.Response(status_code, json=json_body, request=req)
    return httpx.Response(status_code, text=text, request=req)


def _setup_oauth_env(monkeypatch: pytest.MonkeyPatch):
    fernet_key = generate_fernet_key()
    monkeypatch.setattr(settings, "google_client_id", "test-client-id.apps.googleusercontent.com")
    monkeypatch.setattr(settings, "google_client_secret", "super-secret-client-secret")
    monkeypatch.setattr(settings, "google_redirect_uri", "http://localhost:8000/api/email/oauth/callback")
    monkeypatch.setattr(settings, "frontend_url", "http://localhost:5173")
    monkeypatch.setattr(settings, "token_encryption_key", fernet_key)
    monkeypatch.setattr(settings, "oauth_state_ttl_seconds", 600)

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(
        bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
    )
    db = TestingSession()

    alice = User(firebase_uid="uid-alice", email="alice@gmail.com", name="Alice")
    bob = User(firebase_uid="uid-bob", email="bob@gmail.com", name="Bob")
    db.add_all([alice, bob])
    db.commit()
    db.refresh(alice)
    db.refresh(bob)

    conv_alice = Conversation(user_id=alice.id, title="Alice Brief")
    conv_bob = Conversation(user_id=bob.id, title="Bob Brief")
    db.add_all([conv_alice, conv_bob])
    db.flush()

    draft_alice = EmailDraft(
        user_id=alice.id,
        conversation_id=conv_alice.id,
        recipient_email="client@acme.com",
        subject="Clarification questions",
        body="Hi,\n\nCould you clarify your payment provider?",
        status="draft",
    )
    draft_bob = EmailDraft(
        user_id=bob.id,
        conversation_id=conv_bob.id,
        recipient_email="other@acme.com",
        subject="Bob question",
        body="Hi Bob client",
        status="draft",
    )
    db.add_all([draft_alice, draft_bob])
    db.commit()
    db.refresh(draft_alice)
    db.refresh(draft_bob)

    active_user = [alice]

    def override_db():
        s = TestingSession()
        try:
            yield s
        finally:
            s.close()

    def override_user():
        return active_user[0]

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_current_user] = override_user

    client = TestClient(app)
    return {
        "client": client,
        "db": db,
        "Session": TestingSession,
        "engine": engine,
        "alice": alice,
        "bob": bob,
        "draft_alice": draft_alice,
        "draft_bob": draft_bob,
        "active_user": active_user,
    }


def _teardown(env: dict) -> None:
    app.dependency_overrides.clear()
    env["db"].close()
    env["engine"].dispose()


def test_token_encryption_and_decryption(monkeypatch: pytest.MonkeyPatch) -> None:
    key = generate_fernet_key()
    assert is_valid_fernet_key(key)
    assert not is_valid_fernet_key("not-a-key")
    monkeypatch.setattr(settings, "token_encryption_key", key)

    secret = "1//0gtest-refresh-token-value"
    encrypted = encrypt_token(secret)
    assert encrypted != secret
    assert secret not in encrypted
    assert decrypt_token(encrypted) == secret

    # Wrong key fails safely
    monkeypatch.setattr(settings, "token_encryption_key", generate_fernet_key())
    with pytest.raises(GmailConfigError):
        decrypt_token(encrypted)

    # Missing key fails safely
    monkeypatch.setattr(settings, "token_encryption_key", "")
    with pytest.raises(GmailConfigError):
        encrypt_token(secret)

    # Empty values rejected
    monkeypatch.setattr(settings, "token_encryption_key", key)
    with pytest.raises(ValueError):
        encrypt_token("")
    with pytest.raises(ValueError):
        decrypt_token("")

    assert len(hash_oauth_state("state-123")) == 64
    assert hash_oauth_state("state-123") != "state-123"


def test_oauth_endpoints_require_firebase_auth() -> None:
    app.dependency_overrides.clear()
    client = TestClient(app)
    assert client.get("/api/email/oauth/connect").status_code == 401
    assert client.get("/api/email/oauth/status").status_code == 401
    assert client.delete("/api/email/oauth/disconnect").status_code == 401


def test_oauth_connect_state_and_callback_validation(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    env = _setup_oauth_env(monkeypatch)
    client = env["client"]
    db = env["db"]
    caplog.set_level(logging.INFO)

    try:
        # Connect returns Google authorization URL with offline consent and gmail.send scope
        connect_resp = client.get("/api/email/oauth/connect?redirect_path=//evil.example")
        assert connect_resp.status_code == 200
        auth_url = connect_resp.json()["authorization_url"]
        parsed = urlparse(auth_url)
        qs = parse_qs(parsed.query)
        assert parsed.netloc == "accounts.google.com"
        assert qs["access_type"] == ["offline"]
        assert qs["prompt"] == ["consent"]
        assert "https://www.googleapis.com/auth/gmail.send" in qs["scope"][0]
        assert "openid" in qs["scope"][0]
        assert "email" in qs["scope"][0]
        raw_state = qs["state"][0]

        # Only state_hash is persisted, and open-redirect is sanitized to /dashboard/new
        stored = db.execute(select(OAuthState)).scalar_one()
        assert stored.state_hash == hash_oauth_state(raw_state)
        assert stored.state_hash != raw_state
        assert stored.redirect_path == "/dashboard/new"

        # Missing state -> invalid_state redirect
        r_missing = client.get("/api/email/oauth/callback?code=abc", follow_redirects=False)
        assert r_missing.status_code == 302
        assert "gmail=error" in r_missing.headers["location"]
        assert "reason=invalid_state" in r_missing.headers["location"]

        # Unknown state -> invalid_state redirect
        r_bad = client.get(
            "/api/email/oauth/callback?code=abc&state=forged", follow_redirects=False
        )
        assert r_bad.status_code == 302
        assert "reason=invalid_state" in r_bad.headers["location"]

        # Valid state with access_denied -> consumes state & redirects cleanly
        r_denied = client.get(
            f"/api/email/oauth/callback?error=access_denied&state={raw_state}",
            follow_redirects=False,
        )
        assert r_denied.status_code == 302
        assert "reason=access_denied" in r_denied.headers["location"]

        # Replay of consumed state -> invalid_state (single-use CSRF protection)
        r_replay = client.get(
            f"/api/email/oauth/callback?code=abc&state={raw_state}",
            follow_redirects=False,
        )
        assert r_replay.status_code == 302
        assert "reason=invalid_state" in r_replay.headers["location"]

        # Expired state -> rejected and deleted
        expired_raw = "expired-raw-state"
        db.add(
            OAuthState(
                state_hash=hash_oauth_state(expired_raw),
                user_id=env["alice"].id,
                redirect_path="/dashboard/new",
                expires_at=datetime.now(timezone.utc) - timedelta(minutes=1),
                created_at=datetime.now(timezone.utc) - timedelta(minutes=11),
            )
        )
        db.commit()
        r_exp = client.get(
            f"/api/email/oauth/callback?code=abc&state={expired_raw}",
            follow_redirects=False,
        )
        assert r_exp.status_code == 302
        assert "reason=invalid_state" in r_exp.headers["location"]
        assert db.execute(select(OAuthState)).scalar_one_or_none() is None

        # Secrets never logged
        assert "super-secret-client-secret" not in caplog.text
    finally:
        _teardown(env)


def test_oauth_callback_edge_cases(monkeypatch: pytest.MonkeyPatch) -> None:
    env = _setup_oauth_env(monkeypatch)
    client = env["client"]

    def _new_state() -> str:
        resp = client.get("/api/email/oauth/connect")
        return parse_qs(urlparse(resp.json()["authorization_url"]).query)["state"][0]

    try:
        # Missing refresh token on brand-new connection
        st1 = _new_state()
        with (
            patch(
                "app.services.gmail_oauth_service.httpx.post",
                return_value=_make_response(
                    200,
                    {
                        "access_token": "tok-1",
                        "scope": "https://www.googleapis.com/auth/gmail.send openid email",
                    },
                ),
            ),
            patch(
                "app.services.gmail_oauth_service.httpx.get",
                return_value=_make_response(200, {"email": "alice@gmail.com"}),
            ),
        ):
            r1 = client.get(
                f"/api/email/oauth/callback?code=c1&state={st1}", follow_redirects=False
            )
        assert r1.status_code == 302
        assert "reason=missing_refresh_token" in r1.headers["location"]

        # Missing gmail.send scope
        st2 = _new_state()
        with patch(
            "app.services.gmail_oauth_service.httpx.post",
            return_value=_make_response(
                200,
                {
                    "access_token": "tok-2",
                    "refresh_token": "rt-2",
                    "scope": "openid email",
                },
            ),
        ):
            r2 = client.get(
                f"/api/email/oauth/callback?code=c2&state={st2}", follow_redirects=False
            )
        assert r2.status_code == 302
        assert "reason=missing_gmail_scope" in r2.headers["location"]

        # redirect_uri_mismatch
        st3 = _new_state()
        with patch(
            "app.services.gmail_oauth_service.httpx.post",
            return_value=_make_response(400, {"error": "redirect_uri_mismatch"}),
        ):
            r3 = client.get(
                f"/api/email/oauth/callback?code=c3&state={st3}", follow_redirects=False
            )
        assert r3.status_code == 302
        assert "reason=server_config_error" in r3.headers["location"]
    finally:
        _teardown(env)


def test_gmail_full_flow_isolation_errors_and_disconnect(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    env = _setup_oauth_env(monkeypatch)
    client = env["client"]
    db = env["db"]
    alice_draft_id = str(env["draft_alice"].id)
    bob_draft_id = str(env["draft_bob"].id)
    caplog.set_level(logging.INFO)

    raw_refresh = "1//0gSUPER_SECRET_REFRESH_TOKEN"
    raw_access = "ya29.SUPER_SECRET_ACCESS_TOKEN"

    try:
        # Initially disconnected
        s0 = client.get("/api/email/oauth/status")
        assert s0.status_code == 200
        assert s0.json() == {
            "oauth_configured": True,
            "connected": False,
            "google_email": None,
        }

        # Complete OAuth callback for Alice
        st = parse_qs(
            urlparse(client.get("/api/email/oauth/connect").json()["authorization_url"]).query
        )["state"][0]
        with (
            patch(
                "app.services.gmail_oauth_service.httpx.post",
                return_value=_make_response(
                    200,
                    {
                        "access_token": raw_access,
                        "refresh_token": raw_refresh,
                        "expires_in": 3600,
                        "token_type": "Bearer",
                        "scope": "https://www.googleapis.com/auth/gmail.send openid email",
                    },
                ),
            ),
            patch(
                "app.services.gmail_oauth_service.httpx.get",
                return_value=_make_response(200, {"email": "alice@gmail.com"}),
            ),
        ):
            cb = client.get(
                f"/api/email/oauth/callback?code=auth-code&state={st}",
                follow_redirects=False,
            )
        assert cb.status_code == 302
        assert cb.headers["location"] == "http://localhost:5173/dashboard/new?gmail=connected"

        # Verify DB stores encrypted refresh token (never plaintext)
        conn = db.execute(select(GmailConnection)).scalar_one()
        assert conn.google_email == "alice@gmail.com"
        assert conn.encrypted_refresh_token != raw_refresh
        assert decrypt_token(conn.encrypted_refresh_token) == raw_refresh

        # Status endpoint never leaks tokens
        s1 = client.get("/api/email/oauth/status")
        assert s1.status_code == 200
        assert s1.json() == {
            "oauth_configured": True,
            "connected": True,
            "google_email": "alice@gmail.com",
        }
        assert raw_refresh not in s1.text
        assert raw_access not in s1.text
        assert "encrypted_refresh_token" not in s1.text
        assert client.get("/api/email/status").json() == {
            "configured": True,
            "provider": "gmail_api",
        }

        # Reconnect omitting refresh_token preserves existing encrypted token
        st_reconnect = parse_qs(
            urlparse(client.get("/api/email/oauth/connect").json()["authorization_url"]).query
        )["state"][0]
        with (
            patch(
                "app.services.gmail_oauth_service.httpx.post",
                return_value=_make_response(
                    200,
                    {
                        "access_token": "ya29.NEW_ACCESS",
                        "scope": "https://www.googleapis.com/auth/gmail.send openid email",
                    },
                ),
            ),
            patch(
                "app.services.gmail_oauth_service.httpx.get",
                return_value=_make_response(200, {"email": "alice@gmail.com"}),
            ),
        ):
            cb2 = client.get(
                f"/api/email/oauth/callback?code=auth-code-2&state={st_reconnect}",
                follow_redirects=False,
            )
        assert cb2.status_code == 302
        assert "gmail=connected" in cb2.headers["location"]
        db.expire_all()
        conn2 = db.execute(select(GmailConnection)).scalar_one()
        assert decrypt_token(conn2.encrypted_refresh_token) == raw_refresh

        # Recipient validation and empty subject/body rejected
        assert (
            client.post(
                "/api/email/send",
                json={
                    "draft_id": alice_draft_id,
                    "recipient_email": "bad-email",
                    "subject": "Subj",
                    "body": "Body",
                    "confirm_send": True,
                },
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/api/email/send",
                json={
                    "draft_id": alice_draft_id,
                    "recipient_email": "client@acme.com",
                    "subject": "   ",
                    "body": "Body",
                    "confirm_send": True,
                },
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/api/email/send",
                json={
                    "draft_id": alice_draft_id,
                    "recipient_email": "client@acme.com",
                    "subject": "Subj",
                    "body": "   ",
                    "confirm_send": True,
                },
            ).status_code
            == 422
        )

        # User ownership isolation: Bob cannot see, use, or disconnect Alice's Gmail
        env["active_user"][0] = env["bob"]
        assert client.get("/api/email/oauth/status").json()["connected"] is False
        bob_send = client.post(
            "/api/email/send",
            json={
                "draft_id": bob_draft_id,
                "recipient_email": "other@acme.com",
                "subject": "Bob question",
                "body": "Hi",
                "confirm_send": True,
            },
        )
        assert bob_send.status_code == 401
        assert bob_send.json()["error"]["code"] == "gmail_not_connected"
        assert client.delete("/api/email/oauth/disconnect").status_code == 204

        # Switch back to Alice — her connection must still exist
        env["active_user"][0] = env["alice"]
        assert client.get("/api/email/oauth/status").json()["connected"] is True

        # Expired/revoked refresh token -> 401 gmail_reauth_required, draft stays 'draft'
        with patch(
            "app.services.gmail_oauth_service.httpx.post",
            return_value=_make_response(400, {"error": "invalid_grant"}),
        ):
            revoked_resp = client.post(
                "/api/email/send",
                json={
                    "draft_id": alice_draft_id,
                    "recipient_email": "client@acme.com",
                    "subject": "Clarification questions",
                    "body": "Hi,\n\nWhich payment provider?",
                    "confirm_send": True,
                },
            )
        assert revoked_resp.status_code == 401
        assert revoked_resp.json()["error"]["code"] == "gmail_reauth_required"
        db.expire_all()
        assert db.get(EmailDraft, env["draft_alice"].id).status == "draft"

        # Quota exceeded -> 429, draft marked 'failed' and content preserved
        def _quota_post(url: str, **kwargs):
            if "oauth2.googleapis.com/token" in url:
                return _make_response(200, {"access_token": raw_access})
            return _make_response(429, {"error": {"message": "Quota exceeded"}})

        with patch("app.services.gmail_oauth_service.httpx.post", side_effect=_quota_post):
            quota_resp = client.post(
                "/api/email/send",
                json={
                    "draft_id": alice_draft_id,
                    "recipient_email": "client@acme.com",
                    "subject": "Saved subject",
                    "body": "Saved body",
                    "confirm_send": True,
                },
            )
        assert quota_resp.status_code == 429
        db.expire_all()
        d_failed = db.get(EmailDraft, env["draft_alice"].id)
        assert d_failed.status == "failed"
        assert d_failed.subject == "Saved subject"
        assert d_failed.body == "Saved body"

        # Successful Gmail API send verifies MIME From/To and marks 'sent'
        captured_gmail_payload: dict = {}

        def _send_ok_post(url: str, **kwargs):
            if "oauth2.googleapis.com/token" in url:
                assert kwargs["data"]["refresh_token"] == raw_refresh
                return _make_response(200, {"access_token": raw_access})
            if "gmail.googleapis.com" in url:
                assert kwargs["headers"]["Authorization"] == f"Bearer {raw_access}"
                captured_gmail_payload.update(kwargs["json"])
                return _make_response(200, {"id": "msg-abc-123"})
            return _make_response(200, {})

        with patch("app.services.gmail_oauth_service.httpx.post", side_effect=_send_ok_post):
            ok_resp = client.post(
                "/api/email/send",
                json={
                    "draft_id": alice_draft_id,
                    "recipient_email": "client@acme.com",
                    "subject": "Final subject",
                    "body": "Final body content.",
                    "confirm_send": True,
                },
            )
        assert ok_resp.status_code == 200
        assert ok_resp.json()["status"] == "sent"
        assert ok_resp.json()["sent_at"] is not None

        mime = message_from_bytes(base64.urlsafe_b64decode(captured_gmail_payload["raw"]))
        assert mime["From"] == "alice@gmail.com"
        assert mime["To"] == "client@acme.com"
        assert mime["Subject"] == "Final subject"

        # Duplicate send prevented
        dup_resp = client.post(
            "/api/email/send",
            json={
                "draft_id": alice_draft_id,
                "recipient_email": "client@acme.com",
                "subject": "Final subject",
                "body": "Final body content.",
                "confirm_send": True,
            },
        )
        assert dup_resp.status_code == 409

        # Disconnect revokes token & removes DB record
        revoke_calls: list[str] = []

        def _revoke_post(url: str, **kwargs):
            revoke_calls.append(url)
            return _make_response(200, {})

        with patch("app.services.gmail_oauth_service.httpx.post", side_effect=_revoke_post):
            del_resp = client.delete("/api/email/oauth/disconnect")
        assert del_resp.status_code == 204
        assert any("oauth2.googleapis.com/revoke" in u for u in revoke_calls)
        assert client.get("/api/email/oauth/status").json()["connected"] is False

        # No secrets leaked into logs
        assert raw_refresh not in caplog.text
        assert raw_access not in caplog.text
        assert "super-secret-client-secret" not in caplog.text
    finally:
        _teardown(env)
