# Reddit

Two different audiences, two different posts. Do not crosspost the same text.

## r/iOSProgramming

**Flair:** `[Open Source]` or `[Tool]` depending on the sub's current rules. Read
the sidebar first, this sub removes self-promo without a comment history.

**Title**

```
I turned the 12-click App Store Connect release into an MCP server for Claude Code / Cursor (demo runs offline, no Apple account)
```

**Body**

```
Every release I do the same thing: find the version, wait for processing, attach
the build, realize I forgot What's New, save, submit, refresh the review page.
It's ten minutes and I get it wrong maybe once a month.

I've been using Claude Code for most of my code, so I wanted to just say "ship
2411 to 2.4.1". The blocker was obvious: I am not giving a language model the
ability to submit my app because it inferred that's what I wanted.

So the guardrails came first:

- Read-only by default. A fresh install physically cannot write.
- Every write needs confirm=true, and the server instructions tell the model never
  to set it itself. The refusal is structured JSON with a hint, which the model
  handles much better than an exception.
- Writes are not retried on 429. Reads are. A retried submit POST = two
  submissions, and that mistake is very hard to undo.
- apply_release is idempotent — run it twice, second run reports nothing changed.

You can try the whole thing with zero credentials:

  git clone ... && cd shipwright
  pip install -e .
  shipwright demo

That runs against a fixture backend and prints a real plan, a real refusal, a real
apply, and a real idempotent retry.

What's missing and I know it: screenshot upload, TestFlight groups, and Google Play.
Right now it does build attach + What's New + submit, which is the part I do weekly.

Repo: https://github.com/fangwenhe/shipwright

Would genuinely like to know: would you run this in an agent, or would you rather
have a plain CLI you pipe into CI?
```

**First comment** (pin it)

```
Some honest limitations, so nobody wastes time:

- It only handles iOS (the reviewSubmissions flow). Android/Play is on the roadmap.
- Screenshots are not uploaded yet, so on a new version you still add those by hand.
- The ASC API key needs the App Manager role; it will not work with a read-only key.
- reviewSubmissions is the least-documented part of the ASC API. If Apple renames
  something, everything is in asc/endpoints.py, one file.
```

## r/ClaudeAI (or r/mcp)

**Title**

```
Built an MCP server where the interesting part is the refusal: shipping iOS builds with guardrails
```

**Body**

```
Most MCP servers I see are "here are 40 tools, have fun". I wanted one where the
design question was what stops the model.

Context: it ships iOS releases via App Store Connect. The agent can attach a build,
rewrite What's New, and submit for review.

Three layers, tested separately:

1. allow_write=false by default → every write returns {code: "policy_denied", hint: "..."}.
2. require_confirmation=true → confirm must come from the conversation. The tool
   description says "NEVER set confirm=true on your own", and the refusal hint says
   "show the user what would change".
3. max_attempts=3, and writes are only retried if idempotent. A 429 on submit fails
   loudly instead of silently creating a second submission.

The thing I'd recommend to anyone building write-capable MCP servers: return
{ok: false, code, message, hint} instead of raising. The model recovers from a
structured refusal almost every time, and flails on a protocol error.

20 behavioural evals, all driving the real core against a fake backend that 429s,
dies mid-request, and leaves builds stuck. Report is committed.

Offline demo, no credentials: `shipwright demo`
Repo: https://github.com/fangwenhe/shipwright

Curious how other people are handling the "model wants to confirm for you" problem.
Mine is prompt + structured refusal + a test, and I don't think it's airtight.
```

## Timing

- r/iOSProgramming: 09:00–11:00 US Eastern on a weekday. This sub is US-heavy.
- r/ClaudeAI: any weekday evening US time.
- Wait 48h between the two so the same account is not flagged for spam.