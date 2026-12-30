from collections import OrderedDict
from datetime import datetime, timezone
import hashlib
import logging
import re
from uuid import UUID

from sqlalchemy import desc, func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import DatabaseUnavailableError, ResourceNotFoundError
from app.database.models import (
    ClarificationAnswer,
    Conversation,
    EmailDraft,
    Message,
    ProjectChecklistItem,
    ProjectDecision,
    ProjectReport,
    User,
)
from app.models.response import AnalyzeResponse
from app.schemas.analysis import Requirement
from app.schemas.report import (
    TBC,
    ChecklistItemResponse,
    ChecklistProgress,
    ChecklistSection,
    ClarificationItemResponse,
    ClientClarificationSection,
    ConversationAnalysisSection,
    DevelopmentRoadmapSection,
    FinalProjectBriefSection,
    ProjectOverviewSection,
    ProjectReportPayload,
    ProjectReportResponse,
    ProjectReportVersionSummary,
    ProjectScopeSection,
    ReportConfirmedItem,
    ReportDecisionItem,
    ReportMissingItem,
    ReportRiskItem,
    ReportUnclearItem,
    ReportWorkItem,
    RequirementBreakdownRow,
    RiskDependencySection,
    RoadmapTask,
    TaskPriority,
)
from app.services.conversation_service import get_owned_conversation

logger = logging.getLogger(__name__)

_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")

_HIGH_PRIORITY_CATEGORIES = frozenset(
    {
        "Core Product",
        "Payments",
        "Authentication",
        "Authorization",
        "Security",
        "Data",
        "Users & Roles",
        "Scope",
    }
)

_TECHNICAL_CATEGORIES = frozenset(
    {
        "Technical",
        "Integrations",
        "API",
        "Platform",
        "Hosting",
        "Infrastructure",
        "Security",
        "Performance",
        "Data",
    }
)

