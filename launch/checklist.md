# Launch checklist

The repo is ready to publish as v0.1.0. Nothing here needs an Apple account.
Working assumption: **Tuesday launch**, because HN is the only channel that can
produce a step change, and it needs you awake in the first three hours.

## D-7 — repo polish (do not skip)

- [ ] `git init`, first commit, push to `github.com/fangwenhe/shipwright`
- [ ] Repo description: `MCP server that ships iOS builds to App Store Connect — plan first, confirm to write, tested guardrails.`
- [ ] Topics: `mcp`, `model-context-protocol`, `app-store-connect`, `ios`, `release-automation`, `claude-code`, `cursor`, `fastlane-alternative`, `agent-tools`
- [ ] Social preview image (Settings → Social preview): use `assets/demo.png` as-is, or crop it to 1280×640
- [ ] Pin the repo on your GitHub profile; rewrite the profile README's first line to AI/agent tooling
- [ ] Turn on Issues + Discussions; create labels: `good first issue`, `guardrail`, `endpoint-change`, `needs-repro`
- [ ] Open three issues yourself so the tracker is not empty:
      `screenshot sync`, `TestFlight groups`, `Google Play parity`
- [ ] Add `evals/report.json` to the repo (it is generated, but committing it makes
      behaviour diffs visible)
- [ ] Verify the README renders: demo SVG visible, no broken links
- [ ] `shipwright demo` works from a clean venv (this is the first thing a stranger does)
- [ ] Check the time zone math: 21:00 Beijing = 08:00 US Eastern (EST)

## D-1

- [ ] Read `hn.md` out loud once. Cut anything that sounds like a pitch.
- [ ] Have the repo URL short and ready: `github.com/fangwenhe/shipwright`
- [ ] Decide the hill you will die on for comments: it is "writes are not retried".
      Everything else is negotiable.
- [ ] Sleep. The first three hours after posting matter more than the previous three.

## Launch day (Tuesday)

- [ ] 20:45 北京 — final check: demo runs, README renders, CI green
- [ ] 21:00 北京 — submit Show HN, then post the first comment within 60s
- [ ] 21:00–24:00 — reply to every comment within 15 minutes. Short answers. No defensiveness.
- [ ] 23:30 — if it is not on the front page (top 30), do **not** repost. Let it ride.
- [ ] Next morning — post the r/iOSProgramming thread
- [ ] Same evening — X thread, pinned

## D+1

- [ ] Product Hunt at 00:01 PT (16:01 北京). Reply to every comment.
- [ ] V2EX `分享创造` at 10:00 北京.
- [ ] Triage issues into `guardrail` vs `endpoint-change` vs `feature`.

## D+2 … D+7

- [ ] Ship one visible improvement within 72h of launch. Momentum is a thing people
      watch: a repo that is clearly alive gets starred by people who saw it and
      hesitated.
- [ ] Write the first post: "Why a retried POST is a duplicate submission" — 800 words,
      dev.to + 掘金. Link the repo once, at the bottom.
- [ ] Add the "Used by" section as soon as the first real user shows up.

## What success looks like

Honest numbers, so you can tell whether it is working:

- **First 48h:** 80–200 stars = the launch worked. 20–50 = the title or timing was
  wrong, not the project. Under 20 = the problem is not painful enough for this
  audience; talk to five iOS devs before writing more code.
- **30 days:** 300–600 stars with weekly commits is a healthy trajectory. 1,000+ in a
  month means it hit a nerve — double down, do not start a second project.
- **6 months:** 800–2,000 is the realistic band for a single-maintainer dev tool with
  three launch moments. That is enough for "open-source author" on a resume; 5k+ is
  luck and does not correlate with being hireable.

## The trap

Do not start project number two in month two. The star curve is a step function that
rewards the same repo getting better, not a portfolio of half-finished repos. One
repo with 40 weeks of commits beats five with 6 weeks each, and interviewers look at
the commit graph before they look at the star count.