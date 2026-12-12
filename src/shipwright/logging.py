"""Structured event log with secret redaction.

Agents debugging themselves need machine-readable events; users need to be able
to paste them into an issue without leaking a private key. So: JSON lines, and
every value passes through ``redact()`` on the way out.
"""

from __future__ import annotations

import json
import re
import time
from typing import Any

REDACTED = "[REDACTED]"

# Things that must never leave the process.
_SECRET_KEY_RE = re.compile(
    r"(private[_-]?key|api[_-]?key|token|secret|password|authorization|bearer)",
    re.IGNORECASE,
)
_PEM_RE = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----", re.DOTALL)
_JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b")
_LONG_B64_RE = re.compile(r"\b[A-Za-z0-9+/]{40,}={0,2}\b")


def redact_value(value: Any) -> Any:
    if isinstance(value, str):
        if _PEM_RE.search(value):
            return _PEM_RE.sub(REDACTED, value)
        value = _JWT_RE.sub(REDACTED, value)
        value = _LONG_B64_RE.sub(REDACTED, value)
        return value
    if isinstance(value, dict):
        return {k: (REDACTED if _SECRET_KEY_RE.search(str(k)) else redact_value(v)) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact_value(v) for v in value]
    return value


def redact(text: str) -> str:
    """Redact a free-form string (log line, formatted event)."""
    return redact_value(text)


class EventLog:
    """Append-only event log. ``events`` is what the eval harness asserts on."""

    def __init__(self, *, sink=None, clock=None) -> None:
        self.events: list[dict] = []
        self._sink = sink
        self._clock = clock or time.time

    def emit(self, event: str, **fields: Any) -> dict:
        record = {"ts": round(self._clock(), 3), "event": event}
        record.update(redact_value(fields))
        self.events.append(record)
        if self._sink is not None:
            self._sink(json.dumps(record, ensure_ascii=False))
        return record

    def names(self) -> list[str]:
        return [e["event"] for e in self.events]

    def dump(self) -> str:
        return "\n".join(json.dumps(e, ensure_ascii=False) for e in self.events)