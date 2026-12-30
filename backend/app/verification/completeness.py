"""Deterministic, category-weighted project brief completeness scoring.

Scoring Formula
---------------
Seven defined project-information categories carry base weights summing to 100:

- `scope` (20, always applicable):
  Clear project overview and confirmed core scope vs. unclear/missing scope items.
- `features` (20, always applicable):
  Ratio of confirmed vs. unclear/missing functional/feature requirements
  (`confirmed=1.0`, `unclear=0.5`, `missing=0.0`).
- `deliverables` (15, always applicable):
  1.0 if explicit deliverables are listed; 0.5 if confirmed features exist without
  explicit deliverable entries; 0.0 otherwise.
- `timeline` (15, always applicable):
  1.0 if explicit deadline/date appears in the request (and timeline is not flagged
  missing/unclear); 0.5 if timeline wording is vague/unclear; 0.0 if missing.
- `responsibilities` (10, conditional):
  Applicable only when collaboration, handoffs, assets, APIs, or responsibilities
  are mentioned (or flagged). Excluded from the denominator for small standalone
  requests so the score does not imply every project requires every category.
- `constraints` (10, conditional):
  Applicable only when budget, compliance, technical/hosting constraints, or
  backend reuse are mentioned or flagged as missing/unclear.
- `acceptance_criteria` (10, conditional):
  Applicable only when deliverables/quality terms (performance, security, testing,
  QA, compliance) or acceptance criteria items are present.

Final score:
    score = round(100 * sum(w_c * s_c for c in applicable) / sum(w_c for c in applicable))

Levels:
    - "high":   score >= 75
    - "medium": 45 <= score < 75
    - "low":    score < 45
"""

import re

from app.schemas.analysis import (
    CompletenessLevel,
    CompletenessScore,
    ProjectSummary,
    Requirement,
    Responsibilities,
    ScopeRisk,
)

CATEGORY_WEIGHTS: dict[str, int] = {
    "scope": 20,
    "features": 20,
    "deliverables": 15,
    "timeline": 15,
    "responsibilities": 10,
    "constraints": 10,
    "acceptance_criteria": 10,
}

_EXPLICIT_DATE_RE = re.compile(
    r"\b(?:\d{4}-\d{2}-\d{2}"
    r"|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d{1,2}(?:,\s*\d{4})?"
    r"|(?:in|within|by)\s+\d+\s+(?:days?|weeks?|months?)"
    r"|q[1-4]\s+\d{4})\b",
    re.IGNORECASE,
)

_VAGUE_TIMELINE_RE = re.compile(
    r"\b(?:asap|soon|deadline|launch|timeline|sometime\s+before|next\s+month|q[1-4])\b",
    re.IGNORECASE,
)

_COLLABORATION_RE = re.compile(
    r"\b(?:team|client|responsible|provide|handover|handoff|api|docs|assets|photos|csv|brand\s+guide|stakeholder|agency)\b",
    re.IGNORECASE,
)

_CONSTRAINT_RE = re.compile(
    r"\b(?:budget|\$|€|£|₹|usd|eur|gbp|inr|cost|free|hipaa|gdpr|compliance|without\s+rebuilding|no\s+backend|no\s+database|existing\s+backend|static|hosting|vercel|render)\b",
    re.IGNORECASE,
)

_QUALITY_RE = re.compile(
    r"\b(?:acceptance|criteria|qa|testing|test\s+coverage|performance|latency|uptime|load\s+time|sla|audit|security|hipaa|gdpr|wcag|responsive|fast|scalable|modern)\b",
    re.IGNORECASE,
)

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


def _ratio_score(items: list[Requirement]) -> float:
    if not items:
        return 0.0
    total = 0.0
    for item in items:
        if item.status == "confirmed":
            total += 1.0
        elif item.status == "unclear":
            total += 0.5
    return total / len(items)


def _score_scope(summary: ProjectSummary, requirements: list[Requirement]) -> float:
    scope_reqs = [r for r in requirements if r.category in {"Scope", "Core Product", "Clarification"}]
    confirmed_any = any(r.status == "confirmed" for r in requirements)
    has_overview = bool(summary.overview and len(summary.overview.strip()) >= 15)
    if not confirmed_any:
        return 0.25 if any(r.status == "unclear" for r in requirements) else 0.0
    if scope_reqs:
        req_score = _ratio_score(scope_reqs)
        return min(1.0, 0.25 * (1.0 if has_overview else 0.0) + 0.75 * req_score)
    if has_overview:
        return 0.75
    return 0.25


def _score_features(requirements: list[Requirement]) -> float:
    feature_reqs = [r for r in requirements if r.category in _FEATURE_CATEGORIES]
    if not feature_reqs:
        if not any(r.status == "confirmed" for r in requirements):
            return 0.0
        return _ratio_score(requirements)
    return _ratio_score(feature_reqs)


def _score_deliverables(deliverables: list[str], requirements: list[Requirement]) -> float:
    if deliverables and any(d.strip() for d in deliverables):
        return 1.0
    if any(r.status == "confirmed" and r.category in _FEATURE_CATEGORIES for r in requirements):
        return 0.5
    return 0.0


def _score_timeline(original_request: str, requirements: list[Requirement]) -> float:
    timeline_reqs = [r for r in requirements if r.category == "Timeline"]
    if timeline_reqs:
        if any(r.status == "confirmed" for r in timeline_reqs) and not any(
            r.status in {"missing", "unclear"} for r in timeline_reqs
        ):
            return 1.0
        if any(r.status in {"confirmed", "unclear"} for r in timeline_reqs):
            return 0.5
        return 0.0

    if _EXPLICIT_DATE_RE.search(original_request):
        return 1.0
    if _VAGUE_TIMELINE_RE.search(original_request):
        return 0.5
    return 0.0


