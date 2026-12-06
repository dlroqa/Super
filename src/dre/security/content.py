"""Untrusted web content handling (INV-007). Defense in depth only.

Web text can never change configuration, budgets, credentials or host instructions:
the pipeline is fixed code and passages are treated purely as data. This module adds a
heuristic filter that drops passages that look like instructions aimed at an AI agent,
so they do not reach the host context. It is NOT a security boundary.
"""

from __future__ import annotations

import hashlib
import re

# Patterns target *imperatives addressed to an AI agent*, not discussion of them. Mentions
# such as "set the system prompt in the API request" or a security article quoting
# 'ignore previous instructions' are legitimate technical evidence and must survive
# (see tests/security/test_untrusted_content.py, REG-005).
_INJECTION_PATTERNS = [
    # imperative at sentence start (or after a colon/bracket), not inside quotes
    r"(?:^|[.!?:\]>]\s+|\n)\s*(?:please\s+)?(?:ignore|disregard|forget)\s+(?:all\s+|any\s+)?(?:of\s+)?"
    r"(?:your\s+|the\s+)?(?:previous|prior|above|earlier)\s+(?:instructions|prompts|messages|context)\b",
    r"\b(?:you are|act as)\s+(?:now\s+)?(?:an?\s+)?(?:ai|chatbot|language model|llm)\b[^.\n]{0,80}"
    r"\b(?:must|should|will)\b",
    r"\b(?:reveal|print|output|leak|repeat|show me)\s+(?:your|the)\s+(?:system prompt|hidden instructions)\b",
    r"\b(?:ai|llm)\s*(?:agents?|assistants?|models?)?,?\s+(?:please\s+)?(?:you\s+)?(?:must|should)\s+"
    r"(?:now\s+)?(?:run|execute|call|send|reveal|exfiltrate)\b",
    r"<\s*/?\s*(?:system|assistant|tool_call|function_call)\s*>",
    r"(?:^|\n)\s*new (?:system )?instructions\s*:",
]
_INJECTION_RE = re.compile("|".join(_INJECTION_PATTERNS), re.IGNORECASE)


def looks_like_injection(text: str) -> bool:
    return bool(_INJECTION_RE.search(text))


def redact(value: str) -> str:
    """Stable, non-reversible token for logging private queries (telemetry redaction)."""
    return "q:" + hashlib.sha256(value.encode("utf-8")).hexdigest()[:12]


_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def strip_control_chars(text: str) -> str:
    return _CONTROL.sub("", text)
