# X / Twitter thread

Post 09:00–10:00 US Eastern. Pin it. Reply to your own thread with the link at the
end, not at the start — the algorithm rewards dwell, and link-in-first-tweet
reduces reach on some clients.

---

**1/**

Shipping an iOS build is 12 clicks in App Store Connect, at 11pm, and I get it
wrong once a month.

So I gave the job to Claude Code.

But first I made it impossible for the agent to submit without me.

---

**2/**

It's an MCP server. You say "ship build 2411 to 2.4.1" and it can:

→ read review state
→ attach the build
→ rewrite What's New
→ submit for review
→ poll until the build is processed

8 tools, 2 of them write.

---

**3/**

The interesting part is the refusal.

Read-only by default. Every write takes confirm=true, and the server tells the
model: never set this yourself.

When it tries anyway, it gets JSON, not an exception:

{ok:false, code:"confirmation_required", hint:"show the user what would change"}

Models recover from that. They flail on exceptions.

---

**4/**

My favourite detail, and the one I got wrong first:

A 429 on submit is NOT retried.

Reads retry with backoff. Writes don't, unless idempotent. Retrying a POST to
/v1/reviewSubmissions is how you end up with two submissions and a very bad
afternoon.

There's an eval that asserts exactly one POST happened.

---

**5/**

20 behavioural evals, driving the real core against a fake App Store Connect that:

- 429s once
- 429s forever
- drops the connection
- expires the key
- leaves the build stuck in PROCESSING
- pages results with duplicate ids

20/20 green. Report is in the repo, so behaviour changes show up in diffs.

---

**6/**

You can run the whole flow with zero Apple credentials:

pip install -e .
shipwright demo

It prints a real plan, a real refusal, a real apply, and a real idempotent retry.
No account, no key, no network.

---

**7/**

Repo: github.com/fangwenhe/shipwright

Not trying to replace fastlane — fastlane runs your CI, this answers a sentence
inside an agent session.

If you ship iOS apps: would you run this, or do you want a plain CLI instead?
Genuinely asking.

---

## Shorter single tweet (if you don't want a thread)

```
Built an MCP server that ships my iOS builds.

The design problem wasn't "can it write", it was "what stops it".

Read-only by default. Writes need confirm from the human. A 429 on submit is never
retried (retried POST = duplicate submission).

20 evals. `shipwright demo` runs offline.
github.com/fangwenhe/shipwright
```