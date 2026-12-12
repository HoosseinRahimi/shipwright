# Hacker News — Show HN

Post from an account older than a few months. New accounts get auto-flagged on
/r/new and never reach the front page.

**When:** Tuesday or Wednesday, 08:00–10:00 US Eastern (= 21:00–23:00 Beijing).
You must be awake for the first three hours to answer comments.

## Title

```
Show HN: An MCP server that ships iOS builds, but won't without your say-so
```

Alternatives if it does not move in 40 minutes (do not repost more than once):

```
Show HN: Shipwright – ship iOS releases from your agent, guardrails first
```

## Body

```
I ship a lot of small iOS apps. The release step is about a dozen clicks in App
Store Connect, usually at 11pm, and I kept getting it wrong: attaching yesterday's
build, forgetting What's New, submitting and then refreshing the review page five
times.

Since Claude Code can drive tools now, I wanted to just say "ship 2411 to 2.4.1".
But I did not want a language model one tool call away from submitting my app.

So I built the guardrails before the features:

- Read-only by default. Writes are off until SHIPWRIGHT_ALLOW_WRITE=1.
- confirm must come from the conversation. The server instructions tell the model
  never to set it on its own, and the refusal returns a machine-readable hint.
- Writes are never retried automatically. A 429 on submit_for_review fails with
  "this was not retried because it is not idempotent" — retrying a POST is how you
  get two submissions.
- apply_release is idempotent. Running the same release twice reports changed: [].

It ships a plan first (prepare_release) and only writes on apply_release.

There are 20 behavioural evals against a fake App Store Connect that 429s, drops
connections, expires the key and leaves builds stuck in PROCESSING. The repo has
the report.

You can try the whole flow offline with no Apple credentials:

  pip install -e .
  shipwright demo

Repo: https://github.com/fangwenhe/shipwright

What I am unsure about: whether people want this inside an agent session at all,
versus a plain CLI. Fastlane already exists and is better at CI. Curious which
side of that line you are on.
```

## First comment (post within 60 seconds)

```
Author here. Two details that are easy to miss in the README:

1. The eval that matters most is r03: a 429 on submit is NOT retried, and the test
   asserts exactly one POST happened. Most retry middleware gets this wrong.

2. The fixture backend is not a mock — it is the same client interface, so
   `shipwright demo` exercises the real state machine, including the refusal path.

Happy to answer anything about App Store Connect's API. It is less documented than
you would hope, especially reviewSubmissions.
```

## Reply templates

**"Why not fastlane?"**
> fastlane runs your CI pipeline; this answers a sentence inside an agent session.
> Different shape, not a replacement. If you have a lane file you like, keep it.

**"This is a thin wrapper over the ASC API."**
> Yes, deliberately. The value is the state machine and the refusal paths, not the
> HTTP calls. Thin wrappers are fine when the wrapper is the part that stops a
> model from submitting your app.

**"An LLM should never touch production."**
> Agreed, which is why writes are off by default and confirmation has to come from
> the human. The interesting question is what the tool does when the model tries
> anyway — that is what the evals test.

**"App Store Connect API is undocumented / breaks."**
> It is better than it was, but reviewSubmissions is the rough edge. All endpoints
> live in one file so a breaking change is a one-file patch.

## Do not

- Ask for upvotes anywhere.
- Repost more than once.
- Argue. If someone says it is useless for their workflow, ask what they would need.