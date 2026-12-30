from app.schemas.analysis import (
    ProjectSummary,
    Requirement,
    Responsibilities,
    VagueTerm,
)
from app.verification import (
    analyze_scope_risks,
    calculate_completeness,
    validate_requirement_record,
    validate_requirements,
    verify_and_normalize_requirements,
    verify_evidence,
    verify_vague_terms,
)


# ---------------------------------------------------------------------------
# Evidence validation tests
# ---------------------------------------------------------------------------


def test_valid_evidence_preserves_original_casing() -> None:
    original = "We need Stripe Checkout and PDF Invoice downloads."
    res = verify_evidence(
        status="confirmed",
        evidence="stripe checkout",
        reason="Explicitly stated.",
        original_request=original,
    )
    assert res.is_valid is True
    assert res.matched_quote == "Stripe Checkout"
    assert res.issue is None


def test_invalid_evidence_is_rejected_and_never_replaced() -> None:
    original = "Build a simple portfolio website."
    res = verify_evidence(
        status="confirmed",
        evidence="integrate SAP ERP system",
        reason="Assumed by model.",
        original_request=original,
    )
    assert res.is_valid is False
    assert res.matched_quote is None
    assert res.issue is not None


def test_missing_evidence_rules() -> None:
    original = "Build an online store with payment functionality."

    # Confirmed without evidence is invalid.
    missing_for_confirmed = verify_evidence(
        status="confirmed",
        evidence=None,
        reason="Stated in brief.",
        original_request=original,
    )
    assert missing_for_confirmed.is_valid is False
    assert missing_for_confirmed.matched_quote is None

    # Unclear with whitespace-only evidence is invalid.
    missing_for_unclear = verify_evidence(
        status="unclear",
        evidence="   ",
        reason="Needs clarification.",
        original_request=original,
    )
    assert missing_for_unclear.is_valid is False

    # Missing with null evidence and clear reason is valid.
    valid_missing = verify_evidence(
        status="missing",
        evidence=None,
        reason="Payment provider (e.g., Stripe or PayPal) is not specified.",
        original_request=original,
    )
    assert valid_missing.is_valid is True
    assert valid_missing.matched_quote is None

    # Missing with non-null evidence is flagged and cleared.
    invalid_missing = verify_evidence(
        status="missing",
        evidence="payment functionality",
        reason="Payment provider is missing.",
        original_request=original,
    )
    assert invalid_missing.is_valid is False
    assert invalid_missing.matched_quote is None


def test_whitespace_normalization_matches_while_retaining_original_text() -> None:
    original = "Customers must be able to\n  download   PDF\tinvoices\nfrom last year."
    res = verify_evidence(
        status="confirmed",
        evidence="download PDF invoices from last year",
        reason="Explicitly stated.",
        original_request=original,
    )
    assert res.is_valid is True
    # Preserves original newlines/tabs/spacing from the request.
    assert res.matched_quote == "download   PDF\tinvoices\nfrom last year"
    assert res.matched_quote in original


def test_verify_vague_terms_drops_unmatched_terms() -> None:
    original = "Build a modern booking site ASAP."
    terms = [
        VagueTerm(
            term="modern",
            excerpt="Build a modern booking site ASAP.",
            issue="Subjective aesthetic.",
            suggestion="Share references.",
        ),
        VagueTerm(
            term="hyper-scalable",
            excerpt="hyper-scalable architecture",
            issue="Invented term.",
            suggestion="N/A",
        ),
    ]
    verified = verify_vague_terms(terms, original)
    assert len(verified) == 1
    assert verified[0].term == "modern"
    assert verified[0].excerpt in original


# ---------------------------------------------------------------------------
# Requirement validation tests
# ---------------------------------------------------------------------------


def test_duplicate_ids_detected_and_normalized() -> None:
    original = "Build a website with login and payment functionality."
    reqs = [
        Requirement(
            id="req-001",
            text="Login",
            category="Authentication",
            status="confirmed",
            evidence="login",
            reason="Explicitly requested.",
        ),
        Requirement(
            id="req-001",
            text="Payment functionality",
            category="Payments",
            status="confirmed",
            evidence="payment functionality",
            reason="Explicitly requested.",
        ),
    ]
    report = validate_requirements(reqs, original)
    assert any(issue.code == "duplicate_id" for issue in report.issues)

    normalized, _ = verify_and_normalize_requirements(reqs, original)
    ids = [r.id for r in normalized]
    assert len(ids) == len(set(ids)) == 2


def test_invalid_status_and_category_and_missing_fields_detected() -> None:
    original = "Build an e-commerce store."
    bad_record = {
        "id": "req-001",
        "text": "",
        "category": "Random Made-Up Category",
        "status": "approved",
        "evidence": "e-commerce store",
        "reason": "Test record.",
    }
    issues = validate_requirement_record(bad_record, original)
    codes = {i.code for i in issues}
    assert "missing_required_field" in codes
    assert "invalid_status" in codes
    assert "invalid_category" in codes


def test_unverified_confirmed_requirement_downgraded_to_unclear() -> None:
    original = "Build a booking website."
    reqs = [
        Requirement(
            id="req-001",
            text="Multi-tenant Kubernetes deployment",
            category="Infrastructure",
            status="confirmed",
            evidence="Kubernetes cluster",
            reason="Assumed architecture.",
        ),
        Requirement(
            id="req-002",
            text="Booking website",
            category="Core Product",
            status="confirmed",
            evidence="booking website",
            reason="Explicitly requested.",
        ),
    ]
    normalized, report = verify_and_normalize_requirements(reqs, original)
    assert not report.is_valid
    assert normalized[0].status == "unclear"
    assert normalized[0].evidence is None
    assert "unverified" in normalized[0].reason.lower()
    assert normalized[1].status == "confirmed"
    assert normalized[1].evidence == "booking website"


