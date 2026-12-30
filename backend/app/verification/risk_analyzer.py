import re

from app.schemas.analysis import (
    Requirement,
    Responsibilities,
    ScopeRisk,
    VagueTerm,
)

_PAYMENT_MENTION_RE = re.compile(
    r"\b(?:payment|payments|checkout|billing|subscription|subscriptions|pay\s+online)\b",
    re.IGNORECASE,
)
_PAYMENT_PROVIDER_RE = re.compile(
    r"\b(?:stripe|paypal|razorpay|square|adyen|braintree|shopify\s+payments)\b",
    re.IGNORECASE,
)

_AUTH_MENTION_RE = re.compile(
    r"\b(?:login|log\s+in|sign\s+in|sign\s+up|signup|authentication|sso)\b",
    re.IGNORECASE,
)
_AUTH_DETAIL_RE = re.compile(
    r"\b(?:oauth|google\s+login|apple\s+sign|saml|oidc|email/password|email\s+and\s+password|mfa|2fa|auth0|clerk|okta)\b",
    re.IGNORECASE,
)

_DEADLINE_MENTION_RE = re.compile(
    r"\b(?:deadline|launch|launching|go\s+live|asap|soon|before\s+q[1-4]|sometime\s+before|trade\s+show)\b",
    re.IGNORECASE,
)
_EXPLICIT_DATE_RE = re.compile(
    r"\b(?:\d{4}-\d{2}-\d{2}"
    r"|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d{1,2}(?:,\s*\d{4})?"
    r"|(?:in|within|by)\s+\d+\s+(?:days?|weeks?|months?)"
    r"|q[1-4]\s+\d{4})\b",
    re.IGNORECASE,
)

_STATIC_NO_BACKEND_RE = re.compile(
    r"\b(?:no\s+backend|no\s+database|static\s+(?:website|site))\b",
    re.IGNORECASE,
)
_DYNAMIC_ENTERPRISE_RE = re.compile(
    r"\b(?:real-?time|multiplayer|chat|subscription\s+billing|recurring\s+(?:billing|payments)|sso|hipaa|patient\s+records|audit\s+log)\b",
    re.IGNORECASE,
)

_ACCEPTANCE_SIGNAL_RE = re.compile(
    r"\b(?:acceptance\s+criteria|qa\s+sign-?off|unit\s+test|e2e|wcag|lcp\s*<|sla|benchmark|metric)\b",
    re.IGNORECASE,
)

_EXTERNAL_DEPENDENCY_RE = re.compile(
    r"\b(?:api|backend|csv|photos|brand\s+guide|assets|staging|credentials|docs)\b",
    re.IGNORECASE,
)


