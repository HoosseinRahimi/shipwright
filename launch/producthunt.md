# Product Hunt

**Launch at 00:01 PT.** The day's ranking is basically decided by 09:00 PT, so you
need the first six hours awake. Do not launch the same day as HN if you can avoid
it — split the traffic across two days.

## Name

```
Shipwright
```

## Tagline (60 chars max)

```
Ship iOS releases from your AI agent — safely
```

## Description

```
Shipwright is an MCP server for App Store Connect. Tell Claude Code or Cursor
"ship build 2411 to 2.4.1" and it checks the review state, attaches the build,
updates What's New, submits for review, and polls until the build is processed.

It ships a plan before it touches anything, and refuses to write without your
explicit confirmation. Reads retry with backoff; writes do not retry unless they
are idempotent, because a retried submit is a duplicate submission.

Runs fully offline with a fixture backend, so you can try the whole flow with no
Apple Developer account.
```

## Topics

Developer Tools · Artificial Intelligence · Open Source · Productivity · iOS

## First comment

```
Maker here.

I build small iOS apps and the release step was eating an hour a week in
App Store Connect: attach build, remember What's New, submit, refresh.

I wanted my agent to do it, and then spent most of the build time on the part that
stops it. Read-only by default, confirmation has to come from the human, and a 429
on submit is never retried. There are 20 evals against a backend that fails in the
annoying ways.

Try it without an Apple account:

  pip install -e .
  shipwright demo

Happy to answer anything about the App Store Connect API — it's more workable than
its reputation, except reviewSubmissions.
```

## Gallery (5 images, in this order)

1. `assets/demo.png` — the hero. Terminal with plan + refusal.
2. The refusal JSON, zoomed. Caption: "This is what the model sees when it tries to
   write without you."
3. The eval run output, 20/20. Caption: "Guardrails are tested, not promised."
4. The plan output. Caption: "It always plans before it writes."
5. A diagram of the three switches.

## Notes

- Do not ask your own network to upvote in the first hour; PH detects rings.
- Reply to every comment within 15 minutes. Comments drive ranking more than
  upvotes in the first two hours.
- Have the "why not fastlane" answer ready (see `hn.md`).