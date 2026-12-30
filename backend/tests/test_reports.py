from io import BytesIO
from unittest.mock import patch

from fastapi.testclient import TestClient
from pypdf import PdfReader
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.firebase_auth import get_current_user
from app.database.models import Base, Conversation, EmailDraft, Message, User
from app.database.session import get_db
from app.main import app


def _complete_analysis_payload(title: str = "E-Commerce <B2B> & Storefront") -> dict:
    return {
        "original_request": "Build a modern B2B e-commerce store with login, Stripe/PayPal payments & role permissions.",
        "summary": {
            "title": title,
            "project_type": "E-Commerce",
            "overview": "Online B2B ordering platform with login, payments, and admin roles.",
            "readiness": "partially_defined",
        },
        "requirements": [
            {
                "id": "req-001",
                "text": "User login and authentication",
                "category": "Authentication",
                "status": "confirmed",
                "evidence": "login",
                "reason": "Explicitly requested by the client.",
            },
            {
                "id": "req-002",
                "text": "Online payment functionality",
                "category": "Payments",
                "status": "confirmed",
                "evidence": "Stripe/PayPal payments",
                "reason": "Payment capability requested.",
            },
            {
                "id": "req-003",
                "text": "Role-based access permissions",
                "category": "Users & Roles",
                "status": "confirmed",
                "evidence": "role permissions",
                "reason": "Multi-role access requested.",
            },
            {
                "id": "req-004",
                "text": "Visual design direction",
                "category": "Design & UX",
                "status": "unclear",
                "evidence": "modern",
                "reason": "Descriptor 'modern' lacks brand guide or reference sites.",
            },
            {
                "id": "req-005",
                "text": "Hosting & deployment provider",
                "category": "Hosting",
                "status": "missing",
                "evidence": None,
                "reason": "Target hosting infrastructure was not specified.",
            },
            {
                "id": "req-006",
                "text": "Acceptance criteria",
                "category": "Acceptance Criteria",
                "status": "missing",
                "evidence": None,
                "reason": "Sign-off acceptance criteria were not defined.",
            },
        ],
        "vague_terms": [
            {
                "term": "modern",
                "excerpt": "Build a modern B2B e-commerce store",
                "issue": "Subjective descriptor without visual references.",
                "suggestion": "Share 2-3 reference websites.",
            }
        ],
        "deliverables": [
            "Responsive B2B storefront",
            "Authenticated checkout flow",
            "Admin role management panel",
        ],
        "responsibilities": {"client": [], "team": []},
        "constraints": ["Must support desktop & mobile browsers"],
        "questions": [
            {
                "id": "q-001",
                "question": "Which hosting platform should we deploy to?",
                "priority": "high",
                "category": "Hosting",
                "reason": "Needed before deployment planning.",
            },
            {
                "id": "q-002",
                "question": "Can you share 2-3 reference websites for the visual style?",
                "priority": "medium",
                "category": "Design & UX",
                "reason": "Clarifies 'modern'.",
            },
        ],
        "checklist": [
            {
                "id": "chk-001",
                "text": "Confirm target hosting provider",
                "category": "Hosting",
                "completed": False,
            }
        ],
        "completeness": {
            "score": 55,
            "level": "medium",
            "confirmed_count": 3,
            "unclear_count": 1,
            "missing_count": 2,
            "notes": "Evaluated across applicable categories.",
        },
        "scope_risks": [
            {
                "id": "risk-001",
                "title": "Hosting infrastructure undecided",
                "category": "Hosting",
                "severity": "medium",
                "description": "No hosting vendor specified.",
                "mitigation": "Confirm hosting before deployment phase.",
            }
        ],
        "generated_brief": {
            "project_overview": {
                "title": title,
                "project_type": "E-Commerce",
                "summary": "Online B2B ordering platform.",
            },
            "confirmed_requirements": ["User login and authentication"],
            "deliverables": ["Responsive B2B storefront"],
            "features": ["User login and authentication"],
            "constraints": ["Must support desktop & mobile browsers"],
            "responsibilities": {"client": ["To be confirmed"], "team": ["To be confirmed"]},
            "timeline": {"deadline": "To be confirmed", "notes": "No deadline specified."},
            "unresolved_decisions": [],
            "client_questions": [],
            "acceptance_criteria": ["To be confirmed"],
            "checklist": [],
        },
    }


def _setup_report_env():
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

    alice = User(firebase_uid="uid-alice", email="alice@example.com", name="Alice")
    bob = User(firebase_uid="uid-bob", email="bob@example.com", name="Bob")
    db.add_all([alice, bob])
    db.commit()
    db.refresh(alice)
    db.refresh(bob)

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
        "engine": engine,
        "Session": TestingSession,
        "db": db,
        "alice": alice,
        "bob": bob,
        "active_user": active_user,
        "client": client,
    }


def _teardown(env: dict) -> None:
    app.dependency_overrides.clear()
    env["db"].close()
    env["engine"].dispose()


