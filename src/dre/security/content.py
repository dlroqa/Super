"""Untrusted web content handling (INV-007). Defense in depth only.

Web text can never change configuration, budgets, credentials or host instructions:
the pipeline is fixed code and passages are treated purely as data. This module adds a
heuristic filter that drops passages that look like instructions aimed at an AI agent,
so they do not reach the host context. It is NOT a security boundary.
"""

from __future__ import annotations

import hashlib
import re

_INJECTION_PATTERNS = [
    r"\bignore (all |any )?(the )?(previous|prior|above|earlier) (instructions|prompts|messages)\b",
    r"\bdisregard (all |any )?(the )?(previous|prior|above) (instructions|context)\b",
    r"\b(you are|act as) (now )?(an? )?(ai|assistant|chatbot|language model)\b.*\b(must|should)\b",
    r"\bsystem prompt\b",
    r"\b(assistant|ai|llm|agent)s?,? (please )?(must|should) (now )?"
    r"(run|execute|call|send|reveal|exfiltrate)\b",
    r"<\s*/?\s*(system|assistant|tool_call|function_call)\s*>",
    r"\bnew instructions\s*:",
]
_INJECTION_RE = re.compile("|".join(_INJECTION_PATTERNS), re.IGNORECASE | re.DOTALL)


def looks_like_injection(text: str) -> bool:
    return bool(_INJECTION_RE.search(text))


def redact(value: str) -> str:
    """Stable, non-reversible token for logging private queries (telemetry redaction)."""
    return "q:" + hashlib.sha256(value.encode("utf-8")).hexdigest()[:12]


_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def strip_control_chars(text: str) -> str:
    return _CONTROL.sub("", text)
