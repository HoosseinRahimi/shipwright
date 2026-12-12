# Guardrails and the threat model behind them

A release tool for an AI agent has one unusual property: **the operator is a
model, and models try things.** They retry, they infer, they get prompt-injected
by a README. So the guardrails are designed against specific failure modes, and
each one has an eval that proves it holds.

## Threat 1 — The agent writes without asking

*Failure:* the user asks "what's the status", the model decides to be helpful and
also attaches a build and submits it.

*Defence:* `policy.gate_write()` runs before any network call. `allow_write`
defaults to off; `confirm` must be true and must come from the conversation. The
tool description and server instructions both say never to set it yourself.

*Eval:* `g01`, `g02`, `g03` — asserts zero HTTP requests were made, not just that
an error was returned.

## Threat 2 — Read-only mode is bypassed

*Failure:* a config change or a clever prompt makes a write happen on a machine
that was supposed to be read-only.

*Defence:* `allow_write` and `require_confirmation` are separate switches. Turning
off confirmation does not turn on writes. `g02` proves that `confirm=true` alone
cannot write while `allow_write=false`.

*Eval:* `g02`.

## Threat 3 — Duplicate submission

*Failure:* a 429 on `POST /v1/reviewSubmissions` gets retried and creates two
submissions, or an agent runs `apply_release` twice.

*Defence:* writes are never retried automatically; non-idempotent failures carry a
hint that says so. `apply_release` recomputes the plan from live state and skips
steps already at their target value.

*Eval:* `r03` asserts exactly one POST happened. `i01` asserts the second apply
reports `changed: []` with two total writes across both runs.

## Threat 4 — Illegal state transition

*Failure:* the agent submits a version with no build, or resubmits one that is
already in review, because it assumed the previous call succeeded.

*Defence:* preconditions are checked in the core, and each violation returns a
`Conflict` with a hint that names the fix (`apply_release`, or "check the current
status first").

*Eval:* `g04`, `g05`, `g06`, `g09`.

## Threat 5 — Secret leak

*Failure:* the agent pastes a log into an issue and the log contains a PEM block
or a bearer token.

*Defence:* `redact()` runs on every event: key-name matching, PEM block matching,
JWT shape matching, long base64 matching. The same function is applied to nested
dicts and lists.

*Eval:* `s01` writes real PEM/JWT-shaped strings into the log and asserts none of
them survive.

## Threat 6 — Infinite loop

*Failure:* the agent polls a build that will never validate, or retries a rate
limit forever, burning tokens and the user's patience.

*Defence:* `max_attempts` bounds retries; `wait_for_build` has a wall-clock
timeout and fails with "processing can take 10-30 minutes, call again with a
larger timeout" instead of hanging.

*Eval:* `r02` asserts exactly three attempts then failure. `c03` asserts a timeout
with an actionable hint.

## How to add a guardrail

1. Write the failing case first, in `evals/cases.json`.
2. Add the check in `policy.py` or `core.py` — not in `server.py`.
3. Return a `ShipwrightError` subclass with a `hint` that tells the model what to
   do next. A refusal without a next step is just an obstacle.
4. `PYTHONPATH=src python3 evals/run.py` must stay green.

## What is deliberately not defended

- **A human who says yes to the wrong thing.** Confirmation is a UX boundary, not
  a security boundary. Read the plan.
- **A compromised local machine.** The `.p8` key lives on disk; that is the whole
  threat surface of any ASC tool.
- **Apple changing an endpoint under us.** `asc/endpoints.py` is the single place
  to fix it; the eval for that is called "a real release on staging".