"""Bounded IPC frames: a 4-byte big-endian length, then a UTF-8 JSON object.

JSON only: no pickle, no executable object deserialization (V04 §19). Both directions are
size-capped, and a frame that is too large, truncated or not a JSON object is an error.
"""

from __future__ import annotations

import json
from typing import Any, BinaryIO

MAX_REQUEST_BYTES = 24 * 1024 * 1024  # a document (base64 for binary formats) plus metadata
MAX_RESPONSE_BYTES = 12 * 1024 * 1024  # extracted text plus metadata


class FrameError(Exception):
    """Malformed, oversized or truncated frame."""


def encode(obj: dict[str, Any], max_bytes: int) -> bytes:
    data = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(data) > max_bytes:
        raise FrameError(f"frame too large ({len(data)} > {max_bytes})")
    return len(data).to_bytes(4, "big") + data


def decode(data: bytes) -> dict[str, Any]:
    try:
        obj = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise FrameError("frame is not UTF-8 JSON") from exc
    if not isinstance(obj, dict):
        raise FrameError("frame is not a JSON object")
    return obj


def read_frame_sync(stream: BinaryIO, max_bytes: int) -> dict[str, Any] | None:
    """Worker side. Returns None on a clean EOF before a frame starts."""
    head = stream.read(4)
    if not head:
        return None
    if len(head) != 4:
        raise FrameError("truncated frame header")
    n = int.from_bytes(head, "big")
    if n > max_bytes:
        raise FrameError("frame too large")
    data = stream.read(n)
    if len(data) != n:
        raise FrameError("truncated frame")
    return decode(data)
