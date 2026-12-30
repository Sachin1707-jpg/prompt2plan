import json
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.ai.output_parser import parse_and_validate_ai_output
from app.config import settings
from app.core.exceptions import (
    AIModelUnavailableError,
    AIOutputError,
    AIRateLimitError,
    AITimeoutError,
)
from app.main import app
from app.schemas.analysis import TO_BE_CONFIRMED
from app.services.brief_service import generate_project_brief

client = TestClient(app)


def _valid_ai_json(overrides: dict | None = None) -> str:
    payload = {
        "summary": {
            "title": "Sample Storefront Brief",
            "project_type": "E-Commerce",
            "overview": "Build an online store with login and payment functionality.",
            "readiness": "needs_clarification",
        },
        "requirements": [
            {
                "id": "req-001",
                "text": "Online store",
                "category": "Core Product",
                "status": "confirmed",
                "evidence": "e-commerce website",
                "reason": "Explicitly stated.",
            },
            {
                "id": "req-002",
                "text": "Payment functionality",
                "category": "Payments",
                "status": "confirmed",
                "evidence": "payment functionality",
                "reason": "Payment capability explicitly requested.",
            },
        ],
        "vague_terms": [
            {
                "term": "modern",
                "excerpt": "Build a modern e-commerce website with login and payment functionality.",
                "issue": "No visual references provided.",
                "suggestion": "Share 2–3 reference sites.",
            }
        ],
        "deliverables": ["Responsive storefront"],
        "responsibilities": {"client": [], "team": []},
        "constraints": [],
        "questions": [
            {
                "id": "q-001",
                "question": "Which payment provider should be used?",
                "priority": "high",
                "category": "Payments",
                "reason": "Provider missing.",
            }
        ],
        "checklist": [
            {
                "id": "chk-001",
                "text": "Confirm payment provider",
                "category": "Payments",
                "completed": False,
            }
        ],
        "completeness": {
            "score": 50,
            "level": "medium",
            "confirmed_count": 2,
            "unclear_count": 0,
            "missing_count": 0,
            "notes": "Baseline.",
        },
        "scope_risks": [],
    }
    if overrides:
        payload.update(overrides)
    return json.dumps(payload)


def test_audit_01_empty_request(auth_db_override) -> None:
    resp = client.post("/api/analyze", json={"project_request": ""})
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "validation_error"


def test_audit_02_valid_request(auth_db_override) -> None:
    req_text = "Build a modern e-commerce website with login and payment functionality."
    parsed = parse_and_validate_ai_output(_valid_ai_json(), req_text)
    with patch("app.services.analysis_service.analyze_with_ai", return_value=parsed):
        resp = client.post("/api/analyze", json={"project_request": req_text})
    assert resp.status_code == 200
    body = resp.json()
    assert body["original_request"] == req_text
    assert body["generated_brief"] is not None
    assert body["generated_brief"]["timeline"]["deadline"] == TO_BE_CONFIRMED


def test_audit_03_very_long_request_boundary(auth_db_override) -> None:
    too_long = "x" * (settings.max_request_length + 1)
    resp_over = client.post("/api/analyze", json={"project_request": too_long})
    assert resp_over.status_code == 422
    assert resp_over.json()["error"]["code"] == "validation_error"

    exact_limit = "Build a web app. " + ("detail " * 1420)
    exact_limit = exact_limit[: settings.max_request_length]
    parsed = parse_and_validate_ai_output(_valid_ai_json(), exact_limit)
    with patch("app.services.analysis_service.analyze_with_ai", return_value=parsed):
        resp_exact = client.post("/api/analyze", json={"project_request": exact_limit})
    assert resp_exact.status_code == 200


def test_audit_04_invalid_input_types_and_malformed_json(auth_db_override) -> None:
    resp_int = client.post("/api/analyze", json={"project_request": 12345})
    assert resp_int.status_code == 422

    resp_null = client.post("/api/analyze", json={"project_request": None})
    assert resp_null.status_code == 422

    resp_malformed = client.post(
        "/api/analyze",
        content="{not valid json",
        headers={"Content-Type": "application/json"},
    )
    assert resp_malformed.status_code == 422
    assert resp_malformed.json()["error"]["code"] == "validation_error"

    # Control characters only -> sanitized to empty -> 422
    resp_ctrl = client.post("/api/analyze", json={"project_request": "\x00\x01\x07"})
    assert resp_ctrl.status_code == 422


def test_audit_05_ai_timeout_returns_504(auth_db_override) -> None:
    with patch(
        "app.services.analysis_service.analyze_with_ai",
        side_effect=AITimeoutError(),
    ):
        resp = client.post("/api/analyze", json={"project_request": "Build a website."})
    assert resp.status_code == 504
    assert resp.json()["error"]["code"] == "ai_timeout"


