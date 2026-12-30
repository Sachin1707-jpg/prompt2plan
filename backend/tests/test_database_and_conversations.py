from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.firebase_auth import get_current_user
from app.database.connection import check_database_connection
from app.database.models import Base, User
from app.database.session import get_db
from app.main import app
from app.services.user_service import sync_firebase_user


def _make_test_db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    return engine, TestingSession


def test_01_health_db_endpoint_ok_and_failure() -> None:
    client = TestClient(app)
    with patch("app.api.routes.health.check_database_connection", return_value=True):
        ok_resp = client.get("/health/db")
    assert ok_resp.status_code == 200
    assert ok_resp.json() == {"status": "ok", "database": "reachable"}

    with patch("app.api.routes.health.check_database_connection", return_value=False):
        fail_resp = client.get("/health/db")
    assert fail_resp.status_code == 503
    assert fail_resp.json() == {"status": "error", "database": "unreachable"}


def test_11_db_connection_failure_hides_secrets() -> None:
    with patch(
        "app.database.connection.get_engine",
        side_effect=RuntimeError("password=supersecret-db-pass failed"),
    ):
        assert check_database_connection() is False


def test_10_invalid_or_missing_firebase_token_rejected() -> None:
    client = TestClient(app)
    app.dependency_overrides.clear()

    # Missing Authorization header -> 401
    resp_missing = client.get("/api/conversations")
    assert resp_missing.status_code == 401
    assert resp_missing.json()["error"]["code"] == "unauthorized"

    # Malformed Authorization header -> 401
    resp_malformed = client.get(
        "/api/conversations",
        headers={"Authorization": "Basic abc123"},
    )
    assert resp_malformed.status_code == 401

    # Invalid token rejected by Firebase verifier -> 401
    with patch(
        "app.core.firebase_auth.google_id_token.verify_firebase_token",
        side_effect=ValueError("invalid"),
    ):
        resp_invalid = client.post(
            "/api/analyze",
            json={"project_request": "Build a website"},
            headers={"Authorization": "Bearer bad-token"},
        )
    assert resp_invalid.status_code == 401
    assert resp_invalid.json()["error"]["code"] == "unauthorized"


def test_02_to_09_user_conversation_message_crud_and_ownership() -> None:
    engine, TestingSession = _make_test_db()
    db = TestingSession()

    # 2. User record creation & update (no duplicates on same firebase_uid)
    user_a = sync_firebase_user(
        db,
        firebase_uid="uid-alice",
        email="alice@example.com",
        name="Alice",
        profile_picture="https://example.com/alice.png",
    )
    user_a_updated = sync_firebase_user(
        db,
        firebase_uid="uid-alice",
        email="alice@example.com",
        name="Alice Smith",
        profile_picture="https://example.com/alice2.png",
    )
    assert user_a.id == user_a_updated.id
    assert user_a_updated.name == "Alice Smith"

    user_b = sync_firebase_user(
        db,
        firebase_uid="uid-bob",
        email="bob@example.com",
        name="Bob",
        profile_picture=None,
    )

    active_user: list[User] = [user_a_updated]

    def override_get_db():
        s = TestingSession()
        try:
            yield s
        finally:
            s.close()

    def override_get_current_user():
        return active_user[0]

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = override_get_current_user
    client = TestClient(app)

    try:
        # 3. Conversation creation
        create_resp = client.post("/api/conversations", json={"title": "Portal Brief"})
        assert create_resp.status_code == 201
        conv_id = create_resp.json()["id"]

        # 4. User message persistence
        msg_user_resp = client.post(
            f"/api/conversations/{conv_id}/messages",
            json={"role": "user", "content": "Build a portal with login."},
        )
        assert msg_user_resp.status_code == 201
        assert msg_user_resp.json()["role"] == "user"

        # 5. Assistant response persistence with JSON metadata
        msg_ai_resp = client.post(
            f"/api/conversations/{conv_id}/messages",
            json={
                "role": "assistant",
                "content": "Portal brief generated.",
                "metadata": {"completeness_score": 45},
            },
        )
        assert msg_ai_resp.status_code == 201
        assert msg_ai_resp.json()["metadata"] == {"completeness_score": 45}

        # 6. Conversation history retrieval
        list_resp = client.get("/api/conversations")
        assert list_resp.status_code == 200
        assert len(list_resp.json()) == 1
        assert list_resp.json()[0]["message_count"] == 2

        history_resp = client.get(f"/api/conversations/{conv_id}/messages")
        assert history_resp.status_code == 200
        msgs = history_resp.json()["messages"]
        assert [m["role"] for m in msgs] == ["user", "assistant"]

        # 7. Conversation renaming
        rename_resp = client.patch(
            f"/api/conversations/{conv_id}",
            json={"title": "Northstar Portal Redesign"},
        )
        assert rename_resp.status_code == 200
        assert rename_resp.json()["title"] == "Northstar Portal Redesign"

        # 9. Ownership isolation: Bob cannot view, message, rename, or delete Alice's conversation
        active_user[0] = user_b
        assert client.get("/api/conversations").json() == []
        assert client.get(f"/api/conversations/{conv_id}/messages").status_code == 404
        assert (
            client.post(
                f"/api/conversations/{conv_id}/messages",
                json={"role": "user", "content": "Unauthorized"},
            ).status_code
            == 404
        )
        assert (
            client.patch(
                f"/api/conversations/{conv_id}",
                json={"title": "Hacked"},
            ).status_code
            == 404
        )
        assert client.delete(f"/api/conversations/{conv_id}").status_code == 404

        # 8. Conversation deletion (cascades messages)
        active_user[0] = user_a_updated
        del_resp = client.delete(f"/api/conversations/{conv_id}")
        assert del_resp.status_code == 204
        assert client.get("/api/conversations").json() == []
        assert client.get(f"/api/conversations/{conv_id}/messages").status_code == 404
    finally:
        app.dependency_overrides.clear()
        db.close()
        engine.dispose()
