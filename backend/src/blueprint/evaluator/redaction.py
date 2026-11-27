from __future__ import annotations

import re

_PATTERNS = (
    (re.compile(r"AIza[A-Za-z0-9_-]{10,}"), "[REDACTED_GEMINI_KEY]"),
    (re.compile(r"sk-[A-Za-z0-9_-]{10,}"), "[REDACTED_OPENAI_KEY]"),
    (re.compile(r"(key=)[^&\s\"']+"), r"\1[REDACTED]"),
    (re.compile(r"(Bearer\s+)[A-Za-z0-9._-]+", re.IGNORECASE), r"\1[REDACTED]"),
)


def redact_secrets(text: str) -> str:
    """Scrub API keys and bearer tokens from logs, errors, and persisted artifacts."""
    out = text
    for pattern, repl in _PATTERNS:
        out = pattern.sub(repl, out)
    return out