def test_audit_06_ai_rate_limit_returns_429(auth_db_override) -> None:
    with patch(
        "app.services.analysis_service.analyze_with_ai",
        side_effect=AIRateLimitError(),
    ):
        resp = client.post("/api/analyze", json={"project_request": "Build a website."})
    assert resp.status_code == 429
    assert resp.json()["error"]["code"] == "ai_rate_limit"


def test_audit_07_invalid_structured_output_returns_502(auth_db_override) -> None:
    with patch(
        "app.services.analysis_service.analyze_with_ai",
        side_effect=AIOutputError("Malformed JSON from model."),
    ):
        resp = client.post("/api/analyze", json={"project_request": "Build a website."})
    assert resp.status_code == 502
    assert resp.json()["error"]["code"] == "ai_invalid_output"

    # Also test model unavailable maps to 503
    with patch(
        "app.services.analysis_service.analyze_with_ai",
        side_effect=AIModelUnavailableError(),
    ):
        resp_503 = client.post("/api/analyze", json={"project_request": "Build a website."})
    assert resp_503.status_code == 503
    assert resp_503.json()["error"]["code"] == "ai_model_unavailable"


def test_audit_08_unsupported_evidence_downgraded_and_excluded_from_confirmed() -> None:
    req_text = "Build a modern e-commerce website with login and payment functionality."
    raw = _valid_ai_json(
        {
            "requirements": [
                {
                    "id": "req-001",
                    "text": "Blockchain NFT checkout",
                    "category": "Payments",
                    "status": "confirmed",
                    "evidence": "accept Ethereum NFTs at checkout",
                    "reason": "Fabricated by AI.",
                }
            ]
        }
    )
    result = parse_and_validate_ai_output(raw, req_text)
    brief = generate_project_brief(result)

    assert result.requirements[0].status == "unclear"
    assert result.requirements[0].evidence is None
    assert "Blockchain NFT checkout" not in brief.confirmed_requirements
    assert any(d.text == "Blockchain NFT checkout" for d in brief.unresolved_decisions)


def test_audit_09_missing_deadline_flagged_in_risks_and_brief() -> None:
    req_text = "Build an e-commerce website with payment functionality. Need to launch ASAP."
    raw = _valid_ai_json(
        {
            "requirements": [
                {
                    "id": "req-001",
                    "text": "E-commerce website",
                    "category": "Core Product",
                    "status": "confirmed",
                    "evidence": "e-commerce website",
                    "reason": "Explicit.",
                },
                {
                    "id": "req-002",
                    "text": "Launch deadline",
                    "category": "Timeline",
                    "status": "missing",
                    "evidence": None,
                    "reason": "No exact date provided.",
                },
            ]
        }
    )
    result = parse_and_validate_ai_output(raw, req_text)
    brief = generate_project_brief(result)

    assert any("deadline" in r.title.lower() for r in result.scope_risks)
    assert brief.timeline.deadline == TO_BE_CONFIRMED


def test_audit_10_contradictory_requirements_detected_as_high_risk() -> None:
    req_text = (
        "Build a static website with no backend and no database, "
        "plus real-time multiplayer chat and recurring subscription billing."
    )
    raw = _valid_ai_json(
        {
            "requirements": [
                {
                    "id": "req-001",
                    "text": "Static website with no backend",
                    "category": "Core Product",
                    "status": "confirmed",
                    "evidence": "static website with no backend and no database",
                    "reason": "Explicit constraint.",
                },
                {
                    "id": "req-002",
                    "text": "Real-time multiplayer chat",
                    "category": "Features",
                    "status": "unclear",
                    "evidence": "real-time multiplayer chat",
                    "reason": "Conflicts with no-backend constraint.",
                },
            ],
            "scope_risks": [
                {
                    "id": "risk-001",
                    "title": "Architectural Impossibility",
                    "category": "Infrastructure",
                    "severity": "high",
                    "description": "No backend conflicts with real-time chat.",
                    "mitigation": "Align on backend requirements.",
                },
                {
                    "id": "risk-002",
                    "title": "Unspecified Payment Gateway",
                    "category": "Integrations",
                    "severity": "high",
                    "description": "No payment gateway specified.",
                    "mitigation": "Choose a payment gateway.",
                },
            ],
        }
    )
    result = parse_and_validate_ai_output(raw, req_text)
    high_risks = [r for r in result.scope_risks if r.severity == "high"]
    # Contradictory request MUST be capped at low completeness (<= 44).
    assert result.completeness.score <= 44
    assert result.completeness.level == "low"
    # Semantic dedup prevents duplicate payment gateway/provider & contradiction risks.
    assert len([r for r in high_risks if "payment" in r.title.lower()]) == 1
    assert len([r for r in high_risks if "architectur" in r.title.lower() or "conflict" in r.title.lower()]) == 1