# ---------------------------------------------------------------------------
# Completeness calculation tests
# ---------------------------------------------------------------------------


def test_completeness_excludes_non_applicable_categories_for_simple_request() -> None:
    original = "Need a booking site by June 15, 2027."
    summary = ProjectSummary(
        title="Booking Site",
        project_type="Web Application",
        overview="Simple online booking website with explicit launch date.",
        readiness="partially_defined",
    )
    reqs = [
        Requirement(
            id="req-001",
            text="Booking site",
            category="Core Product",
            status="confirmed",
            evidence="booking site",
            reason="Explicitly requested.",
        ),
        Requirement(
            id="req-002",
            text="Launch date June 15, 2027",
            category="Timeline",
            status="confirmed",
            evidence="June 15, 2027",
            reason="Explicit deadline given.",
        ),
    ]
    score = calculate_completeness(
        original_request=original,
        summary=summary,
        requirements=reqs,
        deliverables=["Booking website"],
        responsibilities=Responsibilities(client=[], team=[]),
        constraints=[],
    )
    assert "responsibilities" in score.not_applicable_categories
    assert "constraints" in score.not_applicable_categories
    assert "acceptance_criteria" in score.not_applicable_categories
    assert score.score >= 90
    assert score.level == "high"
    assert score.confirmed_count == 2
    assert score.missing_count == 0


def test_completeness_is_deterministic_and_scores_vague_request_low() -> None:
    original = "We want a modern fast app ASAP."
    summary = ProjectSummary(
        title="App",
        project_type="Web Application",
        overview="Vague app request without concrete scope or deadline.",
        readiness="needs_clarification",
    )
    reqs = [
        Requirement(
            id="req-001",
            text="App visual style",
            category="Design & UX",
            status="unclear",
            evidence="modern",
            reason="Subjective term.",
        ),
        Requirement(
            id="req-002",
            text="Core features",
            category="Features",
            status="missing",
            evidence=None,
            reason="No features defined.",
        ),
        Requirement(
            id="req-003",
            text="Launch deadline",
            category="Timeline",
            status="unclear",
            evidence="ASAP",
            reason="No concrete date.",
        ),
    ]
    first = calculate_completeness(
        original_request=original,
        summary=summary,
        requirements=reqs,
        deliverables=[],
        responsibilities=Responsibilities(client=[], team=[]),
        constraints=[],
    )
    second = calculate_completeness(
        original_request=original,
        summary=summary,
        requirements=reqs,
        deliverables=[],
        responsibilities=Responsibilities(client=[], team=[]),
        constraints=[],
    )
    assert first.model_dump() == second.model_dump()
    assert first.score < 45
    assert first.level == "low"


# ---------------------------------------------------------------------------
# Scope-risk detection tests
# ---------------------------------------------------------------------------


def test_risk_analyzer_detects_payment_deadline_acceptance_and_responsibilities() -> None:
    original = (
        "Build a modern portal with payment functionality and existing API integration. "
        "We need to launch soon."
    )
    reqs = [
        Requirement(
            id="req-001",
            text="Payment functionality",
            category="Payments",
            status="confirmed",
            evidence="payment functionality",
            reason="Explicitly stated.",
        ),
        Requirement(
            id="req-002",
            text="Modern UI",
            category="Design & UX",
            status="unclear",
            evidence="modern",
            reason="Subjective wording.",
        ),
    ]
    vague = [
        VagueTerm(
            term="modern",
            excerpt=original,
            issue="Subjective.",
            suggestion="Share references.",
        )
    ]
    risks = analyze_scope_risks(
        original_request=original,
        requirements=reqs,
        deliverables=["Portal UI", "Payment integration"],
        responsibilities=Responsibilities(client=[], team=[]),
        vague_terms=vague,
    )
    titles = [r.title.lower() for r in risks]
    assert any("payment" in t and "provider" in t for t in titles)
    assert any("deadline" in t and "date" in t for t in titles)
    assert any("acceptance criteria" in t for t in titles)
    assert any("responsibilities" in t for t in titles)


def test_risk_analyzer_does_not_invent_unrelated_risks() -> None:
    original = (
        "Build a static brochure website with 3 pages. "
        "Launch by June 15, 2027. QA sign-off criteria: Lighthouse >= 90."
    )
    reqs = [
        Requirement(
            id="req-001",
            text="3-page brochure website",
            category="Core Product",
            status="confirmed",
            evidence="static brochure website with 3 pages",
            reason="Explicitly requested.",
        ),
        Requirement(
            id="req-002",
            text="QA sign-off criteria",
            category="Acceptance Criteria",
            status="confirmed",
            evidence="Lighthouse >= 90",
            reason="Explicit acceptance threshold.",
        ),
    ]
    risks = analyze_scope_risks(
        original_request=original,
        requirements=reqs,
        deliverables=["3-page website"],
        responsibilities=Responsibilities(
            client=["Supply copy"],
            team=["Build and deploy"],
        ),
        vague_terms=[],
    )
    assert risks == []


def test_risk_analyzer_detects_conflicting_requirements() -> None:
    original = (
        "Build a static website with no backend and no database, "
        "plus real-time multiplayer chat and recurring subscription billing."
    )
    risks = analyze_scope_risks(
        original_request=original,
        requirements=[],
        deliverables=[],
        responsibilities=Responsibilities(client=[], team=[]),
        vague_terms=[],
    )
    assert any("conflicting" in r.title.lower() for r in risks)
    assert any("payment" in r.title.lower() for r in risks)
