"""Guardrail policy.

Three independent switches, because "an agent can submit my app to review" is a
sentence that should require more than one accident to become true:

1. ``allow_write``      – off by default. Read-only unless the human opts in.
2. ``require_confirmation`` – every write tool takes ``confirm``; a model cannot
   invent it, it has to come from the conversation.
3. ``max_attempts``     – bounded retries, and writes are not retried blindly.
"""

from __future__ import annotations

from dataclasses import dataclass

from .errors import ConfirmationRequired, PolicyDenied


@dataclass(frozen=True)
class Policy:
    allow_write: bool = False
    require_confirmation: bool = True
    max_attempts: int = 3
    base_backoff: float = 0.5
    max_backoff: float = 8.0
    poll_timeout_s: float = 900.0
    poll_interval_s: float = 10.0

    def gate_write(self, action: str, confirm: bool) -> None:
        if not self.allow_write:
            raise PolicyDenied(action)
        if self.require_confirmation and not confirm:
            raise ConfirmationRequired(action)

    @classmethod
    def from_env(cls, env: dict[str, str]) -> Policy:
        def flag(name: str, default: bool) -> bool:
            raw = env.get(name)
            if raw is None:
                return default
            return raw.strip().lower() in {"1", "true", "yes", "on"}

        return cls(
            allow_write=flag("SHIPWRIGHT_ALLOW_WRITE", False),
            require_confirmation=flag("SHIPWRIGHT_REQUIRE_CONFIRMATION", True),
            max_attempts=int(env.get("SHIPWRIGHT_MAX_ATTEMPTS", "3")),
            poll_timeout_s=float(env.get("SHIPWRIGHT_POLL_TIMEOUT", "900")),
            poll_interval_s=float(env.get("SHIPWRIGHT_POLL_INTERVAL", "10")),
        )