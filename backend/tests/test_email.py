import json
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.exceptions import EmailSendError, GmailAuthError
from app.core.firebase_auth import get_current_user
from app.database.models import Base, Conversation, Message, User
from app.database.session import get_db
from app.main import app

SAMPLE_ANALYSIS = {
    "original_request": "Build an online store with login and payment functionality.",
    "summary": {
        "title": "Online Store Brief",
        "project_type": "E-Commerce",
        "overview": "Build an online store with user login and payments.",
        "readiness": "needs_clarification",
    },
    "requirements": [
        {
            "id": "req-001",
            "text": "User login",
            "category": "Authentication",
            "status": "confirmed",
            "evidence": "login",
            "reason": "Explicitly stated.",
        },
        {
            "id": "req-002",
            "text": "Payment provider selection",
            "category": "Payments",
            "status": "missing",
            "evidence": None,
            "reason": "No provider specified.",
        },
    ],
    "vague_terms": [],
    "deliverables": ["Responsive online store"],
    "responsibilities": {"client": [], "team": []},
    "constraints": [],
    "questions": [
        {
            "id": "q-001",
            "question": "Which payment provider would you like to use (e.g., Stripe or PayPal)?",
            "priority": "high",
            "category": "Payments",
            "reason": "Needed to scope checkout.",
        }
    ],
    "checklist": [],
    "completeness": {
        "score": 40,
        "level": "low",
        "confirmed_count": 1,
        "unclear_count": 0,
        "missing_count": 1,
        "notes": "Missing payment provider.",
    },
    "scope_risks": [],
}


def _setup_email_test_env():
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

    alice = User(firebase_uid="uid-a", email="alice@example.com", name="Alice")
    bob = User(firebase_uid="uid-b", email="bob@example.com", name="Bob")
    db.add_all([alice, bob])
    db.commit()
    db.refresh(alice)
    db.refresh(bob)

    conv = Conversation(user_id=alice.id, title="Online Store Brief")
    db.add(conv)
    db.flush()
    db.add(
        Message(
            conversation_id=conv.id,
            role="user",
            content=SAMPLE_ANALYSIS["original_request"],
            message_metadata=None,
        )
    )
    db.add(
        Message(
            conversation_id=conv.id,
            role="assistant",
            content="Online store brief ready.",
            message_metadata=SAMPLE_ANALYSIS,
        )
    )
    db.commit()
    db.refresh(conv)
    return engine, TestingSession, db, alice, bob, conv


def test_unauthenticated_email_endpoints_rejected() -> None:
    app.dependency_overrides.clear()
    client = TestClient(app)
    assert client.get("/api/email/status").status_code == 401
    assert (
        client.post(
            "/api/email/send",
            json={
                "draft_id": "00000000-0000-0000-0000-000000000001",
                "recipient_email": "client@example.com",
                "subject": "Hello",
                "body": "Body",
                "confirm_send": True,
            },
        ).status_code
        == 401
    )


