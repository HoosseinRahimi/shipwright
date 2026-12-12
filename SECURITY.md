# Security policy

shipwright holds an App Store Connect API key and can create builds and
submissions. Treat a report against it as a real one.

## Supported versions

Only the latest `0.1.x` release receives fixes. There is no long-term support
branch yet.

## Reporting a vulnerability

Use GitHub's private reporting: open the **Security** tab of this repository and
choose **Report a vulnerability**. That keeps the details private until a fix
ships.

Please do not open a public issue for anything that could let someone else ship
a build, read a key, or bypass a guardrail. If private reporting is unavailable
to you, open a public issue that says only "security issue, please enable private
reporting" and nothing else.

Expect an acknowledgement within 7 days. This is a side project, so the timeline
is best effort, but a working proof of concept moves it to the front of the
queue.

## What counts as a vulnerability

- A path where a write reaches App Store Connect while `allow_write` is off.
- A path where a write happens without confirmation while
  `require_confirmation` is on.
- A retry that can duplicate a non-idempotent request (a second build, a second
  submission).
- A credential that reaches a log, an error message, a hint, or a tool result.
- A crafted response from the API that causes the server to act on the wrong
  app, version, or build.

## What is out of scope

- A local attacker who already has your user account and can read your key file.
  The server runs as you; it cannot defend the machine it runs on.
- A client that deliberately sets `SHIPWRIGHT_ALLOW_WRITE=1` and then complains
  that writes happened. The switches are configuration, not a sandbox against the
  operator.
- Apple-side outages or App Store Connect behaviour changes that make a release
  fail. Report those as bugs, not vulnerabilities.
- Anything that requires the attacker to already hold your App Store Connect API
  key.

## Design notes that matter for triage

- The key is read from disk into memory and used to sign a short-lived JWT. It is
  never written anywhere else and never sent as a request body.
- Every request that changes state is taggable as idempotent or not. The retry
  layer refuses to retry the non-idempotent ones on 429 or 5xx and returns a hint
  instead, because a duplicated build is worse than a failed one.
- `docs/guardrails.md` maps each threat to the eval case that covers it. If you
  find a threat with no eval, that is itself worth reporting.