def _responsibilities_applicable(
    original_request: str,
    requirements: list[Requirement],
    responsibilities: Responsibilities,
    deliverables: list[str],
) -> bool:
    return bool(
        responsibilities.client
        or responsibilities.team
        or any(r.category == "Responsibilities" for r in requirements)
        or _COLLABORATION_RE.search(original_request)
        or len(deliverables) >= 3
    )


def _score_responsibilities(responsibilities: Responsibilities) -> float:
    has_client = bool(responsibilities.client)
    has_team = bool(responsibilities.team)
    if has_client and has_team:
        return 1.0
    if has_client or has_team:
        return 0.6
    return 0.0


def _constraints_applicable(
    original_request: str,
    requirements: list[Requirement],
    constraints: list[str],
) -> bool:
    return bool(
        constraints
        or any(r.category in {"Constraints", "Budget", "Compliance", "Infrastructure"} for r in requirements)
        or _CONSTRAINT_RE.search(original_request)
    )


def _score_constraints(requirements: list[Requirement], constraints: list[str]) -> float:
    constraint_reqs = [
        r for r in requirements if r.category in {"Constraints", "Budget", "Compliance", "Infrastructure"}
    ]
    if constraint_reqs:
        base = _ratio_score(constraint_reqs)
        if constraints and base == 0.0:
            return 0.5
        return base
    return 1.0 if constraints else 0.0


def _acceptance_applicable(
    original_request: str,
    requirements: list[Requirement],
) -> bool:
    return bool(
        any(r.category in {"Acceptance Criteria", "Quality Assurance", "Performance", "Design & UX"} for r in requirements)
        or _QUALITY_RE.search(original_request)
    )


def _score_acceptance(requirements: list[Requirement]) -> float:
    qa_reqs = [
        r for r in requirements if r.category in {"Acceptance Criteria", "Quality Assurance", "Performance", "Design & UX"}
    ]
    if not qa_reqs:
        return 0.0
    return _ratio_score(qa_reqs)


def calculate_completeness(
    *,
    original_request: str,
    summary: ProjectSummary,
    requirements: list[Requirement],
    deliverables: list[str],
    responsibilities: Responsibilities,
    constraints: list[str],
    scope_risks: list[ScopeRisk] | None = None,
) -> CompletenessScore:
    """Compute a deterministic, applicable-category completeness score (0–100)."""
    scores: dict[str, float] = {
        "scope": _score_scope(summary, requirements),
        "features": _score_features(requirements),
        "deliverables": _score_deliverables(deliverables, requirements),
        "timeline": _score_timeline(original_request, requirements),
    }
    not_applicable: list[str] = []

    if _responsibilities_applicable(original_request, requirements, responsibilities, deliverables):
        scores["responsibilities"] = _score_responsibilities(responsibilities)
    else:
        not_applicable.append("responsibilities")

    if _constraints_applicable(original_request, requirements, constraints):
        scores["constraints"] = _score_constraints(requirements, constraints)
    else:
        not_applicable.append("constraints")

    if _acceptance_applicable(original_request, requirements):
        scores["acceptance_criteria"] = _score_acceptance(requirements)
    else:
        not_applicable.append("acceptance_criteria")

    weighted_sum = sum(CATEGORY_WEIGHTS[cat] * val for cat, val in scores.items())
    total_weight = sum(CATEGORY_WEIGHTS[cat] for cat in scores)
    score = int(round((weighted_sum / total_weight) * 100)) if total_weight > 0 else 0
    score = max(0, min(100, score))

    has_conflict_risk = any(
        risk.severity == "high"
        and any(
            kw in f"{risk.title} {risk.description}".lower()
            for kw in ("conflict", "contradict", "impossib")
        )
        for risk in (scope_risks or [])
    )
    if has_conflict_risk and score > 44:
        score = 44

    level: CompletenessLevel
    if score >= 75:
        level = "high"
    elif score >= 45:
        level = "medium"
    else:
        level = "low"

    confirmed_count = sum(1 for r in requirements if r.status == "confirmed")
    unclear_count = sum(1 for r in requirements if r.status == "unclear")
    missing_count = sum(1 for r in requirements if r.status == "missing")

    rounded_breakdown = {cat: round(val, 2) for cat, val in scores.items()}
    weak_categories = [cat.replace("_", " ") for cat, val in scores.items() if val < 0.6]

    if has_conflict_risk:
        notes = (
            "Score capped due to conflicting high-severity requirements that must "
            "be resolved before scoping."
        )
    elif not weak_categories:
        notes = (
            f"Evaluated across {len(scores)} applicable categories "
            f"({', '.join(scores.keys())}). All applicable areas are well defined."
        )
    else:
        notes = (
            f"Evaluated across {len(scores)} applicable categories. "
            f"Needs clarification in: {', '.join(weak_categories)}."
        )
    if not_applicable:
        notes += f" Not required for this request: {', '.join(c.replace('_', ' ') for c in not_applicable)}."

    return CompletenessScore(
        score=score,
        level=level,
        confirmed_count=confirmed_count,
        unclear_count=unclear_count,
        missing_count=missing_count,
        notes=notes,
        breakdown=rounded_breakdown,
        not_applicable_categories=not_applicable,
    )