def test_email_generate_edit_regenerate_send_and_isolation() -> None:
    engine, TestingSession, db, alice, bob, conv = _setup_email_test_env()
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

    fake_ai = MagicMock()
    fake_ai.generate_structured_json.return_value = json.dumps(
        {
            "subject": "Quick questions about your online store project",
            "body": (
                "Hi,\n\nThanks for sharing your project request for an online store.\n"
                "1. Which payment provider would you like to use?\n\nBest regards,\nAlice"
            ),
        }
    )

    try:
        # Invalid recipient email rejected
        bad_resp = client.post(
            "/api/email/generate",
            json={"conversation_id": str(conv.id), "recipient_email": "not-an-email"},
        )
        assert bad_resp.status_code == 422

        # Generate draft from persisted verified analysis (status='draft', never auto-sent)
        with patch("app.services.email_service.GeminiClient", return_value=fake_ai):
            gen_resp = client.post(
                "/api/email/generate",
                json={
                    "conversation_id": str(conv.id),
                    "recipient_email": "client@company.com",
                },
            )
        assert gen_resp.status_code == 201
        draft = gen_resp.json()
        assert draft["status"] == "draft"
        assert draft["sent_at"] is None
        assert draft["conversation_id"] == str(conv.id)
        draft_id = draft["id"]

        # Verify prompt excluded internal risk score / sent confirmed items separately
        prompt_sent = fake_ai.generate_structured_json.call_args.kwargs["prompt"]
        assert "already_confirmed_do_not_reask" in prompt_sent
        assert "User login" in prompt_sent
        assert "Which payment provider" in prompt_sent

        # Edit subject & body
        patch_resp = client.patch(
            f"/api/email/drafts/{draft_id}",
            json={"subject": "Edited subject", "body": "Edited body text."},
        )
        assert patch_resp.status_code == 200
        assert patch_resp.json()["subject"] == "Edited subject"

        # Regenerate creates a fresh draft linked to the same conversation
        with patch("app.services.email_service.GeminiClient", return_value=fake_ai):
            regen_resp = client.post(
                "/api/email/generate",
                json={
                    "conversation_id": str(conv.id),
                    "recipient_email": "client@company.com",
                    "regenerate": True,
                },
            )
        assert regen_resp.status_code == 201
        assert regen_resp.json()["id"] != draft_id

        # Send blocked without explicit confirm_send=true
        no_confirm = client.post(
            "/api/email/send",
            json={
                "draft_id": draft_id,
                "recipient_email": "client@company.com",
                "subject": "Edited subject",
                "body": "Edited body text.",
                "confirm_send": False,
            },
        )
        assert no_confirm.status_code == 400

        # Gmail not connected -> 401 gmail_not_connected and status remains 'draft' (never fake success)
        with patch(
            "app.services.email_service.send_via_gmail_api",
            side_effect=GmailAuthError(
                "Gmail is not connected.", code="gmail_not_connected"
            ),
        ):
            unconf = client.post(
                "/api/email/send",
                json={
                    "draft_id": draft_id,
                    "recipient_email": "client@company.com",
                    "subject": "Edited subject",
                    "body": "Edited body text.",
                    "confirm_send": True,
                },
            )
        assert unconf.status_code == 401
        assert unconf.json()["error"]["code"] == "gmail_not_connected"
        drafts_after_unconf = client.get(f"/api/email/drafts/{conv.id}").json()
        assert next(d for d in drafts_after_unconf if d["id"] == draft_id)["status"] == "draft"

        # Failed Gmail API send -> 502 and status='failed'
        with patch(
            "app.services.email_service.send_via_gmail_api",
            side_effect=EmailSendError("Gmail API rejected the email request."),
        ):
            fail_resp = client.post(
                "/api/email/send",
                json={
                    "draft_id": draft_id,
                    "recipient_email": "client@company.com",
                    "subject": "Edited subject",
                    "body": "Edited body text.",
                    "confirm_send": True,
                },
            )
        assert fail_resp.status_code == 502
        drafts_after_fail = client.get(f"/api/email/drafts/{conv.id}").json()
        assert next(d for d in drafts_after_fail if d["id"] == draft_id)["status"] == "failed"

        # Successful Gmail API send -> 200, status='sent', sent_at populated
        with patch(
            "app.services.email_service.send_via_gmail_api",
            return_value={"id": "gmail-msg-1"},
        ):
            ok_send = client.post(
                "/api/email/send",
                json={
                    "draft_id": draft_id,
                    "recipient_email": "client@company.com",
                    "subject": "Edited subject",
                    "body": "Edited body text.",
                    "confirm_send": True,
                },
            )
        assert ok_send.status_code == 200
        assert ok_send.json()["status"] == "sent"
        assert ok_send.json()["sent_at"] is not None

        # Duplicate send prevented -> 409 conflict
        dup_send = client.post(
            "/api/email/send",
            json={
                "draft_id": draft_id,
                "recipient_email": "client@company.com",
                "subject": "Edited subject",
                "body": "Edited body text.",
                "confirm_send": True,
            },
        )
        assert dup_send.status_code == 409

        # Ownership isolation: Bob cannot read, edit, generate, or send Alice's drafts
        active_user[0] = bob
        assert client.get(f"/api/email/drafts/{conv.id}").status_code == 404
        assert (
            client.patch(
                f"/api/email/drafts/{draft_id}",
                json={"subject": "Hijack"},
            ).status_code
            == 404
        )
        assert (
            client.post(
                "/api/email/send",
                json={
                    "draft_id": draft_id,
                    "recipient_email": "bob@example.com",
                    "subject": "Hijack",
                    "body": "Hijack",
                    "confirm_send": True,
                },
            ).status_code
            == 404
        )
    finally:
        app.dependency_overrides.clear()
        db.close()
        engine.dispose()