def test_reports_require_authentication() -> None:
    app.dependency_overrides.clear()
    client = TestClient(app)
    fake_id = "00000000-0000-0000-0000-000000000001"
    assert client.post(f"/api/reports/conversations/{fake_id}/generate").status_code == 401
    assert client.get(f"/api/reports/conversations/{fake_id}/latest").status_code == 401
    assert client.get(f"/api/reports/{fake_id}/pdf").status_code == 401


def test_complete_report_lifecycle_checklist_clarifications_pdf_and_isolation() -> None:
    env = _setup_report_env()
    db = env["db"]
    client = env["client"]
    alice = env["alice"]
    bob = env["bob"]

    try:
        conv = Conversation(user_id=alice.id, title="E-Commerce Storefront")
        db.add(conv)
        db.flush()
        db.add_all(
            [
                Message(
                    conversation_id=conv.id,
                    role="user",
                    content="Build a modern B2B e-commerce store with login, Stripe/PayPal payments & role permissions.",
                ),
                Message(
                    conversation_id=conv.id,
                    role="assistant",
                    content="Verified baseline analysis completed.",
                    message_metadata=_complete_analysis_payload(),
                ),
                EmailDraft(
                    user_id=alice.id,
                    conversation_id=conv.id,
                    recipient_email="client@acme.com",
                    subject="Quick clarification questions",
                    body="Which hosting provider do you prefer?",
                    status="draft",
                ),
            ]
        )
        db.commit()

        # 1. Generate Report v1
        gen1 = client.post(f"/api/reports/conversations/{conv.id}/generate")
        assert gen1.status_code == 201
        r1 = gen1.json()
        assert r1["version"] == 1
        rep = r1["report"]
        assert len(rep["conversation_analysis"]["confirmed_requirements"]) == 3
        assert len(rep["conversation_analysis"]["unclear_requirements"]) == 1
        assert len(rep["conversation_analysis"]["missing_information"]) == 2
        assert rep["conversation_analysis"]["completed_work"] == []  # never assumes requested work is done
        assert rep["development_roadmap"]["timeline_status"] == "To Be Confirmed"
        assert len(rep["risks_and_dependencies"]["identified_risks"]) == 1
        assert len(rep["risks_and_dependencies"]["possible_risks"]) == 1
        assert len(rep["client_clarification"]["unanswered"]) == 2
        assert len(rep["client_clarification"]["email_communications_summary"]) == 1

        # 2. Update checklist statuses & verify exact progress calculation
        items = rep["checklist"]["items"]
        assert len(items) >= 4
        first_id, second_id, third_id = items[0]["id"], items[1]["id"], items[2]["id"]

        assert (
            client.patch(f"/api/reports/checklist/{first_id}", json={"status": "completed"}).status_code
            == 200
        )
        assert (
            client.patch(f"/api/reports/checklist/{second_id}", json={"status": "in_progress"}).status_code
            == 200
        )
        assert (
            client.patch(f"/api/reports/checklist/{third_id}", json={"status": "blocked"}).status_code
            == 200
        )

        # Add manual task (and verify duplicate returns existing item cleanly)
        add1 = client.post(
            f"/api/reports/conversations/{conv.id}/checklist",
            json={"title": "Review legal privacy policy", "phase": "Final Handover", "priority": "low"},
        )
        add2 = client.post(
            f"/api/reports/conversations/{conv.id}/checklist",
            json={"title": "Review legal privacy policy", "phase": "Final Handover", "priority": "low"},
        )
        assert add1.status_code == 201
        assert add1.json()["id"] == add2.json()["id"]

        latest_after_chk = client.get(f"/api/reports/conversations/{conv.id}/latest").json()
        prog = latest_after_chk["report"]["checklist"]["progress"]
        assert prog["completed_tasks"] == 1
        assert prog["in_progress_tasks"] == 1
        assert prog["blocked_tasks"] == 1
        assert prog["total_tasks"] == len(items) + 1
        assert prog["completion_percentage"] == round((1 / (len(items) + 1)) * 100, 1)

        # 3. Record clarification answer (moves question out of unanswered & creates confirmed decision)
        q1_id = rep["client_clarification"]["unanswered"][0]["id"]
        ans_resp = client.patch(
            f"/api/reports/clarifications/{q1_id}",
            json={"answer_text": "We will deploy on AWS ECS.", "status": "answered"},
        )
        assert ans_resp.status_code == 200

        # 4. Update a decision & preserve history
        dec_id = rep["conversation_analysis"]["unresolved_decisions"][0]["id"]
        dec_resp = client.patch(
            f"/api/reports/decisions/{dec_id}",
            json={"status": "confirmed", "decided_by": "Client call"},
        )
        assert dec_resp.status_code == 200
        assert len(dec_resp.json()["history"]) >= 2

        # 5. Regenerate Report -> Version 2 created, v1 preserved, checklist statuses preserved
        gen2 = client.post(f"/api/reports/conversations/{conv.id}/generate")
        assert gen2.status_code == 201
        r2 = gen2.json()
        assert r2["version"] == 2
        assert len(r2["report"]["client_clarification"]["answered"]) == 1
        assert len(r2["report"]["client_clarification"]["unanswered"]) == 1
        assert r2["report"]["checklist"]["progress"]["completed_tasks"] == 1
        assert r2["report"]["checklist"]["progress"]["blocked_tasks"] == 1
        # Blocked task should surface as identified risk
        assert any(
            "Blocked" in rk["description"]
            for rk in r2["report"]["risks_and_dependencies"]["identified_risks"]
        )

        versions = client.get(f"/api/reports/conversations/{conv.id}/versions").json()
        assert [v["version"] for v in versions] == [2, 1]

        # 6. Multi-page PDF export (verifies special XML chars don't crash ReportLab!)
        pdf_resp = client.get(f"/api/reports/{r2['id']}/pdf")
        assert pdf_resp.status_code == 200
        assert pdf_resp.headers["content-type"] == "application/pdf"
        assert pdf_resp.content.startswith(b"%PDF-")

        reader = PdfReader(BytesIO(pdf_resp.content))
        assert 2 <= len(reader.pages) <= 6
        extracted = "\n".join(page.extract_text() or "" for page in reader.pages)
        assert "E-Commerce <B2B> & Storefront" in extracted
        assert "Version 2" in extracted
        assert "To Be Confirmed" in extracted
        assert "AWS ECS" in extracted
        assert f"Page 2 of {len(reader.pages)}" in extracted

        # 7. PDF generation error handled cleanly
        with patch(
            "app.api.routes.reports.render_project_report_pdf",
            side_effect=RuntimeError("boom"),
        ):
            # Calling through FastAPI unexpected error handler -> 500 JSON
            err_client = TestClient(app, raise_server_exceptions=False)
            err_resp = err_client.get(f"/api/reports/{r2['id']}/pdf")
            assert err_resp.status_code == 500

        # 8. User ownership isolation: Bob cannot read, update, regenerate, or download Alice's report
        env["active_user"][0] = bob
        assert client.post(f"/api/reports/conversations/{conv.id}/generate").status_code == 404
        assert client.get(f"/api/reports/conversations/{conv.id}/latest").status_code == 404
        assert client.get(f"/api/reports/conversations/{conv.id}/versions").status_code == 404
        assert client.get(f"/api/reports/{r2['id']}").status_code == 404
        assert client.get(f"/api/reports/{r2['id']}/pdf").status_code == 404
        assert (
            client.patch(
                f"/api/reports/checklist/{first_id}", json={"status": "pending"}
            ).status_code
            == 404
        )
        assert (
            client.patch(
                f"/api/reports/clarifications/{q1_id}",
                json={"answer_text": "Hijack", "status": "answered"},
            ).status_code
            == 404
        )
        assert (
            client.patch(
                f"/api/reports/decisions/{dec_id}", json={"status": "unresolved"}
            ).status_code
            == 404
        )
    finally:
        _teardown(env)


