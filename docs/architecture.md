# Architecture

Shipwright is four layers, and the boundaries are deliberate: every layer can be
tested without the layer above it.

```mermaid
flowchart LR
    U[User] --> A[Agent<br/>Claude Code / Cursor]
    A -->|MCP tool call| S[server.py<br/>8 tools]
    S --> G{Policy}
    G -->|write, no confirm| R[structured refusal]
    G -->|read, or confirmed write| C[core.py<br/>ShipwrightCore]
    C --> L[EventLog<br/>redaction]
    C --> T[client<br/>AscClient | FixtureClient]
    T --> API[(App Store Connect)]
```

## Layers

**`server.py` — the MCP surface.** Eight tools, thin wrappers. The docstrings are
the prompt: they say when to call, what it costs, and that writes need a human.
Errors are caught here and returned as `{ok: false, code, message, hint}` instead
of escaping as a protocol error, because a model that receives a machine-readable
refusal behaves better than one that receives a traceback.

**`policy.py` — the switches.** Three independent booleans: `allow_write`,
`require_confirmation`, `max_attempts`. They are separate on purpose. Shipping an
app should require more than one mistake to happen by accident.

**`core.py` — the state machine.** All the App Store logic: which version is
editable, which build is attachable, what a plan looks like, how to apply it
idempotently, when a submission is legal. It knows nothing about MCP and nothing
about HTTP. This is what the eval harness drives.

**`asc/` — transport.** A JWT cache and one `request()` method that maps HTTP
status to the error taxonomy. `FixtureClient` implements the same interface
against in-memory state, which is why the demo needs no credentials.

## Why transport-agnostic core

Two consumers, one implementation:

- `server.py` calls it with a real client (or fixtures) in an agent session.
- `evals/run.py` calls it with a fault-injecting fake.

If the guardrails lived in the MCP wrapper, they would be untested. If they lived
in the HTTP client, they could not be tested either. They live in the middle,
where both paths cross.

## Endpoints in one file

`asc/endpoints.py` holds every URL. Apple does change these; when it happens, the
fix is one file and one eval, not a grep across the codebase.

## Failure taxonomy

- **401 / bad key → `AuthError`.** Not retried; bad credentials do not heal.
- **403 → `AuthError`.** Not retried; the key lacks the role.
- **404 → `NotFound`.** Not retried, and the hint lists what *is* available.
- **409 state conflict → `Conflict`.** Not retried; the state machine said no.
- **429 → `RateLimited`.** Reads retried with backoff, writes not retried.
- **5xx / network → `NetworkError`.** Reads retried, writes not retried.
- **Build stuck in processing → `Timeout`.** Not retried; the caller decides
  whether to wait again.

The rule behind the list: **retry when the operation is idempotent, fail when it
is not.** A retried GET is free. A retried POST is a duplicate submission.

## Idempotency

`apply_release` recomputes the plan from live state on every call. Steps already
at their target value are reported as `skipped`, not re-applied. So:

```
first call  → changed: ["attach_build", "update_release_notes"]
second call → changed: []
```

This matters more than it looks. Agents retry. Networks flake. A release tool that
duplicates work on retry is worse than no tool at all.

## Observability

Every core method emits structured events: `plan.created`, `asc.ok`, `asc.retry`,
`release.applied`, `submission.created`. Each event passes through `redact()` on
the way out, so PEM blocks, JWTs and `*_key` fields never reach the log.

`evals/report.json` is the same idea at the test level: per-case pass/fail,
request counts, retry counts, duration. Diffs between commits show behaviour
changes, not just code changes.