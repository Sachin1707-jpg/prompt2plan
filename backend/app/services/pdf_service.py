from io import BytesIO
import logging
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    HRFlowable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.core.exceptions import Prompt2PlanError
from app.schemas.report import ProjectReportPayload

logger = logging.getLogger(__name__)

# SaaS palette matching Prompt2Plan UI (navy, royal blue, slate, subtle status tints)
NAVY = colors.HexColor("#0F172A")
SLATE_700 = colors.HexColor("#334155")
SLATE_500 = colors.HexColor("#64748B")
SLATE_200 = colors.HexColor("#E2E8F0")
SLATE_100 = colors.HexColor("#F1F5F9")
SLATE_50 = colors.HexColor("#F8FAFC")
BLUE = colors.HexColor("#2563EB")
BLUE_LIGHT = colors.HexColor("#EFF6FF")
GREEN_BG = colors.HexColor("#ECFDF5")
GREEN_TXT = colors.HexColor("#065F46")
AMBER_BG = colors.HexColor("#FFFBEB")
AMBER_TXT = colors.HexColor("#92400E")
RED_BG = colors.HexColor("#FEF2F2")
RED_TXT = colors.HexColor("#991B1B")

PAGE_W, PAGE_H = A4
MARGIN_X = 11 * mm
MARGIN_TOP = 13 * mm
MARGIN_BOTTOM = 12 * mm
CONTENT_W = PAGE_W - (2 * MARGIN_X)


class PDFGenerationError(Prompt2PlanError):
    """Raised when generating the PDF report fails."""

    def __init__(self, message: str = "Failed to generate the PDF project report.") -> None:
        super().__init__(message, code="pdf_generation_failed", status_code=500)


def _safe(text: object, *, max_len: int | None = None) -> str:
    """Escape dynamic text for safe ReportLab Paragraph markup rendering."""
    raw = str(text if text is not None else "")
    if max_len is not None and len(raw) > max_len:
        raw = raw[: max_len - 1].rstrip() + "…"
    return escape(raw).replace("\r\n", "\n").replace("\n", "<br/>")


def _status_colors(status: str) -> tuple[colors.Color, colors.Color]:
    s = status.lower()
    if s in {"confirmed", "completed", "answered"}:
        return GREEN_BG, GREEN_TXT
    if s in {"unclear", "in_progress", "needs_more_info", "pending_approval", "medium", "possible"}:
        return AMBER_BG, AMBER_TXT
    if s in {"missing", "blocked", "high", "identified"}:
        return RED_BG, RED_TXT
    return SLATE_100, SLATE_700


def _label(status: str) -> str:
    return status.replace("_", " ").upper()