def test_empty_and_long_conversation_reports() -> None:
    env = _setup_report_env()
    db = env["db"]
    client = env["client"]
    alice = env["alice"]

    try:
        # Empty conversation produces clear warning and zero fabricated requirements
        empty_conv = Conversation(user_id=alice.id, title="Empty Project")
        db.add(empty_conv)
        db.commit()
        empty_resp = client.post(f"/api/reports/conversations/{empty_conv.id}/generate")
        assert empty_resp.status_code == 201
        empty_rep = empty_resp.json()["report"]
        assert empty_rep["conversation_analysis"]["total_messages"] == 0
        assert empty_rep["conversation_analysis"]["confirmed_requirements"] == []
        assert empty_rep["checklist"]["progress"]["completion_percentage"] == 0.0
        assert len(empty_rep["data_warnings"]) >= 1

        # Long conversation (24 messages) summarizes cleanly with warning
        long_conv = Conversation(user_id=alice.id, title="Long Discussion")
        db.add(long_conv)
        db.flush()
        for i in range(23):
            db.add(
                Message(
                    conversation_id=long_conv.id,
                    role="user" if i % 2 == 0 else "assistant",
                    content=f"Follow-up discussion turn {i + 1}.",
                )
            )
        db.add(
            Message(
                conversation_id=long_conv.id,
                role="assistant",
                content="Final verified analysis.",
                message_metadata=_complete_analysis_payload("Long Project"),
            )
        )
        db.commit()

        long_resp = client.post(f"/api/reports/conversations/{long_conv.id}/generate")
        assert long_resp.status_code == 201
        long_rep = long_resp.json()["report"]
        assert long_rep["conversation_analysis"]["total_messages"] == 24
        assert any("Long conversation" in w for w in long_rep["data_warnings"])
    finally:
        _teardown(env)
