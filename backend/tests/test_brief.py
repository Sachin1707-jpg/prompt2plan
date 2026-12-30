from fastapi.testclient import TestClient

from app.main import app
from app.models.response import AnalyzeResponse
from app.schemas.analysis import (
    TO_BE_CONFIRMED,
    ChecklistItem,
    ClientQuestion,
    CompletenessScore,
    ProjectSummary,
    Requirement,
    Responsibilities,
)
from app.services.brief_service import generate_project_brief

client = TestClient(app)


def _sample_analysis(*, include_confirmed_timeline: bool = False) -> AnalyzeResponse:
    requirements = [
        Requirement(
            id="req-001",
            text="Customer portal redesign",
            category="Core Product",
            status="confirmed",
            evidence="customer portal redesign",
            reason="Explicitly stated.",
        ),
        Requirement(
            id="req-002",
            text="Payment functionality",
            category="Payments",
            status="confirmed",
            evidence="payment functionality",
            reason="Explicitly stated.",
        ),
        Requirement(
            id="req-003",
            text="Enterprise SSO support",
            category="Authentication",
            status="unclear",
            evidence="SSO at some point",
            reason="Phase priority unresolved.",
        ),
        Requirement(
            id="req-004",
            text="Payment provider selection",
            category="Payments",
            status="missing",
            evidence=None,
            reason="No provider specified.",
        ),
    ]
    if include_confirmed_timeline:
        requirements.append(
            Requirement(
                id="req-005",
                text="Launch by June 15, 2027",
                category="Timeline",
                status="confirmed",
                evidence="June 15, 2027",
                reason="Explicit launch date.",
            )
        )
        requirements.append(
            Requirement(
                id="req-006",
                text="Lighthouse score >= 90",
                category="Acceptance Criteria",
                status="confirmed",
                evidence="Lighthouse >= 90",
                reason="Explicit acceptance threshold.",
            )
        )

    return AnalyzeResponse(
        original_request="Customer portal redesign with payment functionality and SSO at some point.",
        summary=ProjectSummary(
            title="Customer Portal Redesign Brief",
            project_type="Web Portal",
            overview="Redesign the customer portal with payment capabilities.",
            readiness="needs_clarification",
        ),
        requirements=requirements,
        vague_terms=[],
        deliverables=["Redesigned portal UI"] if include_confirmed_timeline else [],
        responsibilities=Responsibilities(client=[], team=[]),
        constraints=[],
        questions=[
            ClientQuestion(
                id="q-001",
                question="Which payment provider should be used?",
                priority="high",
                category="Payments",
                reason="Needed for integration scope.",
            )
        ],
        checklist=[
            ChecklistItem(
                id="chk-001",
                text="Confirm payment provider",
                category="Payments",
                completed=False,
            )
        ],
        completeness=CompletenessScore(
            score=40,
            level="low",
            confirmed_count=2,
            unclear_count=1,
            missing_count=1,
            notes="Needs clarification.",
        ),
        scope_risks=[],
    )


def test_generate_brief_contains_all_ten_sections_and_never_promotes_unclear() -> None:
    analysis = _sample_analysis(include_confirmed_timeline=False)
    brief = generate_project_brief(analysis)

    assert brief.project_overview.title == "Customer Portal Redesign Brief"
    assert "Customer portal redesign" in brief.confirmed_requirements
    assert "Payment functionality" in brief.confirmed_requirements

    # Unclear and missing items MUST NOT appear as confirmed facts or features.
    assert "Enterprise SSO support" not in brief.confirmed_requirements
    assert "Enterprise SSO support" not in brief.features
    assert "Payment provider selection" not in brief.confirmed_requirements

    # They must appear inside unresolved_decisions.
    unresolved_texts = [d.text for d in brief.unresolved_decisions]
    assert "Enterprise SSO support" in unresolved_texts
    assert "Payment provider selection" in unresolved_texts

    # Unspecified fields explicitly show "To be confirmed" — never fabricated.
    assert brief.deliverables == [TO_BE_CONFIRMED]
    assert brief.constraints == [TO_BE_CONFIRMED]
    assert brief.responsibilities.client == [TO_BE_CONFIRMED]
    assert brief.responsibilities.team == [TO_BE_CONFIRMED]
    assert brief.timeline.deadline == TO_BE_CONFIRMED
    assert brief.acceptance_criteria == [TO_BE_CONFIRMED]


def test_generate_brief_includes_confirmed_timeline_and_acceptance_criteria() -> None:
    analysis = _sample_analysis(include_confirmed_timeline=True)
    brief = generate_project_brief(analysis)

    assert brief.timeline.deadline == "Launch by June 15, 2027"
    assert brief.deliverables == ["Redesigned portal UI"]
    assert brief.acceptance_criteria == ["Lighthouse score >= 90"]


def test_editing_generated_brief_does_not_mutate_original_analysis() -> None:
    analysis = _sample_analysis(include_confirmed_timeline=False)
    brief = generate_project_brief(analysis)

    brief.confirmed_requirements.append("User-added requirement")
    brief.client_questions[0].question = "Edited question?"
    brief.checklist[0].completed = True

    assert "User-added requirement" not in [r.text for r in analysis.requirements]
    assert analysis.questions[0].question == "Which payment provider should be used?"
    assert analysis.checklist[0].completed is False


def test_brief_generate_endpoint_returns_200() -> None:
    analysis = _sample_analysis(include_confirmed_timeline=True)
    response = client.post("/api/brief/generate", json=analysis.model_dump())
    assert response.status_code == 200
    data = response.json()
    for key in (
        "project_overview",
        "confirmed_requirements",
        "deliverables",
        "features",
        "constraints",
        "responsibilities",
        "timeline",
        "unresolved_decisions",
        "client_questions",
        "acceptance_criteria",
        "checklist",
    ):
        assert key in data