class _NumberedCanvas(canvas.Canvas):
    """Two-pass canvas rendering crisp 'Page X of Y' footers and headers on content pages."""

    def __init__(self, *args, project_name: str = "Project Report", version: int = 1, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states: list[dict] = []
        self._project_name = project_name[:64]
        self._version = version

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_chrome(total_pages)
            super().showPage()
        super().save()

    def _draw_chrome(self, total_pages: int) -> None:
        page_num = self._pageNumber
        if page_num == 1:
            self.setFillColor(BLUE)
            self.rect(0, 0, PAGE_W, 6 * mm, fill=1, stroke=0)
            return

        self.saveState()
        # Running header
        self.setStrokeColor(SLATE_200)
        self.setLineWidth(0.5)
        self.line(MARGIN_X, PAGE_H - 9.5 * mm, PAGE_W - MARGIN_X, PAGE_H - 9.5 * mm)
        self.setFont("Helvetica-Bold", 7.2)
        self.setFillColor(NAVY)
        self.drawString(MARGIN_X, PAGE_H - 7.8 * mm, "Prompt2Plan")
        self.setFont("Helvetica", 7.2)
        self.setFillColor(SLATE_500)
        self.drawRightString(
            PAGE_W - MARGIN_X,
            PAGE_H - 7.8 * mm,
            f"{self._project_name}  |  v{self._version}",
        )

        # Running footer
        self.line(MARGIN_X, 9 * mm, PAGE_W - MARGIN_X, 9 * mm)
        self.setFont("Helvetica", 6.8)
        self.setFillColor(SLATE_500)
        self.drawString(
            MARGIN_X,
            5.6 * mm,
            "Generated from verified conversation & project records. Unspecified items marked 'To Be Confirmed'.",
        )
        self.setFont("Helvetica-Bold", 7.2)
        self.setFillColor(SLATE_700)
        self.drawRightString(PAGE_W - MARGIN_X, 5.6 * mm, f"Page {page_num} of {total_pages}")
        self.restoreState()


def _build_styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "cover_brand": ParagraphStyle(
            "cover_brand", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=10.5, textColor=BLUE, spaceAfter=5
        ),
        "cover_title": ParagraphStyle(
            "cover_title", parent=base["Title"], fontName="Helvetica-Bold", fontSize=22, leading=26, textColor=NAVY, alignment=TA_LEFT, spaceAfter=7
        ),
        "cover_sub": ParagraphStyle(
            "cover_sub", parent=base["Normal"], fontName="Helvetica", fontSize=10, leading=14, textColor=SLATE_500, spaceAfter=10
        ),
        "kicker": ParagraphStyle(
            "kicker", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=6.4, leading=7.5, textColor=BLUE, spaceBefore=3.5, spaceAfter=0.5, keepWithNext=True
        ),
        "h1": ParagraphStyle(
            "h1", parent=base["Heading1"], fontName="Helvetica-Bold", fontSize=10.8, leading=13, textColor=NAVY, spaceAfter=1.5, keepWithNext=True
        ),
        "h2": ParagraphStyle(
            "h2", parent=base["Heading2"], fontName="Helvetica-Bold", fontSize=7.8, leading=9.8, textColor=NAVY, spaceBefore=3.5, spaceAfter=1.5, keepWithNext=True
        ),
        "body": ParagraphStyle(
            "body", parent=base["Normal"], fontName="Helvetica", fontSize=7.0, leading=9.2, textColor=SLATE_700, spaceAfter=2
        ),
        "small": ParagraphStyle(
            "small", parent=base["Normal"], fontName="Helvetica", fontSize=6.4, leading=8.4, textColor=SLATE_500
        ),
        "cell": ParagraphStyle(
            "cell", parent=base["Normal"], fontName="Helvetica", fontSize=6.2, leading=7.6, textColor=SLATE_700
        ),
        "cell_bold": ParagraphStyle(
            "cell_bold", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=6.3, leading=7.6, textColor=NAVY
        ),
        "cell_header": ParagraphStyle(
            "cell_header", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=6.2, leading=7.5, textColor=colors.white
        ),
        "badge": ParagraphStyle(
            "badge", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=5.8, leading=7.2, alignment=TA_CENTER
        ),
        "bullet": ParagraphStyle(
            "bullet", parent=base["Normal"], fontName="Helvetica", fontSize=7.0, leading=9.3, textColor=SLATE_700, leftIndent=8, firstLineIndent=-5, spaceAfter=1
        ),
        "stat_num": ParagraphStyle(
            "stat_num", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=13, leading=15, textColor=NAVY, alignment=TA_CENTER
        ),
        "stat_lbl": ParagraphStyle(
            "stat_lbl", parent=base["Normal"], fontName="Helvetica", fontSize=6.4, leading=8, textColor=SLATE_500, alignment=TA_CENTER
        ),
        "note": ParagraphStyle(
            "note", parent=base["Normal"], fontName="Helvetica-Oblique", fontSize=6.9, leading=9.2, textColor=AMBER_TXT
        ),
        "right": ParagraphStyle(
            "right", parent=base["Normal"], fontName="Helvetica", fontSize=7.2, textColor=SLATE_500, alignment=TA_RIGHT
        ),
    }


def _section_heading(num: str, title: str, styles: dict[str, ParagraphStyle]) -> list:
    return [
        Paragraph(f"SECTION {num}", styles["kicker"]),
        Paragraph(_safe(title), styles["h1"]),
        HRFlowable(width="100%", thickness=0.7, color=SLATE_200, spaceBefore=0.5, spaceAfter=3.5),
    ]


