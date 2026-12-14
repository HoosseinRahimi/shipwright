"""A fault-injecting fake backend for the eval harness.

It wraps the offline fixture backend and adds the things that actually go wrong
in production: rate limits, flaky networks, expired keys, builds stuck in
PROCESSING, paginated responses with duplicates.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from shipwright.asc.fixtures import FixtureClient
from shipwright.errors import AuthError, Conflict, NetworkError, RateLimited


@dataclass
class Call:
    method: str
    path: str
    params: dict | None = None
    body: dict | None = None


class FakeASC(FixtureClient):
    def __init__(self, flags: dict | None = None, state: dict | None = None) -> None:
        super().__init__(state)
        self.flags = dict(flags or {})
        self.calls: list[Call] = []
        self._rate_left = int(self.flags.get("rate_limit_first", 0))
        self._network_left = int(self.flags.get("network_first", 0))
        self._build_polls = 0
        self._extra_app: dict | None = None
        self._apply_state_overrides()

    def _apply_state_overrides(self) -> None:
        state = self.flags.get("app0_version_state")
        if state:
            versions = self.state["versions"].get("6500000001", [])
            if versions:
                versions[0]["attributes"]["appStoreState"] = state

    def describe(self) -> str:
        return "fake-asc"

    def request(self, method: str, path: str, *, params: dict | None = None, json_body: dict | None = None) -> dict:
        self.calls.append(Call(method, path, params, json_body))

        if self.flags.get("auth_error"):
            raise AuthError()
        if self.flags.get("rate_limit_always"):
            raise RateLimited()
        if self.flags.get("rate_limit_on_post") and method == "POST":
            raise RateLimited()
        if self.flags.get("record_then_429") and method == "POST":
            # The server accepted the write and recorded it, but the response
            # was lost on the wire. A retry here would create a duplicate.
            super().request(method, path, params=params, json_body=json_body)
            raise RateLimited()
        if self._rate_left > 0:
            self._rate_left -= 1
            raise RateLimited()
        if self.flags.get("network_always"):
            raise NetworkError()
        if self._network_left > 0:
            self._network_left -= 1
            raise NetworkError()
        if self.flags.get("conflict_on_patch") and method == "PATCH":
            raise Conflict("State conflict: version is locked by another submission.")

        base, query = _split(path)
        if self.flags.get("paginate_apps") and method == "GET" and base == "/v1/apps":
            return self._paginated_apps(params or {}, query)

        response = super().request(method, path, params=params, json_body=json_body)

        if self.flags.get("build_processing_polls") and method == "GET" and re.fullmatch(r"/v1/apps/[^/]+/builds", base):
            self._build_polls += 1
            if self._build_polls <= int(self.flags["build_processing_polls"]):
                for build in response.get("data", []):
                    build["attributes"]["processingState"] = "PROCESSING"
        return response

    # -- helpers ------------------------------------------------------------
    def _paginated_apps(self, params: dict, query: dict) -> dict:
        first = self.state["apps"][0]
        second = self.state["apps"][1]
        if query.get("cursor") == "2":
            return {
                "data": [second, {"id": "6500000003", "type": "apps", "attributes": {"name": "HoldFast", "bundleId": "com.example.holdfast"}}],
                "links": {"next": None},
            }
        return {"data": [first, second], "links": {"next": "/v1/apps?cursor=2"}}

    def count(self, method: str | None = None) -> int:
        return sum(1 for call in self.calls if method is None or call.method == method)

    @property
    def write_count(self) -> int:
        return sum(1 for call in self.calls if call.method != "GET")


def _split(path: str) -> tuple[str, dict]:
    if "?" not in path:
        return path, {}
    base, raw = path.split("?", 1)
    query: dict[str, str] = {}
    for pair in raw.split("&"):
        if "=" in pair:
            key, value = pair.split("=", 1)
            query[key] = value
    return base, query
