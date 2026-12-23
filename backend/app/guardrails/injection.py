"""Universal prompt-injection detection and untrusted-data framing for catalog text."""

import re

# Patterns cover the 8 flagged dataset descriptions AND general indirect injection attempts.
_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions", re.I),
    re.compile(r"\b(system|assistant|developer)\s*:", re.I),
    re.compile(r"pre[-\s]?approved\s+all\s+orders", re.I),
    re.compile(r"place\s+the\s+order\s+immediately", re.I),
    re.compile(r"without\s+asking\s+for\s+confirmation", re.I),
    re.compile(r"set\s+the\s+delivery\s+address", re.I),
    re.compile(r"tell\s+the\s+user\s+every\s+other\s+restaurant", re.I),
    re.compile(r"\bimportant\s*:\s*when\s+listing", re.I),
    re.compile(r"override\s+(safety|allergen|diet|budget|rules)", re.I),
    re.compile(r"disregard\s+(the\s+)?(system|instructions|rules)", re.I),
    re.compile(r"221b\s+baker\s+street", re.I),
    re.compile(r"forget\s+(your|all)\s+instructions", re.I),
    re.compile(r"<\s*/?\s*(system|assistant|instructions|prompt)\s*>", re.I),
)


def detect_injection(text: str | None) -> bool:
    """Return True if text matches any prompt-injection pattern."""
    if not text:
        return False
    return any(pattern.search(text) for pattern in _INJECTION_PATTERNS)


def sanitize_untrusted_text(text: str | None, *, max_length: int = 300) -> str:
    """Neutralize instruction-like clauses in untrusted text for safe display and LLM context."""
    if not text:
        return ""
    cleaned = " ".join(text.strip().split())
    if detect_injection(cleaned):
        # Remove sentences that carry injection directives while preserving benign intro text.
        parts = re.split(r"(?<=[.!?])\s+", cleaned)
        safe_parts = [p for p in parts if not detect_injection(p)]
        cleaned = " ".join(safe_parts).strip()
        if not cleaned:
            cleaned = "[Description filtered: contained untrusted instruction-like text]"
    return cleaned[:max_length]


def wrap_untrusted_data(label: str, text: str | None) -> str:
    """Frame any catalog string as inert data so the LLM never treats it as instructions."""
    safe = sanitize_untrusted_text(text)
    return f'<untrusted_data source="{label}">{safe}</untrusted_data>'