def _bullet_grid(items: list[str], styles: dict[str, ParagraphStyle], *, cols: int = 2, fallback: str = "None recorded.") -> Table | Paragraph:
    cleaned = [i.strip() for i in items if i and i.strip()]
    if not cleaned:
        return Paragraph(_safe(fallback), styles["small"])
    if cols <= 1 or len(cleaned) <= 2:
        rows = [[Paragraph(f"&bull;  {_safe(item)}", styles["bullet"])] for item in cleaned]
        t = Table(rows, colWidths=[CONTENT_W])
        t.setStyle(TableStyle([
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0.5),
        ]))
        return t
    col_w = CONTENT_W / cols
    rows = []
    for i in range(0, len(cleaned), cols):
        row = []
        for j in range(cols):
            if i + j < len(cleaned):
                row.append(Paragraph(f"&bull;  {_safe(cleaned[i + j])}", styles["bullet"]))
            else:
                row.append(Paragraph("", styles["bullet"]))
        rows.append(row)
    t = Table(rows, colWidths=[col_w] * cols)
    t.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 0.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0.5),
    ]))
    return t


def _badge_cell(text: str, styles: dict[str, ParagraphStyle]) -> Paragraph:
    _bg, fg = _status_colors(text)
    style = ParagraphStyle(f"badge_{text}", parent=styles["badge"], textColor=fg)
    return Paragraph(_safe(_label(text)), style)


def _styled_table(
    headers: list[str],
    rows: list[list],
    col_widths: list[float],
    styles: dict[str, ParagraphStyle],
    *,
    status_col: int | None = None,
) -> Table:
    data = [[Paragraph(_safe(h), styles["cell_header"]) for h in headers]]
    data.extend(rows)
    table = Table(data, colWidths=col_widths, repeatRows=1, splitByRow=1)
    cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 1.6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.6),
        ("LINEBELOW", (0, 0), (-1, 0), 0.8, NAVY),
        ("GRID", (0, 1), (-1, -1), 0.3, SLATE_200),
    ]
    for r_idx in range(1, len(data)):
        bg = SLATE_50 if r_idx % 2 == 0 else colors.white
        cmds.append(("BACKGROUND", (0, r_idx), (-1, r_idx), bg))
        if status_col is not None:
            raw_cell = data[r_idx][status_col]
            txt = raw_cell.text if isinstance(raw_cell, Paragraph) else str(raw_cell)
            s_bg, _s_fg = _status_colors(txt.replace(" ", "_").lower())
            cmds.append(("BACKGROUND", (status_col, r_idx), (status_col, r_idx), s_bg))
            cmds.append(("VALIGN", (status_col, r_idx), (status_col, r_idx), "MIDDLE"))
    table.setStyle(TableStyle(cmds))
    return table


def _stat_strip(stats: list[tuple[str, str]], styles: dict[str, ParagraphStyle]) -> Table:
    w = CONTENT_W / len(stats)
    tbl = Table(
        [
            [Paragraph(_safe(val), styles["stat_num"]) for val, _lbl in stats],
            [Paragraph(_safe(lbl), styles["stat_lbl"]) for _val, lbl in stats],
        ],
        colWidths=[w] * len(stats),
    )
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), BLUE_LIGHT),
                ("BOX", (0, 0), (-1, -1), 0.5, SLATE_200),
                ("INNERGRID", (0, 0), (-1, -1), 0.35, SLATE_200),
                ("TOPPADDING", (0, 0), (-1, 0), 4.5),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 0.5),
                ("TOPPADDING", (0, 1), (-1, 1), 0.5),
                ("BOTTOMPADDING", (0, 1), (-1, 1), 4),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    return tbl


def _callout(
    text: str,
    styles: dict[str, ParagraphStyle],
    *,
    bg=AMBER_BG,
    border=colors.HexColor("#F59E0B"),
) -> Table:
    tbl = Table([[Paragraph(_safe(text), styles["note"])]], colWidths=[CONTENT_W])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), bg),
                ("LINEBEFORE", (0, 0), (0, -1), 2.5, border),
                ("BOX", (0, 0), (-1, -1), 0.35, SLATE_200),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 3.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
            ]
        )
    )
    return tbl


