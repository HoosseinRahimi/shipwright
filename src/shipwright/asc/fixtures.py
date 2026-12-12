"""Fixture backend: a fake App Store Connect that runs offline.

Why it exists: nobody installs an MCP server for a language model that then asks
them for a private key before showing anything. ``shipwright --dry-run`` starts on
these fixtures, so the first 60 seconds produce a real release plan with zero
credentials and zero risk.
"""

from __future__ import annotations

import copy
import re

from ..errors import NotFound

_MISSING = object()


def _app(app_id: str, name: str, bundle: str) -> dict:
    return {"id": app_id, "type": "apps", "attributes": {"name": name, "bundleId": bundle, "sku": app_id[-6:]}}

def _version(version_id: str, version: str, state: str, build: str | None) -> dict:
    return {
        "id": version_id,
        "type": "appStoreVersions",
        "attributes": {
            "versionString": version,
            "appStoreState": state,
            "platform": "IOS",
            "createdDate": "2026-12-09T04:12:00Z",
        },
        "relationships": {"build": {"data": {"id": build, "type": "builds"} if build else None}},
    }

def _build(build_id: str, number: str, state: str, uploaded: str) -> dict:
    return {
        "id": build_id,
        "type": "builds",
        "attributes": {"version": number, "processingState": state, "uploadedDate": uploaded, "expired": False},
    }

def _loc(loc_id: str, locale: str, whats_new: str) -> dict:
    return {
        "id": loc_id,
        "type": "appStoreVersionLocalizations",
        "attributes": {"locale": locale, "whatsNew": whats_new, "keywords": "", "supportUrl": "https://example.com"},
    }


def default_state() -> dict:
    return {
        "apps": [
            _app("6500000001", "GlowScore", "com.example.glowscore"),
            _app("6500000002", "TidyMove", "com.example.tidymove"),
        ],
        "versions": {
            "6500000001": [
                _version("v-241", "2.4.1", "PREPARE_FOR_SUBMISSION", None),
                _version("v-240", "2.4.0", "READY_FOR_SALE", "b-2409"),
            ],
            "6500000002": [_version("v-110", "1.1.0", "PREPARE_FOR_SUBMISSION", None)],
        },
        "builds": {
            "6500000001": [
                _build("b-2411", "2411", "VALID", "2026-12-11T09:20:00Z"),
                _build("b-2410", "2410", "VALID", "2026-12-08T07:05:00Z"),
                _build("b-2409", "2409", "INVALID", "2026-12-02T11:40:00Z"),
            ],
            "6500000002": [_build("b-1101", "1101", "VALID", "2026-12-10T02:00:00Z")],
        },
        "localizations": {
            "v-241": [_loc("loc-en", "en-US", "Faster scoring, smaller download."), _loc("loc-zh", "zh-Hans", "优化评分速度。")],
            "v-240": [_loc("loc-en-240", "en-US", "Initial release.")],
            "v-110": [_loc("loc-en-110", "en-US", "Bug fixes.")],
        },
        "submissions": {},
        "next_submission": 1,
    }


