# SignalPilot × Peaka — Spider 2.0-Snow Integration

One-pager for the partnership conversation. Last updated 2026-04-28.

## TL;DR

We took Peaka's "Why Semantics Matters" thesis and tried to verify it on the full
Spider 2.0-Snow benchmark using the partner API. We hit the data-loading wall,
fixed it ourselves, then hit a backend wedge in the AI agent at scale. Two
clear partnership wedges fell out:

1. **A leaderboard receipt nobody has yet** — Peaka has no quantified Spider 2.0-Snow
   number. SignalPilot's verifier discipline (already #1 on Spider 2.0-DBT, 51.56)
   plus Peaka's semantic layer is the credible path to a co-marketable result.
2. **Trust runtime as Peaka's enterprise-readiness story** — verification, governance,
   audit. The bug we surfaced (below) is exactly what enterprise CISOs ask about.

## What we did

- Read the [Why Semantics Matters](https://docs.peaka.com/blogs/why-semantics-matters) blog post
- Forked the eval repo and inspected the prior run state
- Got Snowflake access to the Spider2-hosted benchmark account
- Provisioned 55 Snowflake catalogs into the Peaka project via the partner API
  (one connection + one catalog per Spider 2.0-Snow database)
- Ran a stratified sample of 20 questions (7 easy / 7 medium / 6 hard, gold-SQL
  line-count proxy for difficulty, 19 distinct DBs)
- Wrote a scoring harness comparing Peaka responses to the gold execution CSVs

## What we found

### What works
- AIRLINES baseline: **2/2 questions correct**, including a non-trivial Haversine
  distance computation across joined city/airport tables.
- Schema introspection works once a catalog is created: confirmed via re-running
  the BANK and PANCANCER questions that previously failed with
  `USER_INTENT_NOT_CLEAR: no table metadata was provided`.

### What broke
- **Eval state in the prior repo:** only AIRLINES was loaded into the Peaka
  project. 119 of 121 questions were unrunnable; the prior `results.json` showed
  2 successes and ~119 unattempted.
- **Scaling wall on the AI agent:** with ~57 catalogs attached, every
  `/ai-agent/.../chat` call returns **HTTP 500 / "Internal server error"** in
  <1 second. Reproduces consistently across retries. Cleaning the project back
  down to AIRLINES-only did **not** restore the agent — the project landed in a
  wedged state on Peaka's side.

### What this implies
- Peaka's semantic-layer thesis is currently unverified at warehouse scale —
  there is no quantified Spider 2.0-Snow accuracy number to point at.
- The product has a real ceiling on multi-catalog projects today; the bug we hit
  is the kind of thing enterprise pilots will hit on day one and never tell you
  about. Partner-shaped users surface this; competitors don't.

## What we propose

A 3-week joint engagement built around a public leaderboard submission, not
"go to 100%" (which is the wrong target — top of Spider 2.0-Snow today is in the
40-60% range).

**Phase 1 (3-4 days) — Baseline.** Once Peaka unsticks the project, run all 121
questions. Ship the first quantified Peaka-on-Spider-2.0-Snow number ever.

**Phase 2 (3-4 days) — Failure taxonomy.** Categorize failures into: schema
hallucination / wrong JOIN / wrong aggregation / multi-step reasoning /
semantic ambiguity / execution error. Tag each as "fixable by better semantics"
(Peaka) vs "fixable by verifier + retry" (SignalPilot) vs joint.

**Phase 3 (1 week) — Joint loop.** SignalPilot's [Verifier Agent] wraps Peaka's
agent: schema check + dry-run + fan-out detection + structured retry on failure.
Plus semantic-layer-grounded retrieval injected at question time.

**Phase 4 (3-5 days) — Submit + co-publish.** Push the joint result to the
Spider 2.0-Snow leaderboard. Joint blog: *"From 2/121 to leaderboard #1 with
Peaka's semantic layer + SignalPilot's verifier."*

## Asks

- **Now:** unstick project `5z5XVgkj` (the AI agent is in a 500-loop state).
  Confirm whether bulk catalog creation is the trigger, and what the recommended
  pattern is for projects with N catalogs.
- **For Phase 1:** higher API rate limits / dedicated test project + cost
  coverage on the 121-question run.
- **For Phase 3:** access to the semantic-layer toggle (with vs. without) so we
  can measure the delta — that delta is the entire thesis.
- **Optional:** direct access to a Peaka backend engineer in a shared Slack
  channel; unblocks debugging in hours instead of days.

## Receipts

- SignalPilot is #1 on Spider 2.0-DBT (51.56), beating JetBrains' Databao at 44.11.
  First agent across the 50% threshold in 11 months. The verification discipline
  that delivered that result is exactly what closes the gap on Spider 2.0-Snow.
- Eval harness, scoring harness, setup/cleanup scripts, sample selector — all in
  this repo. Reproducible end-to-end once the agent is unstuck.
