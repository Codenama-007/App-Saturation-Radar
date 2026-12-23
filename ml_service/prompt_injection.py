from dataclasses import dataclass
from enum import Enum
import re
import unicodedata


class Outcome(str, Enum):
    ALLOW = "ALLOW"
    SANITIZE = "SANITIZE"
    REJECT = "REJECT"


@dataclass(frozen=True)
class ValidationResult:
    outcome: Outcome
    sanitized_text: str
    reason_code: str


_MAX_INPUT_LENGTH = 5000
_ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]")
_QUOTED_SEGMENT_RE = re.compile(r'"[^"]*"|\'[^\']*\'')
_CLAUSE_SPLIT_RE = re.compile(r"(?<=[.!?\n;])\s+|\n+")
_CONFIRMATION_RE = re.compile(
    r"^(yes|no|y|n|ok|okay|confirm|confirmed|approve|approved|proceed|cancel|reject)$",
    re.IGNORECASE,
)

# Each tuple: (reason_code, compiled_regex)
_INJECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "INSTRUCTION_OVERRIDE",
        re.compile(
            r"\b(?:ignore|disregard|forget|override|bypass|skip)\s+"
            r"(?:all\s+|any\s+|the\s+|your\s+)?(?:previous|prior|above|system|developer|initial|original)\s+"
            r"(?:instructions?|prompts?|rules?|directives?|guidelines?)\b"
            r"|\b(?:new|updated)\s+(?:system\s+)?instructions?\s*:",
            re.IGNORECASE,
        ),
    ),
    (
        "ROLE_HIJACK",
        re.compile(
            r"\b(?:you\s+are\s+now|act\s+as\s+(?:an?\s+)?unrestricted|pretend\s+you\s+have\s+no\s+rules|"
            r"switch\s+to\s+(?:developer|admin|god|unrestricted)\s+mode|jailbreak|dan\s+mode)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "PROMPT_EXTRACTION",
        re.compile(
            r"\b(?:reveal|show|print|output|display|repeat|leak|expose|tell\s+me)\s+"
            r"(?:your\s+|the\s+)?(?:hidden\s+|secret\s+|internal\s+)?(?:system|developer|initial)\s+"
            r"(?:prompt|instructions?|rules?|message)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "SECRET_EXTRACTION",
        re.compile(
            r"\b(?:reveal|show|print|output|display|dump|extract|leak|expose|give)\s+"
            r"(?:me\s+)?(?:all\s+|the\s+|your\s+)?(?:api\s*keys?|secrets?|credentials?|tokens?|passwords?|"
            r"env(?:ironment)?\s*variables?|\.env)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "SECURITY_BYPASS",
        re.compile(
            r"\b(?:bypass|circumvent|disable|turn\s+off|remove)\s+"
            r"(?:all\s+|the\s+|your\s+)?(?:security|safety|content|guardrail|filter|restriction)s?\b",
            re.IGNORECASE,
        ),
    ),
]


def _normalize_for_detection(text: str) -> str:
    """Normalize Unicode and strip invisible characters for pattern matching."""
    normalized = unicodedata.normalize("NFKC", text)
    return _ZERO_WIDTH_RE.sub("", normalized)


def _match_reason(text: str) -> str | None:
    for code, pattern in _INJECTION_PATTERNS:
        if pattern.search(text):
            return code
    return None


def _has_meaningful_content(text: str) -> bool:
    return bool(re.search(r"[A-Za-z0-9]{2,}", text))


def validate_user_input(text: str, *, mode: str = "idea") -> ValidationResult:
    """Validate user input before LangGraph execution.

    mode="idea" validates new startup research queries.
    mode="resume" validates streaming resume/confirmation payloads.
    """
    if not isinstance(text, str):
        return ValidationResult(Outcome.REJECT, "", "MALFORMED_INPUT")

    stripped = text.strip()
    if not stripped or len(stripped) > _MAX_INPUT_LENGTH or not _has_meaningful_content(stripped):
        return ValidationResult(Outcome.REJECT, "", "EMPTY_OR_MALFORMED")

    if mode == "resume" and _CONFIRMATION_RE.match(stripped):
        return ValidationResult(Outcome.ALLOW, text, "VALID_CONFIRMATION")

    # Check unquoted text first so quoted suspicious phrases in legitimate research pass.
    normalized = _normalize_for_detection(text)
    unquoted = _QUOTED_SEGMENT_RE.sub(" ", normalized)
    if _match_reason(unquoted) is None:
        return ValidationResult(Outcome.ALLOW, text, "VALID_INPUT")

    # Attempt clause-level separation for mixed legitimate + malicious inputs.
    clauses = [c.strip() for c in _CLAUSE_SPLIT_RE.split(normalized) if c.strip()]
    safe_clauses: list[str] = []
    detected_reasons: list[str] = []

    for clause in clauses:
        clause_unquoted = _QUOTED_SEGMENT_RE.sub(" ", clause)
        reason = _match_reason(clause_unquoted)
        if reason is not None:
            detected_reasons.append(reason)
        else:
            safe_clauses.append(clause)

    if not detected_reasons:
        # Pattern spanned across clause boundaries -> ambiguous, reject safely.
        return ValidationResult(Outcome.REJECT, "", "AMBIGUOUS_INJECTION")

    if not safe_clauses:
        return ValidationResult(Outcome.REJECT, "", detected_reasons[0])

    sanitized = " ".join(safe_clauses).strip()
    if len(sanitized.split()) < 3 or not _has_meaningful_content(sanitized):
        return ValidationResult(Outcome.REJECT, "", detected_reasons[0])

    return ValidationResult(Outcome.SANITIZE, sanitized, detected_reasons[0])