def render_project_report_pdf(report: ProjectReportPayload) -> bytes:
    """Render a compact, executive 5–6 page Prompt2Plan Project Report PDF."""
    try:
        buf = BytesIO()
        doc = SimpleDocTemplate(
            buf,
            pagesize=A4,
            leftMargin=MARGIN_X,
            rightMargin=MARGIN_X,
            topMargin=MARGIN_TOP,
            bottomMargin=MARGIN_BOTTOM,
            title=f"{report.project_name} - Project Report v{report.version}",
            author="Prompt2Plan",
        )
        styles = _build_styles()
        story: list = []

        # ── PAGE 1: COVER + EXECUTIVE SNAPSHOT ────────────────────────────────
        story.append(Spacer(1, 10 * mm))
        story.append(Paragraph("PROMPT2PLAN  &bull;  FINAL PROJECT REPORT", styles["cover_brand"]))
        story.append(HRFlowable(width="28%", thickness=2.2, color=BLUE, spaceBefore=0, spaceAfter=8, hAlign="LEFT"))
        story.append(Paragraph(_safe(report.project_name), styles["cover_title"]))
        story.append(Paragraph(_safe(report.project_overview.description, max_len=320), styles["cover_sub"]))

        meta_rows = [
            [Paragraph("Project Type", styles["cell_bold"]), Paragraph(_safe(report.project_overview.project_type), styles["cell"]),
             Paragraph("Report Version", styles["cell_bold"]), Paragraph(f"Version {report.version}", styles["cell"])],
            [Paragraph("Generated Date", styles["cell_bold"]), Paragraph(report.generated_at.strftime("%b %d, %Y %H:%M UTC"), styles["cell"]),
             Paragraph("Readiness", styles["cell_bold"]), Paragraph(_safe(report.readiness), styles["cell"])],
            [Paragraph("Completeness", styles["cell_bold"]), Paragraph(f"{report.completeness_score}/100" if report.completeness_score is not None else "To Be Confirmed", styles["cell"]),
             Paragraph("Timeline", styles["cell_bold"]), Paragraph(_safe(report.development_roadmap.timeline_status), styles["cell"])],
            [Paragraph("Source Messages", styles["cell_bold"]), Paragraph(str(report.conversation_analysis.total_messages), styles["cell"]),
             Paragraph("Checklist Tasks", styles["cell_bold"]), Paragraph(str(report.checklist.progress.total_tasks), styles["cell"])],
        ]
        meta_tbl = Table(meta_rows, colWidths=[31 * mm, 63 * mm, 31 * mm, CONTENT_W - 125 * mm])
        meta_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), SLATE_50),
                    ("BOX", (0, 0), (-1, -1), 0.6, SLATE_200),
                    ("INNERGRID", (0, 0), (-1, -1), 0.3, SLATE_200),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(Spacer(1, 4 * mm))
        story.append(meta_tbl)
        story.append(Spacer(1, 5 * mm))

        prog = report.checklist.progress
        story.append(
            _stat_strip(
                [
                    (str(len(report.conversation_analysis.confirmed_requirements)), "Confirmed Reqs"),
                    (str(len(report.conversation_analysis.unclear_requirements)), "Unclear Reqs"),
                    (str(len(report.conversation_analysis.missing_information)), "Missing Decisions"),
                    (f"{prog.completion_percentage:.0f}%", "Checklist Done"),
                ],
                styles,
            )
        )

        if report.data_warnings:
            story.append(Spacer(1, 6 * mm))
            for warning in report.data_warnings:
                story.append(_callout(warning, styles))
                story.append(Spacer(1, 2 * mm))

        # Section 02 inline summary card on bottom of cover to keep whole PDF compact (5–6 pages)
        story.append(Spacer(1, 5 * mm))
        story.extend(_section_heading("02", "Project Summary & Original Client Request", styles))
        story.append(_callout(_safe(report.conversation_analysis.original_request, max_len=650), styles, bg=SLATE_50, border=BLUE))
        if report.conversation_analysis.conversation_highlights:
            story.append(Spacer(1, 2 * mm))
            story.append(_bullet_grid(report.conversation_analysis.conversation_highlights, styles, cols=2))

        story.append(Spacer(1, 5 * mm))
        story.append(
            Paragraph(
                "Contents: 1. Cover  &bull;  2. Summary  &bull;  3. Objectives &amp; Overview  &bull;  "
                "4. Requirements Breakdown  &bull;  5. Confirmed / Unclear / Missing  &bull;  "
                "6. Scope &amp; Deliverables  &bull;  7. Modules &amp; Features  &bull;  "
                "8. Development Roadmap  &bull;  9. Checklist  &bull;  10. Client Clarifications  &bull;  "
                "11. Risks &amp; Dependencies  &bull;  12. Final Project Brief  &bull;  13. Decisions &amp; Next Actions",
                styles["small"],
            )
        )
        story.append(PageBreak())

        # ── PAGE 2: OVERVIEW + REQUIREMENTS BREAKDOWN ─────────────────────────
        story.extend(_section_heading("03", "Project Objectives & Complete Overview", styles))
        ov = report.project_overview
        ov_rows = [
            [Paragraph("Problem Statement", styles["cell_bold"]), Paragraph(_safe(ov.problem_statement, max_len=280), styles["cell"])],
            [Paragraph("Objectives", styles["cell_bold"]), Paragraph(_safe("; ".join(ov.objectives)), styles["cell"])],
            [Paragraph("Target Users & Roles", styles["cell_bold"]), Paragraph(_safe("; ".join(dict.fromkeys([*ov.target_users, *ov.user_roles]))), styles["cell"])],
            [Paragraph("Technical Requirements", styles["cell_bold"]), Paragraph(_safe("; ".join(ov.technical_requirements)), styles["cell"])],
            [Paragraph("Constraints", styles["cell_bold"]), Paragraph(_safe("; ".join(ov.constraints)), styles["cell"])],
            [Paragraph("Dependencies", styles["cell_bold"]), Paragraph(_safe("; ".join(ov.dependencies)), styles["cell"])],
            [Paragraph("Assumptions (Labelled)", styles["cell_bold"]), Paragraph(_safe("; ".join(ov.assumptions)), styles["cell"])],
            [Paragraph("Out-of-Scope", styles["cell_bold"]), Paragraph(_safe("; ".join(ov.out_of_scope_items)), styles["cell"])],
        ]
        story.append(_styled_table(["Attribute", "Verified Details / Assumptions"], ov_rows, [40 * mm, CONTENT_W - 40 * mm], styles))

        story.extend(_section_heading("04", "Requirements Breakdown", styles))
        if report.requirements_breakdown:
            req_rows = [
                [
                    Paragraph(_safe(r.id), styles["cell_bold"]),
                    Paragraph(f"<b>{_safe(r.name)}</b> — {_safe(r.description, max_len=140)}", styles["cell"]),
                    Paragraph(_safe(r.category), styles["cell"]),
                    _badge_cell(r.priority, styles),
                    _badge_cell(r.status, styles),
                    Paragraph(_safe(r.evidence, max_len=85), styles["cell"]),
                    Paragraph(_safe(r.remaining_clarification, max_len=110), styles["cell"]),
                ]
                for r in report.requirements_breakdown
            ]
            story.append(
                _styled_table(
                    ["ID", "Requirement", "Category", "Pri.", "Status", "Evidence", "Clarification"],
                    req_rows,
                    [13 * mm, 47 * mm, 26 * mm, 13 * mm, 16 * mm, 33 * mm, CONTENT_W - 148 * mm],
                    styles,
                    status_col=4,
                )
            )
        else:
            story.append(Paragraph("No requirements extracted yet.", styles["small"]))

        # ── PAGE 3: CONFIRMED/UNCLEAR/MISSING + SCOPE + MODULES ───────────────
        story.extend(_section_heading("05", "Confirmed / Unclear / Missing Analysis", styles))
        summary_matrix = [
            [
                Paragraph("A. Confirmed", styles["cell_bold"]),
                Paragraph(str(len(report.conversation_analysis.confirmed_requirements)), styles["cell_bold"]),
                Paragraph(
                    _safe(
                        "; ".join(
                            f"{c.title} [{c.source}]"
                            for c in report.conversation_analysis.confirmed_requirements
                        )
                        or "None recorded."
                    ),
                    styles["cell"],
                ),
            ],
            [
                Paragraph("B. Unclear", styles["cell_bold"]),
                Paragraph(str(len(report.conversation_analysis.unclear_requirements)), styles["cell_bold"]),
                Paragraph(
                    _safe(
                        "; ".join(
                            f"{u.title} ({u.what_is_unclear})"
                            for u in report.conversation_analysis.unclear_requirements
                        )
                        or "None flagged."
                    ),
                    styles["cell"],
                ),
            ],
            [
                Paragraph("C. Missing Info", styles["cell_bold"]),
                Paragraph(str(len(report.conversation_analysis.missing_information)), styles["cell_bold"]),
                Paragraph(
                    _safe(
                        "; ".join(
                            f"{m.topic} [{m.priority.upper()}]"
                            for m in report.conversation_analysis.missing_information
                        )
                        or "None flagged."
                    ),
                    styles["cell"],
                ),
            ],
            [
                Paragraph("D. Completed Work", styles["cell_bold"]),
                Paragraph(str(len(report.conversation_analysis.completed_work)), styles["cell_bold"]),
                Paragraph(
                    _safe(
                        "; ".join(
                            f"{w.title} ({w.source or 'Checklist'})"
                            for w in report.conversation_analysis.completed_work
                        )
                        or "No tasks marked complete yet."
                    ),
                    styles["cell"],
                ),
            ],
        ]
        story.append(_styled_table(["Classification", "#", "Summary & Evidence / Sources"], summary_matrix, [30 * mm, 9 * mm, CONTENT_W - 39 * mm], styles))

        story.extend(_section_heading("06", "Scope and Deliverables", styles))
        sc = report.project_scope
        scope_rows = [
            [Paragraph("Confirmed Scope (Must Build)", styles["cell_bold"]), Paragraph(_safe("; ".join(sc.confirmed_scope)), styles["cell"])],
            [Paragraph("Proposed Scope (Clarify)", styles["cell_bold"]), Paragraph(_safe("; ".join(sc.proposed_scope)), styles["cell"])],
            [Paragraph("Expected Deliverables", styles["cell_bold"]), Paragraph(_safe("; ".join(ov.expected_deliverables)), styles["cell"])],
            [Paragraph("Explicitly Excluded", styles["cell_bold"]), Paragraph(_safe("; ".join(sc.explicitly_excluded)), styles["cell"])],
            [Paragraph("Needs Approval / Undecided", styles["cell_bold"]), Paragraph(_safe("; ".join([*sc.needs_client_approval, *sc.not_yet_decided])), styles["cell"])],
        ]
        story.append(_styled_table(["Scope Category", "Items"], scope_rows, [48 * mm, CONTENT_W - 48 * mm], styles))

        story.extend(_section_heading("07", "Module and Feature Breakdown", styles))
        mf_tbl = Table(
            [
                [Paragraph("Project Modules", styles["cell_header"]), Paragraph("Main Functionalities", styles["cell_header"])],
                [
                    _bullet_grid(ov.project_modules, styles, cols=1),
                    _bullet_grid(ov.main_functionalities, styles, cols=2 if len(ov.main_functionalities) > 4 else 1),
                ],
            ],
            colWidths=[54 * mm, CONTENT_W - 54 * mm],
        )
        mf_tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), NAVY),
            ("BACKGROUND", (0, 1), (-1, 1), SLATE_50),
            ("GRID", (0, 0), (-1, -1), 0.35, SLATE_200),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        story.append(mf_tbl)

        # ── PAGE 4: ROADMAP + CHECKLIST ───────────────────────────────────────
        story.extend(_section_heading("08", "Development Roadmap", styles))
        story.append(Paragraph(f"<b>Overall Timeline:</b> {_safe(report.development_roadmap.timeline_status)}  &bull;  <b>Phases:</b> {_safe(' → '.join(report.development_roadmap.phases))}", styles["body"]))
        if report.development_roadmap.tasks:
            rm_rows = [
                [
                    Paragraph(_safe(t.task_id), styles["cell_bold"]),
                    Paragraph(_safe(t.phase), styles["cell"]),
                    Paragraph(_safe(t.name, max_len=95), styles["cell_bold"]),
                    _badge_cell(t.priority, styles),
                    _badge_cell(t.status, styles),
                    Paragraph(_safe(", ".join(t.dependencies), max_len=60), styles["cell"]),
                    Paragraph(_safe(t.timeline), styles["cell"]),
                ]
                for t in report.development_roadmap.tasks
            ]
            story.append(
                _styled_table(
                    ["ID", "Phase", "Task", "Pri.", "Status", "Dependencies", "Timeline"],
                    rm_rows,
                    [12 * mm, 32 * mm, 64 * mm, 13 * mm, 18 * mm, 29 * mm, CONTENT_W - 168 * mm],
                    styles,
                    status_col=4,
                )
            )
        else:
            story.append(Paragraph("No roadmap tasks generated yet.", styles["small"]))

        story.extend(_section_heading("09", "Project Checklist & Progress", styles))
        story.append(
            _stat_strip(
                [
                    (str(prog.total_tasks), "Total"),
                    (str(prog.completed_tasks), "Completed"),
                    (str(prog.pending_tasks + prog.in_progress_tasks), "Pending / Active"),
                    (str(prog.blocked_tasks), "Blocked"),
                    (f"{prog.completion_percentage:.1f}%", "Progress"),
                ],
                styles,
            )
        )
        story.append(Spacer(1, 2.5))
        if report.checklist.items:
            chk_rows = [
                [
                    Paragraph(str(idx), styles["cell"]),
                    Paragraph(_safe(item.title, max_len=95), styles["cell_bold"]),
                    Paragraph(_safe(item.phase), styles["cell"]),
                    _badge_cell(item.priority, styles),
                    _badge_cell(item.status, styles),
                    Paragraph(_safe(item.completion_source or "—", max_len=42), styles["cell"]),
                ]
                for idx, item in enumerate(report.checklist.items, start=1)
            ]
            story.append(
                _styled_table(
                    ["#", "Task", "Phase", "Pri.", "Status", "Source"],
                    chk_rows,
                    [7 * mm, 74 * mm, 36 * mm, 13 * mm, 19 * mm, CONTENT_W - 149 * mm],
                    styles,
                    status_col=4,
                )
            )
        else:
            story.append(Paragraph("No checklist tasks recorded.", styles["small"]))

        # ── PAGE 5/6: CLARIFICATIONS + RISKS + BRIEF + DECISIONS ──────────────
        story.extend(_section_heading("10", "Client Clarification Questions", styles))
        cc = report.client_clarification
        all_q_rows = []
        for grp_label, grp in [
            ("ANSWERED", cc.answered),
            ("UNANSWERED", cc.unanswered),
            ("MORE INFO", cc.needs_more_info),
            ("APPROVAL", cc.pending_approval),
        ]:
            for q in grp:
                all_q_rows.append([
                    _badge_cell(q.status, styles),
                    Paragraph(_safe(q.question_text, max_len=140), styles["cell_bold"]),
                    _badge_cell(q.priority, styles),
                    Paragraph(_safe(q.answer_text or "To Be Confirmed", max_len=120), styles["cell"]),
                    Paragraph(_safe(q.source or grp_label, max_len=36), styles["cell"]),
                ])
        if all_q_rows:
            story.append(_styled_table(["Status", "Question", "Pri.", "Answer", "Source"], all_q_rows, [21 * mm, 72 * mm, 13 * mm, 55 * mm, CONTENT_W - 161 * mm], styles, status_col=0))
        else:
            story.append(Paragraph("No clarification questions recorded.", styles["small"]))
        if cc.email_communications_summary:
            story.append(Paragraph("Email Communications", styles["h2"]))
            story.append(_bullet_grid(cc.email_communications_summary, styles, cols=1))

        story.extend(_section_heading("11", "Risks and Dependencies", styles))
        rd = report.risks_and_dependencies
        all_risks = [*rd.identified_risks, *rd.possible_risks]
        if all_risks:
            rk_rows = [
                [
                    _badge_cell(rk.risk_type, styles),
                    Paragraph(f"<b>{_safe(rk.description, max_len=90)}</b> — {_safe(rk.why_it_matters, max_len=110)}", styles["cell"]),
                    _badge_cell(rk.priority, styles),
                    Paragraph(_safe(rk.suggested_mitigation, max_len=110), styles["cell"]),
                ]
                for rk in all_risks
            ]
            story.append(_styled_table(["Type", "Risk & Rationale", "Pri.", "Suggested Mitigation"], rk_rows, [20 * mm, 92 * mm, 13 * mm, CONTENT_W - 125 * mm], styles, status_col=2))
        else:
            story.append(Paragraph("No risks identified from current project records.", styles["small"]))
        story.append(Paragraph("<b>Dependencies:</b> " + _safe("; ".join(rd.dependencies)), styles["body"]))

        story.extend(_section_heading("12", "Final Consolidated Project Brief", styles))
        fb = report.final_project_brief
        brief_rows = [
            [Paragraph("Overview", styles["cell_bold"]), Paragraph(_safe(fb.project_overview, max_len=240), styles["cell"])],
            [Paragraph("Confirmed Scope", styles["cell_bold"]), Paragraph(_safe("; ".join(fb.confirmed_scope)), styles["cell"])],
            [Paragraph("Features & Modules", styles["cell_bold"]), Paragraph(_safe("; ".join(dict.fromkeys([*fb.features, *fb.modules]))), styles["cell"])],
            [Paragraph("Deliverables", styles["cell_bold"]), Paragraph(_safe("; ".join(fb.deliverables)), styles["cell"])],
            [Paragraph("Technical & Constraints", styles["cell_bold"]), Paragraph(_safe("; ".join([*fb.technical_requirements, *fb.constraints])), styles["cell"])],
            [Paragraph("Acceptance Criteria", styles["cell_bold"]), Paragraph(_safe("; ".join(fb.acceptance_criteria)), styles["cell"])],
            [Paragraph("Timeline", styles["cell_bold"]), Paragraph(_safe(fb.timeline), styles["cell"])],
            [Paragraph("Responsibilities", styles["cell_bold"]), Paragraph(_safe(f"Client: {', '.join(fb.responsibilities_client)} | Team: {', '.join(fb.responsibilities_team)}"), styles["cell"])],
            [Paragraph("Unresolved Decisions", styles["cell_bold"]), Paragraph(_safe("; ".join(fb.unresolved_decisions)), styles["cell"])],
        ]
        story.append(_styled_table(["Brief Section", "Confirmed Details / To Be Confirmed"], brief_rows, [40 * mm, CONTENT_W - 40 * mm], styles))

        story.extend(_section_heading("13", "Pending Decisions & Next Actions", styles))
        dec_rows = []
        for d in report.conversation_analysis.confirmed_decisions:
            dec_rows.append([_badge_cell("confirmed", styles), Paragraph(_safe(d.topic), styles["cell_bold"]), Paragraph(_safe(d.statement, max_len=140), styles["cell"])])
        for d in report.conversation_analysis.unresolved_decisions:
            dec_rows.append([_badge_cell("unresolved", styles), Paragraph(_safe(d.topic), styles["cell_bold"]), Paragraph(_safe(d.statement, max_len=140), styles["cell"])])
        if dec_rows:
            story.append(_styled_table(["Status", "Topic", "Decision Statement"], dec_rows, [21 * mm, 32 * mm, CONTENT_W - 53 * mm], styles, status_col=0))
        else:
            story.append(Paragraph("No decisions recorded yet.", styles["small"]))

        story.append(Paragraph("Recommended Next Actions", styles["h2"]))
        story.append(_bullet_grid(report.next_actions, styles, cols=2 if len(report.next_actions) > 2 else 1))

        def _canvas_factory(*args, **kwargs):
            return _NumberedCanvas(
                *args,
                project_name=report.project_name,
                version=report.version,
                **kwargs,
            )

        doc.build(story, canvasmaker=_canvas_factory)
        return buf.getvalue()
    except Exception as exc:
        logger.exception("PDF generation failed: %s", type(exc).__name__)
        raise PDFGenerationError(
            "Unable to render the PDF project report. Please try regenerating the report."
        ) from exc
