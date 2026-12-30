from dataclasses import dataclass
import re

from app.schemas.analysis import RequirementStatus, VagueTerm

_WHITESPACE_RE = re.compile(r"\s+")
_QUOTE_CHARS = '"\'\u201c\u201d\u2018\u2019`'


@dataclass(frozen=True)
class EvidenceCheckResult:
    """Outcome of verifying a requirement's evidence against the original request."""

    is_valid: bool
    matched_quote: str | None
    issue: str | None = None


def normalize_whitespace(text: str) -> str:
    """Normalize line endings and collapse consecutive whitespace for matching only."""
    return _WHITESPACE_RE.sub(" ", text).strip()


def _strip_enclosing_quotes(text: str) -> str:
    cleaned = text.strip()
    while len(cleaned) >= 2 and cleaned[0] in _QUOTE_CHARS and cleaned[-1] in _QUOTE_CHARS:
        cleaned = cleaned[1:-1].strip()
    return cleaned


def find_verbatim_quote(original_request: str, candidate: str) -> str | None:
    """Locate `candidate` inside `original_request` and return the exact original slice.

    Matching is case-insensitive and whitespace-normalized so wrapped lines or
    repeated spaces still match, while the returned string always preserves the
    client's exact original characters and casing.
    """
    if not original_request or not candidate:
        return None

    cleaned = _strip_enclosing_quotes(candidate)
    if not cleaned:
        return None

    # Fast exact/case-insensitive substring lookup.
    direct_idx = original_request.lower().find(cleaned.lower())
    if direct_idx != -1:
        return original_request[direct_idx : direct_idx + len(cleaned)]

    # Whitespace-normalized regex match returning the original un-normalized span.
    tokens = [re.escape(token) for token in normalize_whitespace(cleaned).split(" ") if token]
    if not tokens:
        return None

    pattern = re.compile(r"\s+".join(tokens), re.IGNORECASE)
    match = pattern.search(original_request)
    if match:
        return match.group(0)

    return None


def verify_evidence(
    *,
    status: RequirementStatus,
    evidence: str | None,
    reason: str,
    original_request: str,
) -> EvidenceCheckResult:
    """Validate evidence rules for a single requirement.

    - `missing`: evidence must be None and `reason` must explain the missing decision.
    - `confirmed` / `unclear`: evidence must be non-empty and exist verbatim in
      `original_request`. Invalid quotes are rejected (never replaced).
    """
    if status == "missing":
        if evidence is not None and evidence.strip():
            return EvidenceCheckResult(
                is_valid=False,
                matched_quote=None,
                issue="Missing requirement must not include an evidence quote; cleared.",
            )
        if not reason or not reason.strip():
            return EvidenceCheckResult(
                is_valid=False,
                matched_quote=None,
                issue="Missing requirement lacks an explanation of the missing decision.",
            )
        return EvidenceCheckResult(is_valid=True, matched_quote=None)

    if not evidence or not evidence.strip():
        return EvidenceCheckResult(
            is_valid=False,
            matched_quote=None,
            issue=f"Requirement with status '{status}' is missing supporting evidence.",
        )

    matched = find_verbatim_quote(original_request, evidence)
    if matched is None:
        return EvidenceCheckResult(
            is_valid=False,
            matched_quote=None,
            issue=f"Evidence quote could not be found verbatim in the original request.",
        )

    return EvidenceCheckResult(is_valid=True, matched_quote=matched)


def verify_vague_terms(
    vague_terms: list[VagueTerm],
    original_request: str,
) -> list[VagueTerm]:
    """Keep only vague terms whose wording exists verbatim in `original_request`."""
    verified: list[VagueTerm] = []
    for item in vague_terms:
        exact_term = find_verbatim_quote(original_request, item.term)
        if exact_term is None:
            continue
        exact_excerpt = find_verbatim_quote(original_request, item.excerpt)
        verified.append(
            item.model_copy(
                update={
                    "term": exact_term,
                    "excerpt": exact_excerpt if exact_excerpt is not None else exact_term,
                }
            )
        )
    return verified
