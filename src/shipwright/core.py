"""Business logic, transport-agnostic.

The MCP tools are thin wrappers over this class; the eval harness drives the same
class with a fake backend. That is what makes the guardrails testable: one code
path, two ways in.
"""

from __future__ import annotations

import random
from dataclasses import asdict, dataclass

from .asc import endpoints as ep
from .errors import (
    Conflict,
    NetworkError,
    NotFound,
    RateLimited,
    Timeout,
    ValidationFailed,
)
from .logging import EventLog
from .policy import Policy

EDITABLE = "PREPARE_FOR_SUBMISSION"

_STATE_GUIDE: dict[str, tuple[str, str]] = {
    EDITABLE: ("Editable, not submitted yet", "Attach a build, set release notes, then submit for review."),
    "WAITING_FOR_REVIEW": ("Waiting for review", "Nothing to do. Review usually starts within 24-48h."),
    "IN_REVIEW": ("In review", "Nothing to do. Apple is reviewing."),
    "PENDING_DEVELOPER_RELEASE": ("Approved, held for manual release", "Release it from App Store Connect when ready."),
    "PROCESSING_FOR_APP_STORE": ("Processing for the App Store", "Nothing to do yet."),
    "READY_FOR_SALE": ("Live on the App Store", "Nothing to do."),
    "REJECTED": ("Rejected by App Review", "Open the Resolution Center, fix the cited guideline, resubmit."),
    "METADATA_REJECTED": ("Rejected on metadata", "Fix the metadata Apple flagged, then resubmit."),
    "INVALID_BINARY": ("Binary invalid", "Upload a new build; this one will not pass."),
    "DEVELOPER_REMOVED_FROM_SALE": ("Removed from sale", "Put it back on sale if this was not intentional."),
}


@dataclass
class ReleasePlan:
    app_id: str
    app_name: str
    bundle_id: str
    version_id: str
    marketing_version: str
    version_state: str
    build_id: str | None
    build_number: str | None
    release_notes: str | None
    locale: str
    steps: list[dict]
    risk: str

    def to_dict(self) -> dict:
        return asdict(self)

    def summary(self) -> str:
        lines = [
            f"Release plan — {self.app_name} ({self.bundle_id})",
            f"  app id            : {self.app_id}",
            f"  marketing version : {self.marketing_version}  [{self.version_state}]",
            f"  build             : {self.build_number or '(none attached)'}",
            f"  risk              : {self.risk}",
            "",
            "Steps:",
        ]
        if not self.steps:
            lines.append("  (nothing to change — already in the desired state)")
        for index, step in enumerate(self.steps, 1):
            lines.append(f"  {index}. {step['action']} — {step['detail']}  (~{step.get('writes', 0)} write)")
        lines += ["", "Nothing has been changed. Call apply_release with confirm=true to execute."]
        return "\n".join(lines)


