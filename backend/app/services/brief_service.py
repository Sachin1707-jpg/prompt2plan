from app.models.response import AnalyzeResponse
from app.schemas.analysis import (
    TO_BE_CONFIRMED,
    BriefOverview,
    BriefTimeline,
    BriefUnresolvedDecision,
    GeneratedBrief,
    Responsibilities,
)
from app.services.analysis_service import analyze_project_request

_FEATURE_CATEGORIES: frozenset[str] = frozenset(
    {
        "Core Product",
        "Features",
        "Payments",
        "Authentication",
        "Authorization",
        "Users & Roles",
        "Data",
        "Integrations",
        "API",
        "Notifications",
        "Reporting & Exports",
        "Documents",
        "Administration",
        "Discovery",
        "Platform",
    }
)

_ACCEPTANCE_CATEGORIES: frozenset[str] = frozenset(
    {
        "Acceptance Criteria",
        "Quality Assurance",
        "Performance",
    }
)


def _clean_list(items: list[str]) -> list[str]:
    return [item.strip() for item in items if item and item.strip()]


def generate_project_brief(analysis: AnalyzeResponse) -> GeneratedBrief:
    """Convert verified analysis findings into an editable 10-section project brief.

    Strict factual guarantees:
    - Only `status == "confirmed"` requirements appear in confirmed facts, features,
      timeline, and acceptance criteria.
    - `unclear` and `missing` items remain isolated inside `unresolved_decisions`.
    - Responsibilities and deadlines are never invented; unspecified fields are
      explicitly marked `"To be confirmed"`.
    - Returns fresh copies so subsequent user edits never mutate original analysis.
    """
    confirmed_reqs = [r for r in analysis.requirements if r.status == "confirmed"]
    unresolved_reqs = [r for r in analysis.requirements if r.status in {"unclear", "missing"}]

    # 1. Project overview
    overview_summary = analysis.summary.overview.strip() or TO_BE_CONFIRMED
    project_overview = BriefOverview(
        title=analysis.summary.title.strip() or TO_BE_CONFIRMED,
        project_type=analysis.summary.project_type.strip() or TO_BE_CONFIRMED,
        summary=overview_summary,
    )

    # 2. Confirmed requirements (verified confirmed items only)
    confirmed_requirements = [r.text for r in confirmed_reqs]

    # 3. Deliverables
    deliverables = _clean_list(analysis.deliverables) or [TO_BE_CONFIRMED]

    # 4. Features (strictly confirmed feature-category requirements)
    features = [r.text for r in confirmed_reqs if r.category in _FEATURE_CATEGORIES]
    if not features:
        features = [TO_BE_CONFIRMED]

    # 5. Constraints
    constraints = _clean_list(analysis.constraints) or [TO_BE_CONFIRMED]

    # 6. Responsibilities (never invent ownership)
    client_resp = _clean_list(analysis.responsibilities.client)
    team_resp = _clean_list(analysis.responsibilities.team)
    responsibilities = Responsibilities(
        client=client_resp if client_resp else [TO_BE_CONFIRMED],
        team=team_resp if team_resp else [TO_BE_CONFIRMED],
    )

    # 7. Timeline (use only verified confirmed timeline statements; never invent dates)
    confirmed_timeline = [r for r in confirmed_reqs if r.category == "Timeline"]
    unresolved_timeline = [r for r in unresolved_reqs if r.category == "Timeline"]
    if confirmed_timeline and not unresolved_timeline:
        deadline = "; ".join(r.text for r in confirmed_timeline)
        timeline_notes = "Confirmed directly in the original request."
    elif confirmed_timeline and unresolved_timeline:
        deadline = "; ".join(r.text for r in confirmed_timeline)
        timeline_notes = (
            "Partially specified — unresolved details: "
            + "; ".join(r.text for r in unresolved_timeline)
        )
    elif unresolved_timeline:
        deadline = TO_BE_CONFIRMED
        timeline_notes = (
            "Timeline needs clarification: "
            + "; ".join(r.text for r in unresolved_timeline)
        )
    else:
        deadline = TO_BE_CONFIRMED
        timeline_notes = "No deadline or milestone was specified in the original request."

    timeline = BriefTimeline(deadline=deadline, notes=timeline_notes)

    # 8. Unresolved decisions (unclear & missing items strictly separated)
    unresolved_decisions = [
        BriefUnresolvedDecision(
            id=f"dec-{idx:03d}",
            text=req.text,
            status=req.status,  # type: ignore[arg-type]
            reason=req.reason,
            resolved=False,
        )
        for idx, req in enumerate(unresolved_reqs, start=1)
    ]

    # 9. Client questions (copied to keep independent of original findings)
    client_questions = [q.model_copy(deep=True) for q in analysis.questions]

    # 10. Acceptance criteria (confirmed QA/acceptance/performance items only)
    acceptance_criteria = [
        r.text for r in confirmed_reqs if r.category in _ACCEPTANCE_CATEGORIES
    ]
    if not acceptance_criteria:
        acceptance_criteria = [TO_BE_CONFIRMED]

    checklist = [item.model_copy(deep=True) for item in analysis.checklist]

    return GeneratedBrief(
        project_overview=project_overview,
        confirmed_requirements=confirmed_requirements,
        deliverables=deliverables,
        features=features,
        constraints=constraints,
        responsibilities=responsibilities,
        timeline=timeline,
        unresolved_decisions=unresolved_decisions,
        client_questions=client_questions,
        acceptance_criteria=acceptance_criteria,
        checklist=checklist,
    )


def build_analysis_response(project_request: str) -> AnalyzeResponse:
    """Analyze a request and attach a clean generated brief separate from raw findings."""
    analysis = analyze_project_request(project_request)
    brief = generate_project_brief(analysis)
    return analysis.model_copy(update={"generated_brief": brief})