class FixtureClient:
    mode = "fixtures"

    def __init__(self, state: dict | None = None) -> None:
        self.state = copy.deepcopy(state or default_state())
        self.writes: list[dict] = []

    # -- introspection ------------------------------------------------------
    def describe(self) -> str:
        return f"fixtures ({len(self.state['apps'])} apps)"

    # -- transport ----------------------------------------------------------
    def request(self, method: str, path: str, *, params: dict | None = None, json_body: dict | None = None) -> dict:
        path, query = _split(path)
        query.update(params or {})
        if method != "GET":
            self.writes.append({"method": method, "path": path, "body": json_body})
        return copy.deepcopy(self._route(method, path, query, json_body or {}))

    # -- routing ------------------------------------------------------------
    def _route(self, method: str, path: str, query: dict, body: dict) -> dict:
        if method == "GET" and path == "/v1/apps":
            return self._page(self.state["apps"], query)
        if m := re.fullmatch(r"/v1/apps/([^/]+)", path):
            return {"data": self._app(m.group(1))}
        if m := re.fullmatch(r"/v1/apps/([^/]+)/appStoreVersions", path):
            return self._page(self.state["versions"].get(m.group(1), []), query)
        if m := re.fullmatch(r"/v1/apps/([^/]+)/builds", path):
            builds = sorted(self.state["builds"].get(m.group(1), []), key=lambda b: b["attributes"]["uploadedDate"], reverse=True)
            return {"data": builds[: int(query.get("limit", 50))]}
        if m := re.fullmatch(r"/v1/appStoreVersions/([^/]+)/appStoreVersionLocalizations", path):
            return {"data": self.state["localizations"].get(m.group(1), [])}
        if method == "PATCH" and (m := re.fullmatch(r"/v1/appStoreVersions/([^/]+)", path)):
            return self._patch_version(m.group(1), body)
        if method == "PATCH" and (m := re.fullmatch(r"/v1/appStoreVersionLocalizations/([^/]+)", path)):
            return self._patch_localization(m.group(1), body)
        if method == "POST" and path == "/v1/reviewSubmissions":
            return self._create_submission(body)
        if method == "POST" and path == "/v1/reviewSubmissionItems":
            return {"data": {"id": "item-1", "type": "reviewSubmissionItems", "attributes": {}}}
        if method == "PATCH" and (m := re.fullmatch(r"/v1/reviewSubmissions/([^/]+)", path)):
            return self._submit_submission(m.group(1), body)
        raise NotFound(f"Fixture backend has no route for {method} {path}")

    @staticmethod
    def _page(items: list[dict], query: dict) -> dict:
        limit = int(query.get("limit", 200))
        return {"data": items[:limit], "links": {"next": None}, "meta": {"paging": {"total": len(items), "limit": limit}}}

    def _app(self, app_id: str) -> dict:
        for app in self.state["apps"]:
            if app["id"] == app_id:
                return app
        raise NotFound(f"No app with id {app_id}")

    def _patch_version(self, version_id: str, body: dict) -> dict:
        version = self._find_version(version_id)
        build_id = (
            body.get("data", {}).get("relationships", {}).get("build", {}).get("data", {}) or {}
        ).get("id")
        if build_id:
            version["relationships"]["build"]["data"] = {"id": build_id, "type": "builds"}
        return {"data": version}

    def _patch_localization(self, loc_id: str, body: dict) -> dict:
        for items in self.state["localizations"].values():
            for loc in items:
                if loc["id"] == loc_id:
                    loc["attributes"].update(body.get("data", {}).get("attributes", {}))
                    return {"data": loc}
        raise NotFound(f"No localization {loc_id}")

    def _create_submission(self, body: dict) -> dict:
        number = self.state["next_submission"]
        self.state["next_submission"] = number + 1
        submission_id = f"sub-{number:03d}"
        self.state["submissions"][submission_id] = {"id": submission_id, "state": "READY_FOR_SUBMISSION"}
        return {"data": {"id": submission_id, "type": "reviewSubmissions", "attributes": {"state": "READY_FOR_SUBMISSION"}}}

    def _submit_submission(self, submission_id: str, body: dict) -> dict:
        submission = self.state["submissions"].get(submission_id) or {}
        submitted = body.get("data", {}).get("attributes", {}).get("submitted")
        if submitted:
            submission["state"] = "WAITING_FOR_REVIEW"
            app_id = next(iter(self.state["versions"]))
            for version in self.state["versions"][app_id]:
                if version["attributes"]["appStoreState"] == "PREPARE_FOR_SUBMISSION":
                    version["attributes"]["appStoreState"] = "WAITING_FOR_REVIEW"
                    break
        return {"data": {"id": submission_id, "type": "reviewSubmissions", "attributes": {"state": submission.get("state", "UNKNOWN")}}}

    def _find_version(self, version_id: str) -> dict:
        for items in self.state["versions"].values():
            for version in items:
                if version["id"] == version_id:
                    return version
        raise NotFound(f"No version {version_id}")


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