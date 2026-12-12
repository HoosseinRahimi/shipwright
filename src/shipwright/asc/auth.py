"""App Store Connect API token (ES256 JWT, lifetime hard-capped at 20 minutes)."""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

import jwt  # PyJWT


@dataclass(frozen=True)
class Credentials:
    key_id: str
    issuer_id: str
    private_key_pem: str

    @classmethod
    def from_env(cls, env: dict[str, str]) -> Credentials:
        key_id = env.get("ASC_KEY_ID", "").strip()
        issuer_id = env.get("ASC_ISSUER_ID", "").strip()
        pem = env.get("ASC_PRIVATE_KEY_PEM", "").strip()
        key_path = env.get("ASC_PRIVATE_KEY_PATH", "").strip()

        if not pem and key_path:
            pem = Path(key_path).expanduser().read_text(encoding="utf-8")

        missing = [
            name
            for name, value in (("ASC_KEY_ID", key_id), ("ASC_ISSUER_ID", issuer_id), ("ASC_PRIVATE_KEY_PEM or ASC_PRIVATE_KEY_PATH", pem))
            if not value
        ]
        if missing:
            raise ValueError("Missing App Store Connect credentials: " + ", ".join(missing))
        return cls(key_id=key_id, issuer_id=issuer_id, private_key_pem=pem)

    def token(self, *, ttl: int = 600, now: float | None = None) -> str:
        issued_at = int(now if now is not None else time.time())
        payload = {
            "iss": self.issuer_id,
            "iat": issued_at,
            "exp": issued_at + min(ttl, 1200),
            "aud": "appstoreconnect-v1",
        }
        return jwt.encode(payload, self.private_key_pem, algorithm="ES256", headers={"kid": self.key_id})