def _normalize_key(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def _detect_grounded_risks(
    *,
    original_request: str,
    requirements: list[Requirement],
    deliverables: list[str],
    responsibilities: Responsibilities,
    vague_terms: list[VagueTerm],
) -> list[ScopeRisk]:
    """Identify deterministic scope risks strictly grounded in the submitted request."""
    detected: list[ScopeRisk] = []

    # 1. Payment requested without provider specification.
    if _PAYMENT_MENTION_RE.search(original_request) and not _PAYMENT_PROVIDER_RE.search(
        original_request
    ):
        detected.append(
            ScopeRisk(
                id="risk-tmp",
                title="Payment requested without provider specification",
                category="Payments",
                severity="high",
                description=(
                    "The request asks for payment functionality, but no payment provider "
                    "(e.g., Stripe, PayPal, Razorpay) is specified."
                ),
                mitigation=(
                    "Confirm the payment provider, supported currencies, and refund rules "
                    "before finalizing estimates."
                ),
            )
        )

    # 2. Deadline mentioned without a precise calendar date or timeframe.
    if _DEADLINE_MENTION_RE.search(original_request) and not _EXPLICIT_DATE_RE.search(
        original_request
    ):
        detected.append(
            ScopeRisk(
                id="risk-tmp",
                title="Deadline mentioned without a precise date",
                category="Timeline",
                severity="high",
                description=(
                    "The request references launch urgency or a general target period "
                    "without providing a concrete calendar date or duration."
                ),
                mitigation=(
                    "Agree on an exact launch date, QA window, and feature-freeze milestone."
                ),
            )
        )

    # 3. Authentication requested without method or role definition.
    if _AUTH_MENTION_RE.search(original_request) and not _AUTH_DETAIL_RE.search(
        original_request
    ):
        detected.append(
            ScopeRisk(
                id="risk-tmp",
                title="Authentication requested without method specification",
                category="Authentication",
                severity="medium",
                description=(
                    "Login or authentication is requested without specifying the method "
                    "(email/password, OAuth, SSO) or user role rules."
                ),
                mitigation="Document supported login methods and role permissions before kickoff.",
            )
        )

    # 4. Deliverables without acceptance criteria.
    has_confirmed_acceptance = any(
        r.status == "confirmed"
        and r.category in {"Acceptance Criteria", "Quality Assurance", "Performance"}
        for r in requirements
    )
    if (
        deliverables
        and not has_confirmed_acceptance
        and not _ACCEPTANCE_SIGNAL_RE.search(original_request)
        and (vague_terms or any(r.status == "unclear" for r in requirements))
    ):
        detected.append(
            ScopeRisk(
                id="risk-tmp",
                title="Deliverables without acceptance criteria",
                category="Acceptance Criteria",
                severity="medium",
                description=(
                    "Deliverables are outlined alongside subjective or unclear wording, "
                    "with no measurable acceptance criteria defined."
                ),
                mitigation=(
                    "Define testable sign-off criteria for each deliverable before starting build work."
                ),
            )
        )

    # 5. Responsibilities not assigned when collaboration/handoffs are implied.
    has_no_responsibilities = not responsibilities.client and not responsibilities.team
    if has_no_responsibilities and (
        len(deliverables) >= 2 and _EXTERNAL_DEPENDENCY_RE.search(original_request)
    ):
        detected.append(
            ScopeRisk(
                id="risk-tmp",
                title="Responsibilities not assigned",
                category="Responsibilities",
                severity="medium",
                description=(
                    "The project involves multiple deliverables and external inputs/dependencies, "
                    "but client and delivery team responsibilities are not assigned."
                ),
                mitigation=(
                    "Assign clear ownership for assets, API access, reviews, and deployment."
                ),
            )
        )

    # 6. Contradictory static/no-backend vs. dynamic/enterprise requirements.
    if _STATIC_NO_BACKEND_RE.search(original_request) and _DYNAMIC_ENTERPRISE_RE.search(
        original_request
    ):
        detected.append(
            ScopeRisk(
                id="risk-tmp",
                title="Conflicting architectural requirements",
                category="Scope",
                severity="high",
                description=(
                    "The request states no backend/database or static-only constraints alongside "
                    "dynamic server-dependent features."
                ),
                mitigation=(
                    "Resolve the architectural contradiction and align on required backend "
                    "services or reduced v1 scope."
                ),
            )
        )

    return detected


def _is_duplicate_risk(candidate: ScopeRisk, existing: list[ScopeRisk]) -> bool:
    cand_title = _normalize_key(candidate.title)
    cand_cat = _normalize_key(candidate.category)

    for item in existing:
        existing_title = _normalize_key(item.title)
        existing_cat = _normalize_key(item.category)
        existing_text = f"{existing_title} {_normalize_key(item.description)}"
        if cand_title == existing_title:
            return True

        # Semantic dedup for common grounded risks even when AI uses synonyms or alternate categories.
        if "payment" in cand_title and "provider" in cand_title:
            if "payment" in existing_text and any(
                kw in existing_text for kw in ("provider", "gateway", "processor")
            ):
                return True
        if "conflicting architectural" in cand_title:
            if any(
                kw in existing_text
                for kw in ("contradict", "impossib", "no backend", "conflict")
            ):
                return True
        if "deadline" in cand_title and "date" in cand_title:
            if existing_cat == "timeline" or (
                any(kw in existing_title for kw in ("deadline", "timeline"))
                and any(kw in existing_text for kw in ("date", "unrealistic", "unspecified", "missing"))
            ):
                return True
        if cand_cat == existing_cat:
            cand_words = set(cand_title.split())
            existing_words = set(existing_title.split())
            if len(cand_words & existing_words) >= 2:
                return True
    return False


def analyze_scope_risks(
    *,
    original_request: str,
    requirements: list[Requirement],
    deliverables: list[str],
    responsibilities: Responsibilities,
    vague_terms: list[VagueTerm],
    existing_risks: list[ScopeRisk] | None = None,
) -> list[ScopeRisk]:
    """Combine verified AI risks with deterministically detected request-grounded risks."""
    merged: list[ScopeRisk] = list(existing_risks or [])

    grounded = _detect_grounded_risks(
        original_request=original_request,
        requirements=requirements,
        deliverables=deliverables,
        responsibilities=responsibilities,
        vague_terms=vague_terms,
    )

    for risk in grounded:
        if not _is_duplicate_risk(risk, merged):
            merged.append(risk)

    return [
        risk.model_copy(update={"id": f"risk-{idx:03d}"})
        for idx, risk in enumerate(merged, start=1)
    ]
