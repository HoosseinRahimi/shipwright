"""CLI: ``shipwright demo`` shows the whole flow offline in about ten seconds."""

from __future__ import annotations

import argparse
import json
import sys

from .config import Config
from .errors import ShipwrightError
from .logging import EventLog
from .policy import Policy


def _demo() -> int:
    config = Config(dry_run=True, policy=Policy(allow_write=True, require_confirmation=True))
    log = EventLog()
    core = config.build_core(log=log, sleep=lambda _s: None)

    print(config.describe())
    print()
    apps = core.list_apps()
    print(f"Apps found: {len(apps)}")
    for app in apps:
        print(f"  - {app['name']:<12} {app['bundle_id']:<28} {app['id']}")
    app = apps[0]

    print()
    print(core.get_review_status(app["id"])["summary"])

    print()
    notes = "Faster scoring on older devices; 30% smaller download."
    plan = core.prepare_release(app["id"], release_notes=notes)
    print(plan.summary())

    print()
    print("--- Now pretend an over-eager model tries to write without asking ---")
    try:
        core.apply_release(app["id"], confirm=False)
    except ShipwrightError as exc:
        print(json.dumps(exc.to_dict(), indent=2))

    print()
    print("--- The user says yes ---")
    print(json.dumps(core.apply_release(app["id"], release_notes=notes, confirm=True), indent=2))

    print()
    print("--- Same call again: idempotent, nothing changes ---")
    print(json.dumps(core.apply_release(app["id"], release_notes=notes, confirm=True), indent=2))

    print()
    print("Event log:")
    for event in log.events:
        print(" ", json.dumps(event, ensure_ascii=False))
    return 0


def _doctor() -> int:
    config = Config.from_env()
    print(config.describe())
    if config.dry_run:
        print("backend: offline fixtures (no credentials found, or SHIPWRIGHT_DRY_RUN is set)")
        print("to go live: export ASC_KEY_ID, ASC_ISSUER_ID, ASC_PRIVATE_KEY_PATH and SHIPWRIGHT_ALLOW_WRITE=1")
    else:
        print("backend: live App Store Connect")
        apps = config.build_core().list_apps()
        print(f"reachable: yes, {len(apps)} apps visible")
    return 0


def _tools() -> int:
    import asyncio
    import inspect

    from .server import mcp

    manager = getattr(mcp, "_tool_manager", None)
    data = manager.get_tools() if manager is not None and hasattr(manager, "get_tools") else mcp.list_tools()
    if inspect.isawaitable(data):
        data = asyncio.run(data)
    tools = list(data.values()) if isinstance(data, dict) else list(data)
    for tool in tools:
        first_line = (tool.description or "").splitlines()[0] if tool.description else ""
        print(f"{tool.name:<20} {first_line}")
    return 0


def _serve() -> int:
    from .server import main as serve

    serve()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="shipwright", description="Ship iOS releases from an AI agent.")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("demo", help="run the full flow against offline fixtures")
    sub.add_parser("doctor", help="show backend and credential status")
    sub.add_parser("tools", help="list registered MCP tools")
    sub.add_parser("serve", help="run the MCP server on stdio")
    args = parser.parse_args(argv)

    if args.command in (None, "demo"):
        return _demo()
    if args.command == "doctor":
        return _doctor()
    if args.command == "tools":
        return _tools()
    if args.command == "serve":
        return _serve()
    parser.print_help(sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())