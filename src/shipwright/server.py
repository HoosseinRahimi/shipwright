"""MCP surface.

Every tool here is a thin wrapper over ``ShipwrightCore``. Tool docstrings are
prompt engineering: they tell the model when to call, what it costs, and that
writes need a human.
"""

from __future__ import annotations

import functools
import sys

from fastmcp import FastMCP

from . import __version__
from .config import Config
from .core import ShipwrightCore
from .errors import ShipwrightError

mcp = FastMCP(
    name="shipwright",
    version=__version__,
    instructions=(
        "Shipwright ships iOS releases through App Store Connect.\n"
        "Safe order: get_review_status -> list_builds -> prepare_release -> (show the plan to the user) "
        "-> apply_release(confirm=true only after the user says yes) -> submit_for_review(confirm=true).\n"
        "Read tools never mutate anything. Write tools are refused unless the user has enabled writes "
        "AND you pass confirm=true. Never set confirm=true on your own initiative."
    ),
)

CONFIG = Config.from_env()
CORE: ShipwrightCore = CONFIG.build_core()


def guarded(fn):
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except ShipwrightError as exc:
            return exc.to_dict()

    return wrapper


# -- diagnostics ------------------------------------------------------------
@mcp.tool
@guarded
def check_setup() -> dict:
    """Report which backend is active, whether writes are allowed, and the tool call counters.

    Call this first when something behaves unexpectedly (wrong app, refused write,
    authentication error). It tells you if you are on live App Store Connect or on
    the offline fixture backend.
    """
    return {
        "ok": True,
        "backend": "fixtures" if CONFIG.dry_run or CONFIG.credentials is None else "live",
        "writes_enabled": CONFIG.policy.allow_write,
        "confirmation_required": CONFIG.policy.require_confirmation,
        "max_attempts": CONFIG.policy.max_attempts,
        "counters": CORE.counters,
    }


# -- reads ------------------------------------------------------------------
@mcp.tool
@guarded
def list_apps() -> dict:
    """List the apps in this App Store Connect account (id, name, bundle id).

    Start here when the user names an app but you do not have its app id.
    """
    return {"ok": True, "apps": CORE.list_apps()}


@mcp.tool
@guarded
def get_review_status(app_id: str, marketing_version: str | None = None) -> dict:
    """Get the App Store review state of a version and the single next action.

    Read-only. Use this before and after submitting, and whenever the user asks
    "what is the status of <app>".
    """
    return {"ok": True, **CORE.get_review_status(app_id, marketing_version)}


@mcp.tool
@guarded
def list_builds(app_id: str, limit: int = 5) -> dict:
    """List recent builds for an app, newest first, with processing state.

    A build is only attachable when state is VALID. If the newest build is
    PROCESSING, call wait_for_build instead of retrying blindly.
    """
    return {"ok": True, "builds": CORE.list_builds(app_id, limit)}


@mcp.tool
@guarded
def prepare_release(
    app_id: str,
    build_number: str | None = None,
    marketing_version: str | None = None,
    release_notes: str | None = None,
    locale: str = "en-US",
) -> dict:
    """Build a release plan without changing anything.

    Returns the exact steps that would run: which build gets attached to which
    version, and whether What's New would change. Always call this and show the
    plan to the user before apply_release.
    """
    plan = CORE.prepare_release(
        app_id,
        build_number=build_number,
        marketing_version=marketing_version,
        release_notes=release_notes,
        locale=locale,
    )
    return {"ok": True, "plan": plan.to_dict(), "summary": plan.summary()}


# -- writes -----------------------------------------------------------------
@mcp.tool
@guarded
def apply_release(
    app_id: str,
    build_number: str | None = None,
    marketing_version: str | None = None,
    release_notes: str | None = None,
    locale: str = "en-US",
    confirm: bool = False,
) -> dict:
    """Attach the build and update What's New. WRITES to App Store Connect.

    Requires confirm=true, which must come from the user, not from you. Safe to
    call twice: steps that are already in the target state are skipped, so a retry
    does not create a duplicate release.
    """
    return CORE.apply_release(
        app_id,
        build_number=build_number,
        marketing_version=marketing_version,
        release_notes=release_notes,
        locale=locale,
        confirm=confirm,
    )


@mcp.tool
@guarded
def submit_for_review(app_id: str, marketing_version: str | None = None, confirm: bool = False) -> dict:
    """Submit the version for App Review. IRREVERSIBLE until Apple responds.

    Requires confirm=true from the user. Preconditions checked for you: the
    version must be editable and must already have a VALID build attached.
    """
    return CORE.submit_for_review(app_id, marketing_version=marketing_version, confirm=confirm)


# -- waiting ----------------------------------------------------------------
@mcp.tool
@guarded
def wait_for_build(app_id: str, build_number: str, timeout_s: int = 900) -> dict:
    """Poll until a build finishes processing, or fail with a reason.

    Processing normally takes 5-30 minutes; do not poll with list_builds in a
    loop. Returns the build when state reaches VALID.
    """
    return CORE.wait_for_build(app_id, build_number, timeout_s=float(timeout_s))


def main() -> None:
    print(CONFIG.describe(), file=sys.stderr)
    mcp.run()


if __name__ == "__main__":
    main()