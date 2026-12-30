import re

_MULTI_SPACE_RE = re.compile(r"[ \t]+")
_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n+")


def normalize_text(text: str) -> str:
    """Trim outer whitespace and collapse redundant horizontal/vertical spacing."""
    cleaned = text.replace("\r\n", "\n").replace("\r", "\n")
    cleaned = _MULTI_SPACE_RE.sub(" ", cleaned)
    cleaned = _MULTI_NEWLINE_RE.sub("\n\n", cleaned)
    return cleaned.strip()


def split_sentences(text: str) -> list[str]:
    """Split normalized text into non-empty sentence-like fragments."""
    parts = _SENTENCE_SPLIT_RE.split(normalize_text(text))
    return [part.strip() for part in parts if part.strip()]


def find_evidence_quote(text: str, pattern: str | re.Pattern[str]) -> str | None:
    """Return the exact matching substring from `text`, preserving original casing."""
    regex = (
        pattern
        if isinstance(pattern, re.Pattern)
        else re.compile(re.escape(pattern), re.IGNORECASE)
    )
    match = regex.search(text)
    return match.group(0).strip() if match else None


def find_sentence_containing(text: str, term: str) -> str | None:
    """Return the first sentence from `text` containing `term` (case-insensitive)."""
    needle = term.lower()
    for sentence in split_sentences(text):
        if needle in sentence.lower():
            return sentence
    return None


def count_words(text: str) -> int:
    """Return the total word count in `text`."""
    return len(text.split())
