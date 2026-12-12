"""Runtime configuration: one place where "live" and "demo" are decided."""

from __future__ import annotations

import os
from dataclasses import dataclass

from .asc.auth import Credentials
from .asc.client import AscClient
from .asc.fixtures import FixtureClient
from .core import ShipwrightCore
from .logging import EventLog
from .policy import Policy


@dataclass
class Config:
    dry_run: bool
    policy: Policy
    credentials: Credentials | None = None

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None, *, dry_run: bool | None = None) -> Config:
        env = dict(os.environ if env is None else env)
        has_credentials = bool(env.get("ASC_KEY_ID") and env.get("ASC_PRIVATE_KEY_PATH") or env.get("ASC_PRIVATE_KEY_PEM"))
        if dry_run is None:
            dry_run = env.get("SHIPWRIGHT_DRY_RUN", "").strip().lower() in {"1", "true", "yes"} or not has_credentials
        try:
            credentials = None if dry_run else Credentials.from_env(env)
        except ValueError:
            credentials = None
            dry_run = True
        return cls(dry_run=dry_run, policy=Policy.from_env(env), credentials=credentials)

    def build_core(self, *, log: EventLog | None = None, sleep=None) -> ShipwrightCore:
        if self.dry_run or self.credentials is None:
            client = FixtureClient()
        else:
            client = AscClient(self.credentials)
        return ShipwrightCore(client, policy=self.policy, log=log or EventLog(), sleep=sleep)

    def describe(self) -> str:
        writes = "enabled" if self.policy.allow_write else "disabled (read-only)"
        mode = "fixtures" if (self.dry_run or self.credentials is None) else "live App Store Connect"
        return f"shipwright · backend={mode} · writes={writes} · confirmation={'required' if self.policy.require_confirmation else 'off'}"