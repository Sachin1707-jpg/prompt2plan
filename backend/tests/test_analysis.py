import json
from unittest.mock import MagicMock, patch

import httpx
import pytest
from fastapi.testclient import TestClient
from google.genai import errors

from app.ai.analyzer import BriefAnalyzer
from app.ai.gemini_client import GeminiClient
from app.ai.output_parser import parse_and_validate_ai_output
from app.config import settings
from app.core.exceptions import (
    AIAuthenticationError,
    AIModelUnavailableError,
    AIOutputError,
    AIRateLimitError,
    AITimeoutError,
)
from app.main import app

client = TestClient(app)

REQUIRED_RESPONSE_KEYS = {
    "original_request",
    "summary",
    "requirements",
    "vague_terms",
    "deliverables",
    "responsibilities",
    "constraints",
    "questions",
    "checklist",
    "completeness",
    "scope_risks",
}

SAMPLE_AI_PAYLOAD = {
    "summary": {
        "title": "E-Commerce Website Brief",
        "project_type": "E-Commerce",
        "overview": "Build an online store with login and payment capabilities.",
        "readiness": "needs_clarification",
    },
    "requirements": [
        {
            "id": "req-001",
            "text": "E-commerce website",
            "category": "Core Product",
            "status": "confirmed",
            "evidence": "e-commerce website",
            "reason": "Explicitly requested.",
        },
        {
            "id": "req-002",
            "text": "Payment functionality",
            "category": "Payments",
            "status": "confirmed",
            "evidence": "payment functionality",
            "reason": "Payment capability explicitly requested.",
        },
        {
            "id": "req-003",
            "text": "Payment provider selection",
            "category": "Payments",
            "status": "missing",
            "evidence": "should be cleared by parser",
            "reason": "No payment provider specified.",
        },
        {
            "id": "req-004",
            "text": "Visual design direction",
            "category": "Design",
            "status": "unclear",
            "evidence": "modern",
            "reason": "Subjective descriptor without references.",
        },
    ],
    "vague_terms": [
        {
            "term": "modern",
            "excerpt": "Build a modern e-commerce website with login and payment functionality.",
            "issue": "No design references provided.",
            "suggestion": "Share 2–3 reference sites.",
        },
        {
            "term": "nonexistent phrase",
            "excerpt": "not in source",
            "issue": "Should be dropped by verifier.",
            "suggestion": "N/A",
        },
    ],
    "deliverables": ["Responsive e-commerce website"],
    "responsibilities": {"client": [], "team": []},
    "constraints": [],
    "questions": [
        {
            "id": "q-001",
            "question": "Which payment provider should we integrate?",
            "priority": "high",
            "category": "Payments",
            "reason": "Needed for checkout integration.",
        }
    ],
    "checklist": [
        {
            "id": "chk-001",
            "text": "Confirm payment provider",
            "category": "Payments",
            "completed": True,
        }
    ],
    "completeness": {
        "score": 40,
        "level": "high",
        "confirmed_count": 99,
        "unclear_count": 99,
        "missing_count": 99,
        "notes": "Key implementation details are still open.",
    },
    "scope_risks": [
        {
            "id": "risk-001",
            "title": "Undefined payment provider",
            "category": "Payments",
            "severity": "high",
            "description": "Checkout design depends on provider capabilities.",
            "mitigation": "Confirm provider before kickoff.",
        }
    ],
}


def test_output_parser_verifies_evidence_and_reconciles_counts() -> None:
    raw_request = "Build a modern e-commerce website with login and payment functionality."
    result = parse_and_validate_ai_output(json.dumps(SAMPLE_AI_PAYLOAD), raw_request)

    assert result.original_request == raw_request
    missing_req = next(r for r in result.requirements if r.id == "req-003")
    assert missing_req.evidence is None
    assert [v.term for v in result.vague_terms] == ["modern"]
    assert result.checklist[0].completed is False
    assert result.completeness.confirmed_count == 2
    assert result.completeness.unclear_count == 1
    assert result.completeness.missing_count == 1
    # Score is computed deterministically (not the fake LLM score of 40/high).
    assert result.completeness.score != 99
    assert isinstance(result.completeness.breakdown, dict)
    assert len(result.completeness.breakdown) >= 4
    expected_level = (
        "high"
        if result.completeness.score >= 75
        else "medium"
        if result.completeness.score >= 45
        else "low"
    )
    assert result.completeness.level == expected_level


def test_output_parser_drops_hallucinated_evidence_quote() -> None:
    raw_request = "Build a simple blog."
    bad_payload = {
        **SAMPLE_AI_PAYLOAD,
        "requirements": [
            {
                "id": "req-001",
                "text": "Simple blog",
                "category": "Core",
                "status": "confirmed",
                "evidence": "enterprise Kubernetes cluster",
                "reason": "Test hallucinated quote.",
            }
        ],
    }
    result = parse_and_validate_ai_output(json.dumps(bad_payload), raw_request)
    assert result.requirements[0].evidence is None
    assert result.requirements[0].status == "unclear"
    assert "unverified" in result.requirements[0].reason.lower()


