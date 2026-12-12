# Contributing

The guardrails are the product. So the rule is short: **if you change behaviour,
you change a case in `evals/cases.json`.**

## Setup

```bash
git clone https://github.com/fangwenhe/shipwright && cd shipwright
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
shipwright demo          # offline, no credentials
PYTHONPATH=src python3 evals/run.py
```

You do not need an Apple Developer account to develop this. The fixture backend
in `src/shipwright/asc/fixtures.py` is the development target; `FakeASC` in
`evals/fake_asc.py` adds the failure modes.

## Layout

- `src/shipwright/server.py` — MCP tools. Thin. No business logic.
- `src/shipwright/core.py` — the state machine. All App Store behaviour lives here.
- `src/shipwright/policy.py` — the three switches.
- `src/shipwright/errors.py` — error taxonomy, each with a `hint` for the model.
- `src/shipwright/asc/` — JWT, HTTP client, endpoints, fixtures.
- `evals/` — cases, fake backend, runner.

## Adding a tool

1. Add the method to `ShipwrightCore`, with preconditions checked and a
   `ShipwrightError` subclass on failure.
2. Wrap it in `server.py` with `@mcp.tool` and `@guarded`.
3. Write the docstring as a prompt: when to call it, whether it writes, what to
   do when it fails.
4. If it writes, it takes `confirm` and calls `policy.gate_write()` first.
5. Add at least one eval case.

## Adding an eval case

One JSON object in `evals/cases.json`:

```json
{
  "id": "r06",
  "group": "resilience",
  "name": "a 500 on a read is retried with backoff",
  "setup": {"policy": {"allow_write": true}, "flags": {"server_error_first": 1}},
  "do": [{"action": "list_apps", "args": {}}],
  "expect": {"outcome": "ok", "retries": 1}
}
```

Available assertions: `outcome`, `writes`, `requests`, `retries`, `http`,
`result_len`, `value`, `error_hint_contains`, `log_contains`, `log_lacks`,
`no_secret`. Placeholders `APP0`, `APP1`, `BUILD0`, `BUILD_INVALID` resolve against
the fixture state.

A case fails the build if it is flaky. Do not assert on timing.

## Pull requests

- One behaviour per PR. A PR that changes three guardrails and reformats the
  client cannot be reviewed.
- Include the eval that would have caught the bug you are fixing.
- `ruff check src evals` and `python3 evals/run.py` must pass.
- If you touch `asc/endpoints.py`, say which Apple doc you verified against.

## Commit style

Conventional-ish, lowercase, imperative: `fix: do not retry POST on 429`,
`feat: wait_for_build`, `docs: explain why writes are not retried`.

## Reporting bugs

Open an issue with the `evals/report.json` entry for the failing case if you have
one. Never paste a real `.p8`, issuer id, or bearer token — the log redacts them,
your issue will not.