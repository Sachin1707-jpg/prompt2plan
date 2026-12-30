from dataclasses import dataclass, field
import logging
from typing import Any

from app.schemas.analysis import Requirement, RequirementStatus
from app.verification.evidence_validator import verify_evidence

logger = logging.getLogger(__name__)

ALLOWED_STATUSES: frozenset[str] = frozenset({"confirmed", "unclear", "missing"})

ALLOWED_CATEGORIES: frozenset[str] = frozenset(
    {
        "Core Product",
        "Features",
        "Scope",
        "Payments",
        "Authentication",
        "Authorization",
        "Security",
        "Users & Roles",
        "Data",
        "Integrations",
        "API",
        "Notifications",
        "Reporting & Exports",
        "Documents",
        "Design & UX",
        "Platform",
        "Infrastructure",
        "Performance",
        "Compliance",
        "Timeline",
        "Budget",
        "Deliverables",
        "Responsibilities",
        "Constraints",
        "Acceptance Criteria",
        "Quality Assurance",
        "Administration",
        "Discovery",
        "Clarification",
        "General",
    }
)

_CATEGORY_ALIASES: dict[str, str] = {
    "core": "Core Product",
    "core feature": "Features",
    "core functionality": "Core Product",
    "feature/functionality": "Features",
    "functionality": "Features",
    "feature": "Features",
    "commerce": "Features",
    "inventory": "Features",
    "scheduling": "Features",
    "localization": "Features",
    "pages": "Scope",
    "content": "Scope",
    "content management": "Administration",
    "operations": "Administration",
    "admin": "Administration",
    "platform & scope": "Scope",
    "product scope": "Scope",
    "project scope": "Scope",
    "scope & timeline": "Scope",
    "payment": "Payments",
    "billing": "Payments",
    "monetization": "Payments",
    "payments & billing": "Payments",
    "auth": "Authentication",
    "authentication & authorization": "Authentication",
    "roles": "Users & Roles",
    "users": "Users & Roles",
    "data management": "Data",
    "integration": "Integrations",
    "marketing & analytics": "Reporting & Exports",
    "notification": "Notifications",
    "design": "Design & UX",
    "design / ui": "Design & UX",
    "design/branding": "Design & UX",
    "ui": "Design & UX",
    "ui/ux": "Design & UX",
    "ux": "Design & UX",
    "development": "Features",
    "technical": "Infrastructure",
    "technology": "Infrastructure",
    "architecture": "Infrastructure",
    "hosting": "Infrastructure",
    "deployment": "Infrastructure",
    "security/compliance": "Compliance",
    "qa": "Quality Assurance",
    "quality": "Quality Assurance",
    "testing": "Quality Assurance",
    "schedule": "Timeline",
    "deadline": "Timeline",
    "cost": "Budget",
    "financial": "Budget",
    "delivery": "Deliverables",
    "acceptance": "Acceptance Criteria",
}

_REQUIRED_FIELDS: tuple[str, ...] = ("id", "text", "category", "status", "reason")


@dataclass(frozen=True)
class ValidationIssue:
    """Single validation problem detected on a requirement record."""

    requirement_id: str | None
    field: str
    code: str
    message: str


@dataclass
class ValidationReport:
    """Aggregate report produced by requirement validation."""

    issues: list[ValidationIssue] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        return len(self.issues) == 0


def canonicalize_category(category: str) -> str | None:
    """Return a canonical category name if recognized, else None."""
    cleaned = category.strip()
    if not cleaned:
        return None
    for allowed in ALLOWED_CATEGORIES:
        if allowed.lower() == cleaned.lower():
            return allowed
    return _CATEGORY_ALIASES.get(cleaned.lower())