def test_output_parser_rejects_invalid_json_and_empty_output() -> None:
    with pytest.raises(AIOutputError):
        parse_and_validate_ai_output("", "Build an app")
    with pytest.raises(AIOutputError):
        parse_and_validate_ai_output("{not json", "Build an app")


def test_analyzer_caches_identical_requests() -> None:
    mock_client = MagicMock(spec=GeminiClient)
    mock_client.model = "test-model"
    mock_client.generate_structured_json.return_value = json.dumps(SAMPLE_AI_PAYLOAD)

    analyzer = BriefAnalyzer(client=mock_client, cache_max_size=10)
    text = "Build a modern e-commerce website with login and payment functionality."

    first = analyzer.analyze(text)
    second = analyzer.analyze(text)

    assert first.model_dump() == second.model_dump()
    assert mock_client.generate_structured_json.call_count == 1


def test_gemini_client_missing_config_raises_clear_errors() -> None:
    no_key = GeminiClient(api_key="", model="test-model")
    with pytest.raises(AIAuthenticationError):
        no_key.generate_structured_json(
            prompt="p", system_instruction="s", json_schema={}
        )

    no_model = GeminiClient(api_key="fake-key", model="")
    with pytest.raises(AIModelUnavailableError):
        no_model.generate_structured_json(
            prompt="p", system_instruction="s", json_schema={}
        )


@pytest.mark.parametrize(
    ("status_code", "message", "expected_exc"),
    [
        (401, "Invalid API key secret-xyz", AIAuthenticationError),
        (429, "Quota exceeded", AIRateLimitError),
        (404, "Model not found", AIModelUnavailableError),
        (504, "Deadline exceeded", AITimeoutError),
    ],
)
def test_gemini_client_maps_api_errors(
    status_code: int,
    message: str,
    expected_exc: type[Exception],
) -> None:
    secret = "secret-xyz"
    gc = GeminiClient(api_key=secret, model="test-model")
    fake_api_err = errors.APIError(
        status_code,
        {"error": {"code": status_code, "message": message, "status": "ERR"}},
    )
    fake_sdk_client = MagicMock()
    fake_sdk_client.interactions.create.side_effect = fake_api_err
    gc._client = fake_sdk_client

    with pytest.raises(expected_exc) as exc_info:
        gc.generate_structured_json(prompt="p", system_instruction="s", json_schema={})
    assert secret not in str(exc_info.value)


def test_gemini_client_handles_timeout_exception() -> None:
    gc = GeminiClient(api_key="fake-key", model="test-model", timeout_seconds=1.0)
    fake_sdk_client = MagicMock()
    fake_sdk_client.interactions.create.side_effect = httpx.ReadTimeout("timed out")
    gc._client = fake_sdk_client

    with pytest.raises(AITimeoutError):
        gc.generate_structured_json(prompt="p", system_instruction="s", json_schema={})


def test_analyze_endpoint_returns_ai_structured_response(auth_db_override) -> None:
    payload = {
        "project_request": "Build a modern e-commerce website with login and payment functionality."
    }
    expected = parse_and_validate_ai_output(
        json.dumps(SAMPLE_AI_PAYLOAD),
        payload["project_request"],
    )
    with patch("app.services.analysis_service.analyze_with_ai", return_value=expected):
        response = client.post("/api/analyze", json=payload)

    assert response.status_code == 200
    data = response.json()
    assert REQUIRED_RESPONSE_KEYS.issubset(data.keys())
    assert data["original_request"] == payload["project_request"]
    assert data["conversation_id"] is not None
    assert data["user_message_id"] is not None
    assert data["assistant_message_id"] is not None


def test_analyze_endpoint_maps_ai_rate_limit_to_429(auth_db_override) -> None:
    with patch(
        "app.services.analysis_service.analyze_with_ai",
        side_effect=AIRateLimitError(),
    ):
        response = client.post("/api/analyze", json={"project_request": "Build a portal"})

    assert response.status_code == 429
    assert response.json()["error"]["code"] == "ai_rate_limit"
    # Failed AI calls must NOT persist fake responses or orphan conversations.
    assert client.get("/api/conversations").json() == []


def test_analyze_rejects_empty_and_whitespace_requests(auth_db_override) -> None:
    for bad_input in ("", "   \n\t  "):
        response = client.post("/api/analyze", json={"project_request": bad_input})
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "validation_error"


def test_analyze_rejects_missing_field(auth_db_override) -> None:
    response = client.post("/api/analyze", json={})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_analyze_rejects_request_exceeding_max_length(auth_db_override) -> None:
    too_long = "a" * (settings.max_request_length + 1)
    response = client.post("/api/analyze", json={"project_request": too_long})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_cors_header_respects_configured_origin() -> None:
    origin = settings.cors_origins[0]
    response = client.options(
        "/api/analyze",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
        },
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == origin