_DESIGN_CATEGORIES = frozenset({"Design & UX", "Design", "Branding", "UI/UX"})
_NON_FUNCTIONAL_CATEGORIES = frozenset(
    {"Performance", "Security", "Reliability", "Accessibility", "Compliance", "Quality Assurance", "Acceptance Criteria"}
)
_BUSINESS_CATEGORIES = frozenset(
    {"Business", "Timeline", "Budget", "Responsibilities", "Constraints", "Scope", "Legal"}
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _slug_key(prefix: str, text: str) -> str:
    norm = _NON_ALNUM_RE.sub("-", text.lower()).strip("-")
    if len(norm) <= 80:
        return f"{prefix}:{norm or 'item'}"
    digest = hashlib.sha1(text.lower().encode("utf-8")).hexdigest()[:10]
    return f"{prefix}:{norm[:68]}-{digest}"


def _priority_for_requirement(req: Requirement) -> TaskPriority:
    if req.category in _HIGH_PRIORITY_CATEGORIES:
        return "high"
    if req.status == "missing":
        return "high"
    if req.status == "unclear":
        return "medium"
    return "medium"


def _map_breakdown_category(raw_category: str) -> str:
    if raw_category in _TECHNICAL_CATEGORIES:
        return f"Technical ({raw_category})"
    if raw_category in _DESIGN_CATEGORIES:
        return f"Design ({raw_category})"
    if raw_category in _NON_FUNCTIONAL_CATEGORIES:
        return f"Non-Functional ({raw_category})"
    if raw_category in _BUSINESS_CATEGORIES:
        return f"Business ({raw_category})"
    return f"Functional ({raw_category})"


def _load_full_conversation(
    db: Session,
    *,
    user: User,
    conversation_id: UUID,
) -> Conversation:
    try:
        stmt = (
            select(Conversation)
            .where(
                Conversation.id == conversation_id,
                Conversation.user_id == user.id,
            )
            .options(
                selectinload(Conversation.messages),
                selectinload(Conversation.email_drafts),
            )
        )
        conversation = db.execute(stmt).scalar_one_or_none()
    except SQLAlchemyError as exc:
        logger.warning("Database error loading conversation for report (%s).", type(exc).__name__)
        raise DatabaseUnavailableError() from exc

    if conversation is None:
        raise ResourceNotFoundError("Conversation not found.")
    return conversation


def _extract_analyses(messages: list[Message]) -> list[tuple[int, Message, AnalyzeResponse]]:
    found: list[tuple[int, Message, AnalyzeResponse]] = []
    for idx, msg in enumerate(messages, start=1):
        if msg.role == "assistant" and isinstance(msg.message_metadata, dict):
            try:
                parsed = AnalyzeResponse.model_validate(msg.message_metadata)
                found.append((idx, msg, parsed))
            except Exception:
                continue
    return found


def _merge_requirements(
    analyses: list[tuple[int, Message, AnalyzeResponse]],
) -> tuple[list[tuple[Requirement, str]], list[tuple[Requirement, str]], list[tuple[Requirement, str]]]:
    """Merge requirements across conversation turns, preserving latest status & earliest evidence."""
    by_key: OrderedDict[str, tuple[Requirement, str]] = OrderedDict()

    for msg_idx, _msg, analysis in analyses:
        source_label = f"Analysis #{msg_idx}"
        for req in analysis.requirements:
            key = _slug_key("req", f"{req.category}:{req.text}")
            if key not in by_key:
                by_key[key] = (req, source_label)
            else:
                prev_req, prev_src = by_key[key]
                # Preserve verified confirmation if a later partial turn re-mentions the topic,
                # otherwise upgrade from missing/unclear to confirmed when newly verified.
                if req.status == "confirmed":
                    by_key[key] = (req, f"Conversation follow-up ({source_label})")
                elif prev_req.status != "confirmed":
                    by_key[key] = (req, f"Updated in {source_label}")
                else:
                    by_key[key] = (prev_req, prev_src)

    confirmed: list[tuple[Requirement, str]] = []
    unclear: list[tuple[Requirement, str]] = []
    missing: list[tuple[Requirement, str]] = []
    for req, src in by_key.values():
        if req.status == "confirmed":
            confirmed.append((req, src))
        elif req.status == "unclear":
            unclear.append((req, src))
        else:
            missing.append((req, src))
    return confirmed, unclear, missing


def _find_matching_question(
    req: Requirement,
    clarifications: list[ClarificationAnswer],
) -> str:
    req_words = {
        w for w in _NON_ALNUM_RE.sub(" ", req.text.lower()).split() if len(w) > 3
    }
    best_q = ""
    best_score = 0
    for c in clarifications:
        if c.status == "answered":
            continue
        score = 0
        if c.category.lower() == req.category.lower():
            score += 2
        q_words = set(_NON_ALNUM_RE.sub(" ", c.question_text.lower()).split())
        score += len(req_words & q_words)
        if score > best_score:
            best_score = score
            best_q = c.question_text
    if best_q:
        return best_q
    return f"Please clarify the expected details for '{req.text}' ({req.category})."


def _sync_clarification_answers(
    db: Session,
    *,
    user: User,
    conversation_id: UUID,
    analyses: list[tuple[int, Message, AnalyzeResponse]],
) -> list[ClarificationAnswer]:
    existing_rows = list(
        db.execute(
            select(ClarificationAnswer)
            .where(
                ClarificationAnswer.conversation_id == conversation_id,
                ClarificationAnswer.user_id == user.id,
            )
            .order_by(ClarificationAnswer.created_at.asc())
        )
        .scalars()
        .all()
    )
    by_qid = {row.question_id: row for row in existing_rows}
    by_text = {_slug_key("q", row.question_text): row for row in existing_rows}

    now = _utcnow()
    for _idx, _msg, analysis in analyses:
        for q in analysis.questions:
            norm_text = _slug_key("q", q.question)
            if q.id in by_qid or norm_text in by_text:
                continue
            row = ClarificationAnswer(
                user_id=user.id,
                conversation_id=conversation_id,
                question_id=q.id,
                question_text=q.question.strip(),
                category=q.category.strip() or "General",
                priority=q.priority,
                status="unanswered",
                answer_text=None,
                source="AI Analysis",
                created_at=now,
                updated_at=now,
            )
            db.add(row)
            existing_rows.append(row)
            by_qid[q.id] = row
            by_text[norm_text] = row

    db.flush()
    return existing_rows


def _sync_decisions(
    db: Session,
    *,
    user: User,
    conversation_id: UUID,
    confirmed: list[tuple[Requirement, str]],
    unclear: list[tuple[Requirement, str]],
    missing: list[tuple[Requirement, str]],
    clarifications: list[ClarificationAnswer],
) -> list[ProjectDecision]:
    existing_rows = list(
        db.execute(
            select(ProjectDecision)
            .where(
                ProjectDecision.conversation_id == conversation_id,
                ProjectDecision.user_id == user.id,
            )
            .order_by(ProjectDecision.created_at.asc())
        )
        .scalars()
        .all()
    )
    by_key = {row.source_key: row for row in existing_rows}
    now = _utcnow()
    stamp = now.isoformat()

    # Confirmed requirements -> confirmed decisions (preserve user edits if already stored)
    for req, src in confirmed:
        key = _slug_key("dec", f"{req.category}:{req.text}")
        if key in by_key:
            continue
        row = ProjectDecision(
            user_id=user.id,
            conversation_id=conversation_id,
            source_key=key,
            topic=req.category,
            statement=req.text,
            status="confirmed",
            evidence=req.evidence,
            decided_by=src,
            history=[
                {
                    "timestamp": stamp,
                    "status": "confirmed",
                    "statement": req.text,
                    "source": src,
                }
            ],
            created_at=now,
            updated_at=now,
        )
        db.add(row)
        existing_rows.append(row)
        by_key[key] = row

    # Unclear & missing items -> unresolved decisions
    for req, src in [*unclear, *missing]:
        key = _slug_key("dec", f"{req.category}:{req.text}")
        if key in by_key:
            continue
        row = ProjectDecision(
            user_id=user.id,
            conversation_id=conversation_id,
            source_key=key,
            topic=req.category,
            statement=f"{req.text} — {req.reason}",
            status="unresolved",
            evidence=req.evidence,
            decided_by=None,
            history=[
                {
                    "timestamp": stamp,
                    "status": "unresolved",
                    "statement": f"{req.text} — {req.reason}",
                    "source": src,
                }
            ],
            created_at=now,
            updated_at=now,
        )
        db.add(row)
        existing_rows.append(row)
        by_key[key] = row

    # Answered clarifications explicitly recorded by the user become confirmed decisions
    for ans in clarifications:
        if ans.status != "answered" or not (ans.answer_text and ans.answer_text.strip()):
            continue
        key = _slug_key("dec-ans", ans.question_id)
        answer_stmt = f"{ans.question_text} -> {ans.answer_text.strip()}"
        if key in by_key:
            row = by_key[key]
            if row.statement != answer_stmt or row.status != "confirmed":
                row.statement = answer_stmt
                row.status = "confirmed"
                row.evidence = ans.answer_text.strip()
                row.decided_by = ans.source or "Client clarification"
                row.history = [
                    *(row.history or []),
                    {
                        "timestamp": stamp,
                        "status": "confirmed",
                        "statement": answer_stmt,
                        "source": ans.source or "Client clarification",
                    },
                ]
                row.updated_at = now
            continue
        row = ProjectDecision(
            user_id=user.id,
            conversation_id=conversation_id,
            source_key=key,
            topic=ans.category,
            statement=answer_stmt,
            status="confirmed",
            evidence=ans.answer_text.strip(),
            decided_by=ans.source or "Client clarification",
            history=[
                {
                    "timestamp": stamp,
                    "status": "confirmed",
                    "statement": answer_stmt,
                    "source": ans.source or "Client clarification",
                }
            ],
            created_at=now,
            updated_at=now,
        )
        db.add(row)
        existing_rows.append(row)
        by_key[key] = row

    db.flush()
    return existing_rows


def _build_roadmap_and_checklist_seeds(
    *,
    latest_analysis: AnalyzeResponse | None,
    confirmed: list[tuple[Requirement, str]],
    unclear: list[tuple[Requirement, str]],
    missing: list[tuple[Requirement, str]],
) -> list[dict]:
    """Derive practical, non-duplicated roadmap/checklist tasks from actual project data."""
    seeds: list[dict] = []
    seen_keys: set[str] = set()

    def _add(
        source_key: str,
        title: str,
        description: str,
        category: str,
        phase: str,
        priority: TaskPriority,
        completion_source: str | None = None,
        status: str = "pending",
    ) -> None:
        if source_key in seen_keys:
            return
        seen_keys.add(source_key)
        seeds.append(
            {
                "source_key": source_key,
                "title": title[:500],
                "description": description,
                "category": category[:100],
                "phase": phase[:120],
                "priority": priority,
                "status": status,
                "completion_source": completion_source,
            }
        )

    # Phase 1: Requirement finalization (from actual unclear/missing items)
    for req, _src in [*unclear, *missing]:
        _add(
            _slug_key("clarify", f"{req.category}:{req.text}"),
            f"Finalize: {req.text}",
            req.reason,
            req.category,
            "Requirement Finalization",
            "high" if req.status == "missing" else "medium",
        )

    # Include checklist items explicitly extracted in the verified analysis
    if latest_analysis is not None:
        for item in latest_analysis.checklist:
            _add(
                _slug_key("chk", f"{item.category}:{item.text}"),
                item.text,
                f"Checklist item from analysis category '{item.category}'.",
                item.category,
                "Requirement Finalization",
                "medium",
                completion_source="Analysis checklist" if item.completed else None,
                status="completed" if item.completed else "pending",
            )

    # Group confirmed requirements into relevant engineering phases only
    has_design = any(r.category in _DESIGN_CATEGORIES for r, _ in confirmed)
    has_data = any(
        r.category in {"Data", "Users & Roles", "Authentication", "Authorization", "Payments"}
        for r, _ in confirmed
    )
    has_integrations = any(
        r.category in {"Integrations", "API", "Payments", "Notifications"}
        for r, _ in confirmed
    )

    if has_design or any(r.category in _DESIGN_CATEGORIES for r, _ in unclear):
        _add(
            "phase:ui-ux-planning",
            "Plan UI/UX layouts and user flows",
            "Translate confirmed design goals and user journeys into wireframes/mockups for client approval.",
            "Design & UX",
            "UI/UX Planning",
            "medium",
        )

    if has_data:
        _add(
            "phase:architecture-db",
            "Design system architecture and database schema",
            "Define entities, permissions, and data contracts covering confirmed features and user roles.",
            "Technical",
            "Architecture and Database Design",
            "high",
        )

    # Core confirmed features -> appropriate development phase
    for req, _src in confirmed:
        if req.category in {"Timeline", "Budget", "Responsibilities", "Constraints", "Legal"}:
            continue
        if req.category in _INTEGRATION_KEYS:
            phase = "Integrations"
        elif req.category in _DESIGN_CATEGORIES:
            phase = "Frontend Development"
        elif req.category in {"Authentication", "Authorization", "Data", "API", "Administration"}:
            phase = "Backend Development"
        else:
            phase = "Frontend Development"
        _add(
            _slug_key("build", f"{req.category}:{req.text}"),
            f"Implement: {req.text}",
            req.reason,
            req.category,
            phase,
            _priority_for_requirement(req),
        )

    if has_integrations:
        _add(
            "phase:integrations-verify",
            "Verify third-party integration configuration",
            "Validate credentials, sandbox testing, and error handling for confirmed external services.",
            "Integrations",
            "Integrations",
            "high",
        )

    if confirmed:
        _add(
            "phase:qa-testing",
            "Testing and quality assurance",
            "Execute functional, edge-case, and acceptance verification against confirmed requirements.",
            "Quality Assurance",
            "Testing and Quality Assurance",
            "high",
        )
        _add(
            "phase:deployment",
            "Production deployment and smoke check",
            "Deploy approved build to the target environment (hosting details To Be Confirmed if unspecified).",
            "Deployment",
            "Deployment",
            "medium",
        )
        _add(
            "phase:handover",
            "Final handover and client sign-off",
            "Deliver documentation, confirm acceptance criteria, and obtain client approval.",
            "Handover",
            "Final Handover",
            "medium",
        )

    return seeds


_INTEGRATION_KEYS = frozenset({"Integrations", "API", "Payments", "Notifications"})


def _sync_checklist_items(
    db: Session,
    *,
    user: User,
    conversation_id: UUID,
    seeds: list[dict],
) -> list[ProjectChecklistItem]:
    existing_rows = list(
        db.execute(
            select(ProjectChecklistItem)
            .where(
                ProjectChecklistItem.conversation_id == conversation_id,
                ProjectChecklistItem.user_id == user.id,
            )
            .order_by(ProjectChecklistItem.sort_order.asc(), ProjectChecklistItem.created_at.asc())
        )
        .scalars()
        .all()
    )
    by_key = {row.source_key: row for row in existing_rows}
    next_order = max((row.sort_order for row in existing_rows), default=-1) + 1
    now = _utcnow()

    for seed in seeds:
        if seed["source_key"] in by_key:
            # Preserve existing user-updated status & edits strictly.
            continue
        row = ProjectChecklistItem(
            user_id=user.id,
            conversation_id=conversation_id,
            source_key=seed["source_key"],
            title=seed["title"],
            description=seed["description"],
            category=seed["category"],
            phase=seed["phase"],
            priority=seed["priority"],
            status=seed["status"],
            completion_source=seed["completion_source"],
            sort_order=next_order,
            created_at=now,
            updated_at=now,
        )
        next_order += 1
        db.add(row)
        existing_rows.append(row)
        by_key[row.source_key] = row

    db.flush()
    existing_rows.sort(key=lambda r: (r.sort_order, r.created_at))
    return existing_rows


def _calculate_progress(items: list[ProjectChecklistItem]) -> ChecklistProgress:
    total = len(items)
    completed = sum(1 for i in items if i.status == "completed")
    in_progress = sum(1 for i in items if i.status == "in_progress")
    pending = sum(1 for i in items if i.status == "pending")
    blocked = sum(1 for i in items if i.status == "blocked")
    pct = round((completed / total) * 100, 1) if total > 0 else 0.0
    return ChecklistProgress(
        total_tasks=total,
        completed_tasks=completed,
        in_progress_tasks=in_progress,
        pending_tasks=pending,
        blocked_tasks=blocked,
        completion_percentage=pct,
    )


def _format_email_summary(drafts: list[EmailDraft]) -> list[str]:
    summary: list[str] = []
    for d in drafts:
        when = (
            f"sent {d.sent_at.strftime('%Y-%m-%d %H:%M UTC')}"
            if d.status == "sent" and d.sent_at
            else f"status: {d.status}"
        )
        summary.append(f"To {d.recipient_email} — \"{d.subject}\" ({when})")
    return summary


def _build_report_payload(
    *,
    conversation: Conversation,
    version: int,
    generated_at: datetime,
    messages: list[Message],
    analyses: list[tuple[int, Message, AnalyzeResponse]],
    confirmed: list[tuple[Requirement, str]],
    unclear: list[tuple[Requirement, str]],
    missing: list[tuple[Requirement, str]],
    checklist_rows: list[ProjectChecklistItem],
    decision_rows: list[ProjectDecision],
    clarification_rows: list[ClarificationAnswer],
    email_drafts: list[EmailDraft],
) -> ProjectReportPayload:
    latest_analysis = analyses[-1][2] if analyses else None
    user_messages = [m for m in messages if m.role == "user"]
    assistant_messages = [m for m in messages if m.role == "assistant"]
    original_request = (
        latest_analysis.original_request
        if latest_analysis is not None
        else (user_messages[0].content if user_messages else "")
    )
    warnings: list[str] = []
    if not messages:
        warnings.append(
            "This conversation has no messages yet. Add a project request and run analysis for a complete report."
        )
    elif latest_analysis is None:
        warnings.append(
            "No verified AI analysis was found in this conversation yet. Sections reflect raw saved messages only."
        )
    if len(messages) > 20:
        warnings.append(
            f"Long conversation ({len(messages)} messages): highlights summarize the first, latest, and key analysis turns."
        )

    # Conversation highlights (safe summary for short and long conversations)
    highlights: list[str] = []
    if user_messages:
        first_snip = " ".join(user_messages[0].content.split())
        highlights.append(
            f"Initial request: {first_snip[:220]}{'...' if len(first_snip) > 220 else ''}"
        )
    if len(user_messages) > 1:
        highlights.append(
            f"{len(user_messages) - 1} follow-up client message(s) recorded."
        )
    if len(analyses) > 1:
        highlights.append(
            f"Analysis refreshed {len(analyses)} times across the conversation."
        )
    if any(c.status == "answered" for c in clarification_rows):
        answered_count = sum(1 for c in clarification_rows if c.status == "answered")
        highlights.append(
            f"{answered_count} clarification question(s) have saved client answers."
        )

    # Section 2: Conversation Analysis
    confirmed_items = [
        ReportConfirmedItem(
            id=req.id,
            title=req.text,
            category=req.category,
            evidence=req.evidence,
            source=src,
            description=req.reason,
        )
        for req, src in confirmed
    ]
    unclear_items = [
        ReportUnclearItem(
            id=req.id,
            title=req.text,
            category=req.category,
            what_is_unclear=req.reason,
            evidence=req.evidence,
            resolution_question=_find_matching_question(req, clarification_rows),
        )
        for req, _src in unclear
    ]
    missing_items = [
        ReportMissingItem(
            id=req.id,
            topic=req.text,
            category=req.category,
            reason=req.reason,
            priority="high" if req.category in _HIGH_PRIORITY_CATEGORIES else "medium",
        )
        for req, _src in missing
    ]

    completed_work = [
        ReportWorkItem(
            id=str(item.id),
            title=item.title,
            category=item.category,
            status=item.status,
            source=item.completion_source or "Marked complete in checklist",
        )
        for item in checklist_rows
        if item.status == "completed"
    ]
    pending_work = [
        ReportWorkItem(
            id=str(item.id),
            title=item.title,
            category=item.category,
            status=item.status,
            source=item.phase,
        )
        for item in checklist_rows
        if item.status != "completed"
    ]

    def _to_decision(row: ProjectDecision) -> ReportDecisionItem:
        return ReportDecisionItem(
            id=row.id,
            source_key=row.source_key,
            topic=row.topic,
            statement=row.statement,
            status=row.status,  # type: ignore[arg-type]
            evidence=row.evidence,
            decided_by=row.decided_by,
            history=list(row.history or []),
            updated_at=row.updated_at,
        )

    confirmed_decisions = [_to_decision(d) for d in decision_rows if d.status == "confirmed"]
    unresolved_decisions = [_to_decision(d) for d in decision_rows if d.status == "unresolved"]

    conv_analysis = ConversationAnalysisSection(
        total_messages=len(messages),
        user_messages=len(user_messages),
        assistant_messages=len(assistant_messages),
        original_request=original_request or TBC,
        conversation_highlights=highlights,
        confirmed_requirements=confirmed_items,
        unclear_requirements=unclear_items,
        missing_information=missing_items,
        completed_work=completed_work,
        pending_work=pending_work,
        confirmed_decisions=confirmed_decisions,
        unresolved_decisions=unresolved_decisions,
    )

    # Section 3: Complete Project Overview (never turn assumptions into confirmed facts)
    project_name = (
        latest_analysis.summary.title.strip()
        if latest_analysis and latest_analysis.summary.title.strip()
        else conversation.title
    )
    project_type = (
        latest_analysis.summary.project_type.strip()
        if latest_analysis and latest_analysis.summary.project_type.strip()
        else TBC
    )
    description = (
        latest_analysis.summary.overview.strip()
        if latest_analysis and latest_analysis.summary.overview.strip()
        else (original_request[:500] if original_request else TBC)
    )
    modules_ordered = list(
        OrderedDict.fromkeys(
            req.category
            for req, _ in confirmed
            if req.category not in {"Timeline", "Budget", "Responsibilities", "Constraints", "Legal"}
        )
    )
    role_items = [
        req.text for req, _ in confirmed if req.category in {"Users & Roles", "Authentication", "Authorization", "Administration"}
    ]
    tech_items = [req.text for req, _ in confirmed if req.category in _TECHNICAL_CATEGORIES]
    deliverables = (
        [d.strip() for d in latest_analysis.deliverables if d and d.strip()]
        if latest_analysis
        else []
    )
    constraints = (
        [c.strip() for c in latest_analysis.constraints if c and c.strip()]
        if latest_analysis
        else []
    )
    dependencies = [
        f"Resolution of {req.text} ({req.category})"
        for req, _ in missing
    ]
    if any(c.status == "unanswered" for c in clarification_rows):
        dependencies.append("Client answers to open clarification questions.")
    assumptions = [
        "No unstated third-party vendor, budget, hosting platform, or launch date is assumed.",
        "Any item labelled 'To Be Confirmed' requires explicit client sign-off before execution.",
    ]
    if latest_analysis and latest_analysis.vague_terms:
        assumptions.append(
            f"{len(latest_analysis.vague_terms)} subjective term(s) were flagged for clarification rather than assumed."
        )

    out_of_scope = [
        c for c in constraints if any(tok in c.lower() for tok in ("out of scope", "exclude", "not include", "phase 2"))
    ]

    overview = ProjectOverviewSection(
        project_name=project_name,
        project_type=project_type,
        description=description,
        problem_statement=(
            f"Client requested: {original_request[:320]}"
            if original_request
            else TBC
        ),
        objectives=[req.text for req, _ in confirmed[:8]] or [TBC],
        target_users=role_items or [TBC],
        main_functionalities=[req.text for req, _ in confirmed] or [TBC],
        user_roles=role_items or [TBC],
        project_modules=modules_ordered or [TBC],
        expected_deliverables=deliverables or [TBC],
        technical_requirements=tech_items or [TBC],
        constraints=constraints or [TBC],
        dependencies=dependencies or [TBC],
        assumptions=assumptions,
        out_of_scope_items=out_of_scope or [TBC],
    )

    # Section 4: Requirement Breakdown Table
    breakdown_rows: list[RequirementBreakdownRow] = []
    for req, _src in [*confirmed, *unclear, *missing]:
        clarification_text = (
            "None — confirmed"
            if req.status == "confirmed"
            else (
                _find_matching_question(req, clarification_rows)
                if req.status == "unclear"
                else req.reason
            )
        )
        breakdown_rows.append(
            RequirementBreakdownRow(
                id=req.id,
                name=req.text,
                description=req.reason,
                category=_map_breakdown_category(req.category),
                priority=_priority_for_requirement(req),
                status=req.status,
                evidence=req.evidence if req.evidence else ("No direct quote (missing)" if req.status == "missing" else "No verbatim quote"),
                remaining_clarification=clarification_text,
            )
        )

    # Section 5: Project Scope
    confirmed_scope = [req.text for req, _ in confirmed]
    proposed_scope = [f"{req.text} (pending clarification)" for req, _ in unclear]
    scope = ProjectScopeSection(
        must_be_built=confirmed_scope or [TBC],
        explicitly_included=confirmed_scope or [TBC],
        explicitly_excluded=out_of_scope or [TBC],
        needs_client_approval=[req.text for req, _ in unclear] or ["None currently flagged"],
        not_yet_decided=[req.text for req, _ in missing] or ["None currently flagged"],
        confirmed_scope=confirmed_scope or [TBC],
        proposed_scope=proposed_scope or ["None"],
    )

    # Section 6: Development Roadmap (derived strictly from checklist items — no invented dates!)
    phases_ordered = list(OrderedDict.fromkeys(item.phase for item in checklist_rows))
    roadmap_tasks: list[RoadmapTask] = []
    for idx, item in enumerate(checklist_rows, start=1):
        deps: list[str] = []
        if item.phase != "Requirement Finalization" and "Requirement Finalization" in phases_ordered:
            deps.append("Finalize open requirements")
        if item.phase == "Testing and Quality Assurance":
            deps.append("Complete core development tasks")
        if item.phase == "Deployment":
            deps.append("Pass QA verification")
        if item.phase == "Final Handover":
            deps.append("Deployment complete")

        roadmap_tasks.append(
            RoadmapTask(
                task_id=f"T-{idx:03d}",
                phase=item.phase,
                name=item.title,
                description=item.description or item.title,
                priority=item.priority,  # type: ignore[arg-type]
                dependencies=deps or ["None"],
                status=item.status,  # type: ignore[arg-type]
                timeline=TBC,
                expected_output=f"Verified output for '{item.title}'.",
                completion_criteria=(
                    "Client confirmation or documented verification recorded."
                    if item.phase == "Requirement Finalization"
                    else "Implemented, verified, and reviewed against confirmed requirements."
                ),
            )
        )

    confirmed_timeline = [req.text for req, _ in confirmed if req.category == "Timeline"]
    timeline_label = "; ".join(confirmed_timeline) if confirmed_timeline else TBC
    roadmap = DevelopmentRoadmapSection(
        timeline_status=timeline_label,
        phases=phases_ordered or ["Requirement Finalization"],
        tasks=roadmap_tasks,
    )

    # Section 7: Interactive Checklist with real DB status progress
    checklist_responses = [
        ChecklistItemResponse.model_validate(item) for item in checklist_rows
    ]
    checklist_section = ChecklistSection(
        progress=_calculate_progress(checklist_rows),
        items=checklist_responses,
    )

    # Section 8: Client Clarification Section (answered questions excluded from unanswered!)
    clar_responses = [ClarificationItemResponse.model_validate(c) for c in clarification_rows]
    clarification_section = ClientClarificationSection(
        answered=[c for c in clar_responses if c.status == "answered"],
        unanswered=[c for c in clar_responses if c.status == "unanswered"],
        needs_more_info=[c for c in clar_responses if c.status == "needs_more_info"],
        pending_approval=[c for c in clar_responses if c.status == "pending_approval"],
        email_communications_summary=_format_email_summary(email_drafts),
    )

    # Section 9: Risk and Dependency Analysis (identified vs possible)
    identified_risks: list[ReportRiskItem] = []
    possible_risks: list[ReportRiskItem] = []
    if latest_analysis:
        for r in latest_analysis.scope_risks:
            identified_risks.append(
                ReportRiskItem(
                    id=r.id,
                    risk_type="identified",
                    description=r.title,
                    why_it_matters=r.description,
                    potential_impact=f"Category: {r.category} — may affect scope, effort, or delivery readiness.",
                    priority=r.severity,
                    suggested_mitigation=r.mitigation,
                )
            )
        for idx, vt in enumerate(latest_analysis.vague_terms, start=1):
            possible_risks.append(
                ReportRiskItem(
                    id=f"prisk-{idx:03d}",
                    risk_type="possible",
                    description=f"Ambiguous term '{vt.term}' may cause mismatched expectations.",
                    why_it_matters=vt.issue,
                    potential_impact="Possible rework during review if expectations differ.",
                    priority="medium",
                    suggested_mitigation=vt.suggestion,
                )
            )

    if any(i.status == "blocked" for i in checklist_rows):
        blocked_titles = [i.title for i in checklist_rows if i.status == "blocked"]
        identified_risks.append(
            ReportRiskItem(
                id="risk-blocked-tasks",
                risk_type="identified",
                description=f"{len(blocked_titles)} checklist task(s) are currently marked Blocked.",
                why_it_matters="Blocked tasks halt dependent development phases.",
                potential_impact="Delays until blockers are cleared: " + "; ".join(blocked_titles[:3]),
                priority="high",
                suggested_mitigation="Escalate blockers to the client or responsible owner.",
            )
        )

    risks_section = RiskDependencySection(
        identified_risks=identified_risks,
        possible_risks=possible_risks,
        dependencies=dependencies or [TBC],
    )

    # Section 10: Consolidated Final Project Brief
    brief = latest_analysis.generated_brief if latest_analysis else None
    acc_criteria = (
        brief.acceptance_criteria
        if brief and brief.acceptance_criteria
        else [TBC]
    )
    resp_client = (
        brief.responsibilities.client
        if brief and brief.responsibilities.client
        else [TBC]
    )
    resp_team = (
        brief.responsibilities.team
        if brief and brief.responsibilities.team
        else [TBC]
    )
    final_brief = FinalProjectBriefSection(
        project_overview=description,
        objectives=[req.text for req, _ in confirmed[:6]] or [TBC],
        confirmed_scope=confirmed_scope or [TBC],
        features=brief.features if brief and brief.features else (confirmed_scope or [TBC]),
        modules=modules_ordered or [TBC],
        deliverables=deliverables or [TBC],
        technical_requirements=tech_items or [TBC],
        constraints=constraints or [TBC],
        acceptance_criteria=acc_criteria,
        unresolved_decisions=[d.statement for d in unresolved_decisions] or ["None currently unresolved"],
        timeline=timeline_label,
        responsibilities_client=resp_client,
        responsibilities_team=resp_team,
    )

    # Next actions derived strictly from open items
    next_actions: list[str] = []
    if clarification_section.unanswered:
        next_actions.append(
            f"Collect answers for {len(clarification_section.unanswered)} unanswered clarification question(s)."
        )
    if clarification_section.needs_more_info:
        next_actions.append(
            f"Follow up on {len(clarification_section.needs_more_info)} question(s) needing more information."
        )
    if unresolved_decisions:
        next_actions.append(
            f"Resolve {len(unresolved_decisions)} open project decision(s) before locking final scope."
        )
    if any(i.status == "blocked" for i in checklist_rows):
        next_actions.append("Unblock checklist tasks currently marked Blocked.")
    if not next_actions:
        next_actions.append("Review confirmed brief with the client and obtain final kickoff sign-off.")

    return ProjectReportPayload(
        project_name=project_name,
        generated_at=generated_at,
        version=version,
        readiness=(
            latest_analysis.summary.readiness.replace("_", " ").title()
            if latest_analysis
            else TBC
        ),
        completeness_score=(
            latest_analysis.completeness.score if latest_analysis else None
        ),
        completeness_notes=(
            latest_analysis.completeness.notes if latest_analysis else None
        ),
        conversation_analysis=conv_analysis,
        project_overview=overview,
        requirements_breakdown=breakdown_rows,
        project_scope=scope,
        development_roadmap=roadmap,
        checklist=checklist_section,
        client_clarification=clarification_section,
        risks_and_dependencies=risks_section,
        final_project_brief=final_brief,
        next_actions=next_actions,
        data_warnings=warnings,
    )


def _refresh_live_sections(
    db: Session,
    *,
    user: User,
    report_row: ProjectReport,
) -> ProjectReportResponse:
    """Attach live checklist, decision, and clarification statuses when reading a report."""
    payload = ProjectReportPayload.model_validate(report_row.report_data)
    checklist_rows = list(
        db.execute(
            select(ProjectChecklistItem)
            .where(
                ProjectChecklistItem.conversation_id == report_row.conversation_id,
                ProjectChecklistItem.user_id == user.id,
            )
            .order_by(ProjectChecklistItem.sort_order.asc(), ProjectChecklistItem.created_at.asc())
        )
        .scalars()
        .all()
    )
    decision_rows = list(
        db.execute(
            select(ProjectDecision)
            .where(
                ProjectDecision.conversation_id == report_row.conversation_id,
                ProjectDecision.user_id == user.id,
            )
            .order_by(ProjectDecision.created_at.asc())
        )
        .scalars()
        .all()
    )
    clarification_rows = list(
        db.execute(
            select(ClarificationAnswer)
            .where(
                ClarificationAnswer.conversation_id == report_row.conversation_id,
                ClarificationAnswer.user_id == user.id,
            )
            .order_by(ClarificationAnswer.created_at.asc())
        )
        .scalars()
        .all()
    )

    if checklist_rows:
        payload.checklist = ChecklistSection(
            progress=_calculate_progress(checklist_rows),
            items=[ChecklistItemResponse.model_validate(i) for i in checklist_rows],
        )
        status_by_title = {i.title: i.status for i in checklist_rows}
        for task in payload.development_roadmap.tasks:
            if task.name in status_by_title:
                task.status = status_by_title[task.name]  # type: ignore[assignment]
        payload.conversation_analysis.completed_work = [
            ReportWorkItem(
                id=str(i.id),
                title=i.title,
                category=i.category,
                status=i.status,
                source=i.completion_source or "Marked complete in checklist",
            )
            for i in checklist_rows
            if i.status == "completed"
        ]
        payload.conversation_analysis.pending_work = [
            ReportWorkItem(
                id=str(i.id),
                title=i.title,
                category=i.category,
                status=i.status,
                source=i.phase,
            )
            for i in checklist_rows
            if i.status != "completed"
        ]

    if decision_rows:
        def _to_dec(row: ProjectDecision) -> ReportDecisionItem:
            return ReportDecisionItem(
                id=row.id,
                source_key=row.source_key,
                topic=row.topic,
                statement=row.statement,
                status=row.status,  # type: ignore[arg-type]
                evidence=row.evidence,
                decided_by=row.decided_by,
                history=list(row.history or []),
                updated_at=row.updated_at,
            )

        payload.conversation_analysis.confirmed_decisions = [
            _to_dec(d) for d in decision_rows if d.status == "confirmed"
        ]
        payload.conversation_analysis.unresolved_decisions = [
            _to_dec(d) for d in decision_rows if d.status == "unresolved"
        ]

    if clarification_rows:
        clar_resp = [ClarificationItemResponse.model_validate(c) for c in clarification_rows]
        payload.client_clarification.answered = [c for c in clar_resp if c.status == "answered"]
        payload.client_clarification.unanswered = [c for c in clar_resp if c.status == "unanswered"]
        payload.client_clarification.needs_more_info = [
            c for c in clar_resp if c.status == "needs_more_info"
        ]
        payload.client_clarification.pending_approval = [
            c for c in clar_resp if c.status == "pending_approval"
        ]

    return ProjectReportResponse(
        id=report_row.id,
        conversation_id=report_row.conversation_id,
        version=report_row.version,
        title=report_row.title,
        source_message_count=report_row.source_message_count,
        created_at=report_row.created_at,
        updated_at=report_row.updated_at,
        report=payload,
    )


def generate_project_report(
    db: Session,
    *,
    user: User,
    conversation_id: UUID,
) -> ProjectReportResponse:
    """Generate and persist a new versioned project report from actual saved data."""
    conversation = _load_full_conversation(db, user=user, conversation_id=conversation_id)
    messages = list(conversation.messages or [])
    email_drafts = list(conversation.email_drafts or [])
    analyses = _extract_analyses(messages)
    latest_analysis = analyses[-1][2] if analyses else None

    confirmed, unclear, missing = _merge_requirements(analyses)

    try:
        clarification_rows = _sync_clarification_answers(
            db,
            user=user,
            conversation_id=conversation.id,
            analyses=analyses,
        )
        decision_rows = _sync_decisions(
            db,
            user=user,
            conversation_id=conversation.id,
            confirmed=confirmed,
            unclear=unclear,
            missing=missing,
            clarifications=clarification_rows,
        )
        seeds = _build_roadmap_and_checklist_seeds(
            latest_analysis=latest_analysis,
            confirmed=confirmed,
            unclear=unclear,
            missing=missing,
        )
        checklist_rows = _sync_checklist_items(
            db,
            user=user,
            conversation_id=conversation.id,
            seeds=seeds,
        )

        max_version = db.execute(
            select(func.max(ProjectReport.version)).where(
                ProjectReport.conversation_id == conversation.id
            )
        ).scalar_one_or_none()
        next_version = (max_version or 0) + 1
        now = _utcnow()

        payload = _build_report_payload(
            conversation=conversation,
            version=next_version,
            generated_at=now,
            messages=messages,
            analyses=analyses,
            confirmed=confirmed,
            unclear=unclear,
            missing=missing,
            checklist_rows=checklist_rows,
            decision_rows=decision_rows,
            clarification_rows=clarification_rows,
            email_drafts=email_drafts,
        )

        report_row = ProjectReport(
            user_id=user.id,
            conversation_id=conversation.id,
            version=next_version,
            title=payload.project_name[:255],
            report_data=payload.model_dump(mode="json"),
            source_message_count=len(messages),
            created_at=now,
            updated_at=now,
        )
        db.add(report_row)
        db.commit()
        db.refresh(report_row)
        return ProjectReportResponse(
            id=report_row.id,
            conversation_id=report_row.conversation_id,
            version=report_row.version,
            title=report_row.title,
            source_message_count=report_row.source_message_count,
            created_at=report_row.created_at,
            updated_at=report_row.updated_at,
            report=payload,
        )
    except SQLAlchemyError as exc:
        db.rollback()
        logger.warning("Database error generating project report (%s).", type(exc).__name__)
        raise DatabaseUnavailableError() from exc


def get_latest_project_report(
    db: Session,
    *,
    user: User,
    conversation_id: UUID,
) -> ProjectReportResponse:
    get_owned_conversation(db, user=user, conversation_id=conversation_id)
    try:
        report_row = db.execute(
            select(ProjectReport)
            .where(
                ProjectReport.conversation_id == conversation_id,
                ProjectReport.user_id == user.id,
            )
            .order_by(desc(ProjectReport.version))
            .limit(1)
        ).scalar_one_or_none()
    except SQLAlchemyError as exc:
        logger.warning("Database error fetching latest project report (%s).", type(exc).__name__)
        raise DatabaseUnavailableError() from exc

    if report_row is None:
        raise ResourceNotFoundError(
            "No project report has been generated for this conversation yet."
        )
    return _refresh_live_sections(db, user=user, report_row=report_row)


def list_project_report_versions(
    db: Session,
    *,
    user: User,
    conversation_id: UUID,
) -> list[ProjectReportVersionSummary]:
    get_owned_conversation(db, user=user, conversation_id=conversation_id)
    try:
        rows = (
            db.execute(
                select(ProjectReport)
                .where(
                    ProjectReport.conversation_id == conversation_id,
                    ProjectReport.user_id == user.id,
                )
                .order_by(desc(ProjectReport.version))
            )
            .scalars()
            .all()
        )
        return [
            ProjectReportVersionSummary(
                id=r.id,
                version=r.version,
                title=r.title,
                source_message_count=r.source_message_count,
                created_at=r.created_at,
            )
            for r in rows
        ]
    except SQLAlchemyError as exc:
        logger.warning("Database error listing report versions (%s).", type(exc).__name__)
        raise DatabaseUnavailableError() from exc


def get_project_report_by_id(
    db: Session,
    *,
    user: User,
    report_id: UUID,
) -> ProjectReportResponse:
    try:
        report_row = db.execute(
            select(ProjectReport).where(
                ProjectReport.id == report_id,
                ProjectReport.user_id == user.id,
            )
        ).scalar_one_or_none()
    except SQLAlchemyError as exc:
        logger.warning("Database error fetching project report (%s).", type(exc).__name__)
        raise DatabaseUnavailableError() from exc

    if report_row is None:
        raise ResourceNotFoundError("Project report not found.")
    return _refresh_live_sections(db, user=user, report_row=report_row)


def update_checklist_item(
    db: Session,
    *,
    user: User,
    item_id: UUID,
    status: str | None = None,
    title: str | None = None,
    description: str | None = None,
    priority: str | None = None,
    completion_source: str | None = None,
) -> ChecklistItemResponse:
    try:
        item = db.execute(
            select(ProjectChecklistItem).where(
                ProjectChecklistItem.id == item_id,
                ProjectChecklistItem.user_id == user.id,
            )
        ).scalar_one_or_none()
        if item is None:
            raise ResourceNotFoundError("Checklist item not found.")

        if status is not None:
            item.status = status
            if status == "completed" and not completion_source and not item.completion_source:
                item.completion_source = f"Marked complete by {user.name or user.email or 'user'}"
        if title is not None:
            item.title = title
        if description is not None:
            item.description = description
        if priority is not None:
            item.priority = priority
        if completion_source is not None:
            item.completion_source = completion_source
        item.updated_at = _utcnow()
        db.commit()
        db.refresh(item)
        return ChecklistItemResponse.model_validate(item)
    except ResourceNotFoundError:
        raise
    except SQLAlchemyError as exc:
        db.rollback()
        logger.warning("Database error updating checklist item (%s).", type(exc).__name__)
        raise DatabaseUnavailableError() from exc


def create_checklist_item(
    db: Session,
    *,
    user: User,
    conversation_id: UUID,
    title: str,
    description: str | None,
    category: str,
    phase: str,
    priority: str,
) -> ChecklistItemResponse:
    get_owned_conversation(db, user=user, conversation_id=conversation_id)
    try:
        max_order = db.execute(
            select(func.max(ProjectChecklistItem.sort_order)).where(
                ProjectChecklistItem.conversation_id == conversation_id
            )
        ).scalar_one_or_none()
        source_key = _slug_key("manual", f"{category}:{title}")
        existing = db.execute(
            select(ProjectChecklistItem).where(
                ProjectChecklistItem.conversation_id == conversation_id,
                ProjectChecklistItem.source_key == source_key,
            )
        ).scalar_one_or_none()
        if existing is not None:
            return ChecklistItemResponse.model_validate(existing)

        now = _utcnow()
        item = ProjectChecklistItem(
            user_id=user.id,
            conversation_id=conversation_id,
            source_key=source_key,
            title=title,
            description=description,
            category=category,
            phase=phase,
            priority=priority,
            status="pending",
            sort_order=(max_order or 0) + 1,
            created_at=now,
            updated_at=now,
        )
        db.add(item)
        db.commit()
        db.refresh(item)
        return ChecklistItemResponse.model_validate(item)
    except SQLAlchemyError as exc:
        db.rollback()
        logger.warning("Database error creating checklist item (%s).", type(exc).__name__)
        raise DatabaseUnavailableError() from exc


def update_clarification_answer(
    db: Session,
    *,
    user: User,
    clarification_id: UUID,
    answer_text: str | None = None,
    status: str | None = None,
    source: str | None = None,
) -> ClarificationItemResponse:
    try:
        row = db.execute(
            select(ClarificationAnswer).where(
                ClarificationAnswer.id == clarification_id,
                ClarificationAnswer.user_id == user.id,
            )
        ).scalar_one_or_none()
        if row is None:
            raise ResourceNotFoundError("Clarification question not found.")

        if answer_text is not None:
            cleaned = answer_text.strip()
            row.answer_text = cleaned or None
            if status is None:
                row.status = "answered" if cleaned else "unanswered"
        if status is not None:
            row.status = status
        if source is not None:
            row.source = source
        row.updated_at = _utcnow()

        # Sync confirmed decision record immediately when an answer is saved.
        if row.status == "answered" and row.answer_text:
            dec_key = _slug_key("dec-ans", row.question_id)
            stmt_text = f"{row.question_text} -> {row.answer_text}"
            existing_dec = db.execute(
                select(ProjectDecision).where(
                    ProjectDecision.conversation_id == row.conversation_id,
                    ProjectDecision.source_key == dec_key,
                )
            ).scalar_one_or_none()
            stamp = _utcnow().isoformat()
            if existing_dec is None:
                db.add(
                    ProjectDecision(
                        user_id=user.id,
                        conversation_id=row.conversation_id,
                        source_key=dec_key,
                        topic=row.category,
                        statement=stmt_text,
                        status="confirmed",
                        evidence=row.answer_text,
                        decided_by=row.source or "Client clarification",
                        history=[
                            {
                                "timestamp": stamp,
                                "status": "confirmed",
                                "statement": stmt_text,
                                "source": row.source or "Client clarification",
                            }
                        ],
                        created_at=_utcnow(),
                        updated_at=_utcnow(),
                    )
                )
            else:
                existing_dec.statement = stmt_text
                existing_dec.status = "confirmed"
                existing_dec.evidence = row.answer_text
                existing_dec.history = [
                    *(existing_dec.history or []),
                    {
                        "timestamp": stamp,
                        "status": "confirmed",
                        "statement": stmt_text,
                        "source": row.source or "Client clarification",
                    },
                ]
                existing_dec.updated_at = _utcnow()

        db.commit()
        db.refresh(row)
        return ClarificationItemResponse.model_validate(row)
    except ResourceNotFoundError:
        raise
    except SQLAlchemyError as exc:
        db.rollback()
        logger.warning("Database error updating clarification answer (%s).", type(exc).__name__)
        raise DatabaseUnavailableError() from exc


def update_decision(
    db: Session,
    *,
    user: User,
    decision_id: UUID,
    statement: str | None = None,
    status: str | None = None,
    evidence: str | None = None,
    decided_by: str | None = None,
) -> ReportDecisionItem:
    try:
        row = db.execute(
            select(ProjectDecision).where(
                ProjectDecision.id == decision_id,
                ProjectDecision.user_id == user.id,
            )
        ).scalar_one_or_none()
        if row is None:
            raise ResourceNotFoundError("Project decision not found.")

        changed = False
        if statement is not None and statement.strip():
            row.statement = statement.strip()
            changed = True
        if status is not None and status != row.status:
            row.status = status
            changed = True
        if evidence is not None:
            row.evidence = evidence.strip() or None
            changed = True
        if decided_by is not None:
            row.decided_by = decided_by.strip() or None
            changed = True

        if changed:
            now = _utcnow()
            row.updated_at = now
            row.history = [
                *(row.history or []),
                {
                    "timestamp": now.isoformat(),
                    "status": row.status,
                    "statement": row.statement,
                    "source": row.decided_by or user.name or user.email or "Manual update",
                },
            ]
        db.commit()
        db.refresh(row)
        return ReportDecisionItem(
            id=row.id,
            source_key=row.source_key,
            topic=row.topic,
            statement=row.statement,
            status=row.status,  # type: ignore[arg-type]
            evidence=row.evidence,
            decided_by=row.decided_by,
            history=list(row.history or []),
            updated_at=row.updated_at,
        )
    except ResourceNotFoundError:
        raise
    except SQLAlchemyError as exc:
        db.rollback()
        logger.warning("Database error updating decision (%s).", type(exc).__name__)
        raise DatabaseUnavailableError() from exc