def validate_requirement_record(
    record: dict[str, Any] | Requirement,
    original_request: str,
) -> list[ValidationIssue]:
    """Validate a single requirement record (dict or Pydantic model) strictly."""
    data = record.model_dump() if isinstance(record, Requirement) else record
    req_id = str(data.get("id")).strip() if data.get("id") is not None else None
    issues: list[ValidationIssue] = []

    for field_name in _REQUIRED_FIELDS:
        value = data.get(field_name)
        if value is None or (isinstance(value, str) and not value.strip()):
            issues.append(
                ValidationIssue(
                    requirement_id=req_id or None,
                    field=field_name,
                    code="missing_required_field",
                    message=f"Required field '{field_name}' is missing or empty.",
                )
            )

    raw_status = data.get("status")
    status_str = str(raw_status).strip() if raw_status is not None else ""
    if status_str not in ALLOWED_STATUSES:
        issues.append(
            ValidationIssue(
                requirement_id=req_id or None,
                field="status",
                code="invalid_status",
                message=f"Invalid requirement status '{status_str}'. Allowed: {sorted(ALLOWED_STATUSES)}.",
            )
        )
    else:
        ev_check = verify_evidence(
            status=status_str,  # type: ignore[arg-type]
            evidence=data.get("evidence"),
            reason=str(data.get("reason") or ""),
            original_request=original_request,
        )
        if not ev_check.is_valid and ev_check.issue:
            issues.append(
                ValidationIssue(
                    requirement_id=req_id or None,
                    field="evidence",
                    code="invalid_evidence",
                    message=ev_check.issue,
                )
            )

    raw_category = data.get("category")
    if isinstance(raw_category, str) and raw_category.strip():
        if canonicalize_category(raw_category) is None:
            issues.append(
                ValidationIssue(
                    requirement_id=req_id or None,
                    field="category",
                    code="invalid_category",
                    message=f"Category '{raw_category}' is not in the allowed Prompt2Plan taxonomy.",
                )
            )

    return issues


def validate_requirements(
    records: list[dict[str, Any] | Requirement],
    original_request: str,
) -> ValidationReport:
    """Validate a list of requirement records without mutating them."""
    report = ValidationReport()
    seen_ids: set[str] = set()

    for record in records:
        data = record.model_dump() if isinstance(record, Requirement) else record
        req_id = str(data.get("id") or "").strip()
        if req_id:
            if req_id in seen_ids:
                report.issues.append(
                    ValidationIssue(
                        requirement_id=req_id,
                        field="id",
                        code="duplicate_id",
                        message=f"Duplicate requirement ID '{req_id}' detected.",
                    )
                )
            seen_ids.add(req_id)
        report.issues.extend(validate_requirement_record(record, original_request))

    return report


def verify_and_normalize_requirements(
    requirements: list[Requirement],
    original_request: str,
) -> tuple[list[Requirement], ValidationReport]:
    """Verify requirements against `original_request` and prevent unverified assumptions.

    Rules enforced at runtime:
    - Duplicate or empty IDs are replaced with unique sequential IDs (`req-001`, ...).
    - Categories are canonicalized; unknown categories are logged and mapped to `"General"`.
    - `missing` requirements always have `evidence=None` and an explanatory reason.
    - `confirmed` requirements whose evidence cannot be matched verbatim are downgraded
      to `unclear` with `evidence=None` so assumptions are never shown as confirmed.
    - `unclear` requirements with invalid quotes have `evidence` cleared (never invented).
    """
    report = validate_requirements(requirements, original_request)
    used_ids: set[str] = set()
    next_seq = 1
    normalized: list[Requirement] = []

    for req in requirements:
        req_id = req.id.strip()
        if not req_id or req_id in used_ids:
            while f"req-{next_seq:03d}" in used_ids:
                next_seq += 1
            req_id = f"req-{next_seq:03d}"
            next_seq += 1
        used_ids.add(req_id)

        canonical_cat = canonicalize_category(req.category)
        if canonical_cat is None:
            logger.warning(
                "Requirement %s had unrecognized category '%s'; normalized to 'General'.",
                req_id,
                req.category,
            )
            canonical_cat = "General"

        reason = req.reason.strip()
        status: RequirementStatus = req.status
        evidence_check = verify_evidence(
            status=status,
            evidence=req.evidence,
            reason=reason,
            original_request=original_request,
        )

        if status == "missing":
            if not reason:
                reason = f"Decision needed for: {req.text.strip() or 'unspecified item'}."
            verified_evidence = None
        elif evidence_check.is_valid:
            verified_evidence = evidence_check.matched_quote
        else:
            verified_evidence = None
            if status == "confirmed":
                # Never present an assumption or unverified claim as confirmed.
                logger.warning(
                    "Downgrading requirement %s from 'confirmed' to 'unclear': %s",
                    req_id,
                    evidence_check.issue,
                )
                status = "unclear"
                suffix = " (Unverified against original request — moved to unclear.)"
                reason = f"{reason}{suffix}" if reason else "Could not verify verbatim support in the original request."
            else:
                logger.warning(
                    "Cleared unverified evidence for unclear requirement %s.",
                    req_id,
                )

        normalized.append(
            Requirement(
                id=req_id,
                text=req.text.strip(),
                category=canonical_cat,
                status=status,
                evidence=verified_evidence,
                reason=reason,
            )
        )

    return normalized, report