class ShipwrightCore:
    def __init__(
        self,
        client,
        *,
        policy: Policy | None = None,
        log: EventLog | None = None,
        sleep=None,
        rng: random.Random | None = None,
    ) -> None:
        import time as _time

        self.client = client
        self.policy = policy or Policy()
        self.log = log or EventLog()
        self.sleep = sleep or _time.sleep
        self._rng = rng or random.Random(7)
        self.counters = {"requests": 0, "retries": 0, "writes": 0}

    # -- reads --------------------------------------------------------------
    def list_apps(self) -> list[dict]:
        apps = self._collect(ep.APPS, {"limit": 200})
        return [
            {
                "id": app["id"],
                "name": app.get("attributes", {}).get("name"),
                "bundle_id": app.get("attributes", {}).get("bundleId"),
            }
            for app in apps
        ]

    def get_app(self, app_id: str) -> dict:
        data = self._request("GET", ep.APPS + f"/{app_id}")
        app = data.get("data", {})
        if not app:
            raise NotFound(f"No app with id {app_id}", hint="Call list_apps to get a valid app id.")
        return {"id": app["id"], **app.get("attributes", {})}

    def list_versions(self, app_id: str) -> list[dict]:
        versions = self._collect(ep.APP_VERSIONS.format(app_id=app_id), {"limit": 50, "include": "build"})
        return [
            {
                "id": v["id"],
                "version": v.get("attributes", {}).get("versionString"),
                "state": v.get("attributes", {}).get("appStoreState"),
                "build_id": _rel_id(v, "build"),
            }
            for v in versions
        ]

    def list_builds(self, app_id: str, limit: int = 5) -> list[dict]:
        limit = max(1, min(int(limit), 50))
        data = self._request("GET", ep.APP_BUILDS.format(app_id=app_id), params={"limit": limit, "sort": "-uploadedDate"})
        builds = data.get("data", [])[:limit]
        return [
            {
                "id": b["id"],
                "number": b.get("attributes", {}).get("version"),
                "state": b.get("attributes", {}).get("processingState"),
                "uploaded_at": b.get("attributes", {}).get("uploadedDate"),
                "expired": b.get("attributes", {}).get("expired", False),
            }
            for b in builds
        ]

    def get_review_status(self, app_id: str, marketing_version: str | None = None) -> dict:
        app = self.get_app(app_id)
        version = self._pick_version(app_id, marketing_version)
        state = version["state"]
        human, next_step = _STATE_GUIDE.get(state, (state, "Unknown state. Check App Store Connect."))
        return {
            "app_id": app_id,
            "app_name": app.get("name"),
            "version": version["version"],
            "state": state,
            "summary": human,
            "next_step": next_step,
            "has_build": bool(version["build_id"]),
            "resolution_center": ep.RESOLUTION_CENTER.format(app_id=app_id),
        }

    # -- planning -----------------------------------------------------------
    def prepare_release(
        self,
        app_id: str,
        *,
        build_number: str | None = None,
        marketing_version: str | None = None,
        release_notes: str | None = None,
        locale: str = "en-US",
    ) -> ReleasePlan:
        app = self.get_app(app_id)
        version = self._pick_version(app_id, marketing_version)
        if version["state"] != EDITABLE:
            human, next_step = _STATE_GUIDE.get(version["state"], (version["state"], ""))
            raise Conflict(
                f"Version {version['version']} is in state {version['state']} ({human}); it cannot be edited.",
                hint=next_step or "Pick a version in PREPARE_FOR_SUBMISSION, or create a new version in App Store Connect.",
            )

        builds = self.list_builds(app_id, limit=50)
        build = self._pick_build(builds, build_number)

        steps: list[dict] = []
        if version["build_id"] == build["id"]:
            steps.append({"action": "attach_build", "detail": f"build {build['number']} already attached — skip", "writes": 0})
        else:
            steps.append(
                {
                    "action": "attach_build",
                    "detail": f"attach build {build['number']} ({build['id']}) to {version['version']}",
                    "writes": 1,
                }
            )

        current_notes = self._localization_notes(version["id"], locale)
        if release_notes and release_notes.strip() and release_notes.strip() != (current_notes or "").strip():
            steps.append(
                {
                    "action": "update_release_notes",
                    "detail": f"set What's New for {locale} ({len(release_notes)} chars)",
                    "writes": 1,
                }
            )

        risk = "medium" if version["build_id"] else "low"
        plan = ReleasePlan(
            app_id=app_id,
            app_name=app.get("name") or "",
            bundle_id=app.get("bundleId") or "",
            version_id=version["id"],
            marketing_version=version["version"],
            version_state=version["state"],
            build_id=build["id"],
            build_number=build["number"],
            release_notes=release_notes,
            locale=locale,
            steps=steps,
            risk=risk,
        )
        self.log.emit("plan.created", app_id=app_id, version=version["version"], build=build["number"], steps=len(steps), risk=risk)
        return plan

    # -- writes -------------------------------------------------------------
    def apply_release(
        self,
        app_id: str,
        *,
        build_number: str | None = None,
        marketing_version: str | None = None,
        release_notes: str | None = None,
        locale: str = "en-US",
        confirm: bool = False,
    ) -> dict:
        self.policy.gate_write("apply_release", confirm)
        plan = self.prepare_release(
            app_id,
            build_number=build_number,
            marketing_version=marketing_version,
            release_notes=release_notes,
            locale=locale,
        )

        changed: list[str] = []
        skipped: list[str] = []

        if plan.steps and plan.steps[0]["action"] == "attach_build" and plan.steps[0]["writes"] == 0:
            skipped.append("attach_build")
        else:
            self._request(
                "PATCH",
                ep.VERSION.format(version_id=plan.version_id),
                json_body={
                    "data": {
                        "type": "appStoreVersions",
                        "id": plan.version_id,
                        "relationships": {"build": {"data": {"type": "builds", "id": plan.build_id}}},
                    }
                },
            )
            changed.append("attach_build")

        if any(step["action"] == "update_release_notes" for step in plan.steps):
            localization_id = self._localization_id(plan.version_id, locale)
            self._request(
                "PATCH",
                ep.LOCALIZATION.format(localization_id=localization_id),
                json_body={
                    "data": {
                        "type": "appStoreVersionLocalizations",
                        "id": localization_id,
                        "attributes": {"whatsNew": release_notes},
                    }
                },
            )
            changed.append("update_release_notes")
        elif release_notes:
            skipped.append("update_release_notes")

        result = {
            "ok": True,
            "app_id": app_id,
            "version": plan.marketing_version,
            "changed": changed,
            "skipped": skipped,
            "writes": len(changed),
            "next": "Call submit_for_review with confirm=true when the plan looks right.",
        }
        self.log.emit("release.applied", app_id=app_id, changed=changed, skipped=skipped)
        return result

    def submit_for_review(self, app_id: str, *, marketing_version: str | None = None, confirm: bool = False) -> dict:
        self.policy.gate_write("submit_for_review", confirm)
        version = self._pick_version(app_id, marketing_version)

        if version["state"] != EDITABLE:
            human, next_step = _STATE_GUIDE.get(version["state"], (version["state"], ""))
            raise Conflict(
                f"Version {version['version']} is {version['state']} ({human}); it cannot be submitted again.",
                hint=next_step or "Check the current review status first.",
            )
        if not version["build_id"]:
            raise Conflict(
                f"Version {version['version']} has no build attached.",
                hint="Run apply_release first, then wait for the build to finish processing.",
            )

        submission = self._request(
            "POST",
            ep.REVIEW_SUBMISSIONS,
            json_body={
                "data": {
                    "type": "reviewSubmissions",
                    "attributes": {"platform": "IOS"},
                    "relationships": {"app": {"data": {"type": "apps", "id": app_id}}},
                }
            },
        )
        submission_id = submission.get("data", {}).get("id")
        if not submission_id:
            raise ValidationFailed("App Store Connect accepted the submission but returned no id.")

        self._request(
            "POST",
            ep.REVIEW_SUBMISSION_ITEMS,
            json_body={
                "data": {
                    "type": "reviewSubmissionItems",
                    "relationships": {
                        "reviewSubmission": {"data": {"type": "reviewSubmissions", "id": submission_id}},
                        "appStoreVersion": {"data": {"type": "appStoreVersions", "id": version["id"]}},
                    },
                }
            },
        )
        final = self._request(
            "PATCH",
            ep.REVIEW_SUBMISSION.format(submission_id=submission_id),
            json_body={"data": {"type": "reviewSubmissions", "id": submission_id, "attributes": {"submitted": True}}},
        )
        state = final.get("data", {}).get("attributes", {}).get("state", "WAITING_FOR_REVIEW")
        self.log.emit("submission.created", app_id=app_id, version=version["version"], submission_id=submission_id)
        return {
            "ok": True,
            "submission_id": submission_id,
            "version": version["version"],
            "state": state,
            "writes": 3,
            "next": "Call get_review_status to follow progress.",
        }

    # -- waiting ------------------------------------------------------------
    def wait_for_build(self, app_id: str, build_number: str, *, timeout_s: float | None = None, interval_s: float | None = None) -> dict:
        timeout = self.policy.poll_timeout_s if timeout_s is None else timeout_s
        interval = self.policy.poll_interval_s if interval_s is None else interval_s
        polls = 0
        elapsed = 0.0
        while True:
            polls += 1
            builds = self.list_builds(app_id, limit=50)
            match = next((b for b in builds if b["number"] == str(build_number)), None)
            if match is None:
                raise NotFound(
                    f"Build {build_number} not found for app {app_id}.",
                    hint="Builds appear a few minutes after upload. Check list_builds for the exact number.",
                )
            if match["state"] == "VALID":
                self.log.emit("build.ready", app_id=app_id, build=match["number"], polls=polls)
                return {"ok": True, "build": match, "polls": polls, "waited_s": round(elapsed, 3)}
            if match["state"] in {"INVALID", "FAILED"}:
                raise Conflict(
                    f"Build {build_number} finished with state {match['state']}.",
                    hint="Check the email from App Store Connect for the processing error, then upload a new build.",
                )
            if elapsed >= timeout:
                raise Timeout(
                    f"Build {build_number} still {match['state']} after {int(elapsed)}s.",
                    hint="Processing can take 10-30 minutes. Call wait_for_build again with a larger timeout.",
                )
            self.sleep(interval)
            elapsed += interval

    # -- internals ----------------------------------------------------------
    def _pick_version(self, app_id: str, marketing_version: str | None) -> dict:
        versions = self.list_versions(app_id)
        if not versions:
            raise NotFound(f"App {app_id} has no App Store versions yet.", hint="Create a version in App Store Connect first.")
        if marketing_version:
            for version in versions:
                if version["version"] == marketing_version:
                    return version
            available = ", ".join(v["version"] for v in versions)
            raise NotFound(f"No version {marketing_version}. Available: {available}.")
        editable = [v for v in versions if v["state"] == EDITABLE]
        if editable:
            return editable[0]
        return versions[0]

    @staticmethod
    def _pick_build(builds: list[dict], build_number: str | None) -> dict:
        if build_number:
            for build in builds:
                if build["number"] == str(build_number):
                    if build["state"] != "VALID":
                        raise Conflict(
                            f"Build {build_number} is {build['state']}, not VALID yet.",
                            hint="Call wait_for_build, then retry.",
                        )
                    return build
            latest = ", ".join(b["number"] for b in builds[:5]) or "(none)"
            raise NotFound(
                f"Build {build_number} not found.",
                hint=f"Recent builds: {latest}. Pick one of those, or wait for the upload to finish processing.",
            )
        for build in builds:
            if build["state"] == "VALID" and not build["expired"]:
                return build
        latest = ", ".join(f"{b['number']}({b['state']})" for b in builds[:5]) or "(none)"
        raise Conflict(
            "No processed build is available to attach.",
            hint=f"Wait for processing (state VALID). Recent builds: {latest}.",
        )

    def _localizations(self, version_id: str) -> list[dict]:
        return self._collect(ep.VERSION_LOCALIZATIONS.format(version_id=version_id), {"limit": 50})

    def _localization_notes(self, version_id: str, locale: str) -> str | None:
        for item in self._localizations(version_id):
            if item.get("attributes", {}).get("locale") == locale:
                return item.get("attributes", {}).get("whatsNew")
        return None

    def _localization_id(self, version_id: str, locale: str) -> str:
        for item in self._localizations(version_id):
            if item.get("attributes", {}).get("locale") == locale:
                return item["id"]
        raise NotFound(f"No localization for locale {locale} on version {version_id}.")

    def _collect(self, path: str, params: dict | None = None, *, max_pages: int = 10) -> list[dict]:
        items: list[dict] = []
        seen: set[str] = set()
        next_path: str | None = path
        next_params: dict | None = dict(params or {})
        for _ in range(max_pages):
            data = self._request("GET", next_path, params=next_params)
            for item in data.get("data", []):
                key = item.get("id")
                if key in seen:
                    continue
                seen.add(key)
                items.append(item)
            next_path = (data.get("links") or {}).get("next")
            if not next_path:
                break
            next_params = None
        return items

    def _request(self, method: str, path: str, *, params: dict | None = None, json_body: dict | None = None, idempotent: bool | None = None) -> dict:
        if idempotent is None:
            idempotent = method.upper() in {"GET", "PATCH", "PUT", "DELETE"}
        attempt = 0
        while True:
            attempt += 1
            self.counters["requests"] += 1
            if method.upper() != "GET":
                self.counters["writes"] += 1
            try:
                data = self.client.request(method, path, params=params, json_body=json_body)
                self.log.emit("asc.ok", method=method, path=_short(path), attempt=attempt)
                return data
            except (RateLimited, NetworkError) as exc:
                self.log.emit("asc.error", method=method, path=_short(path), attempt=attempt, code=exc.code)
                if not idempotent:
                    exc.hint = (
                        f"{method} is not retried automatically because it is not idempotent. "
                        "Check the current state with get_review_status before retrying, so you do not create a duplicate."
                    )
                    raise
                if attempt >= self.policy.max_attempts:
                    raise
                delay = self._backoff(attempt, getattr(exc, "retry_after", None))
                self.counters["retries"] += 1
                self.log.emit("asc.retry", method=method, path=_short(path), attempt=attempt, delay=round(delay, 3))
                self.sleep(delay)

    def _backoff(self, attempt: int, retry_after: float | None) -> float:
        if retry_after:
            return min(float(retry_after), self.policy.max_backoff)
        base = self.policy.base_backoff * (2 ** (attempt - 1))
        jitter = 0.5 + self._rng.random() * 0.5
        return min(base * jitter, self.policy.max_backoff)


def _short(path: str) -> str:
    return path.split("?")[0].replace("https://api.appstoreconnect.apple.com", "")


def _rel_id(resource: dict, name: str) -> str | None:
    relationship = (resource.get("relationships") or {}).get(name) or {}
    data = relationship.get("data") or {}
    return data.get("id")