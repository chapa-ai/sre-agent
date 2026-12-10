# Workflow: Bug Hunt

Deep investigation workflow for complex, hard-to-reproduce, or production bugs. Goes beyond symptoms to find root cause and prevent recurrence.

> Not yet wired as a `.claude/commands/*.md` slash command — run this manually by following the phases below. Agent names referenced here map to real Claude Code subagents/skills per `agents.md`'s Binding Strategy section (e.g. `implementer` → built-in `implementer` subagent, `code-reviewer` → built-in `reviewer` subagent).

## Trigger

- Bug reported that wasn't caught by tests
- Production incident
- Flaky test with unclear cause
- Performance regression

---

## Input

Provide as much as possible:
- Error message / stack trace
- Steps to reproduce (or "intermittent — no reliable repro")
- Environment where it occurs (prod / staging / local)
- Recent changes (git log since last known-good)
- Relevant logs

---

## Phase 1: Triage

**Agent**: `debugger`
**Skill**: [`../skills/debugger.md`](../skills/debugger.md)

Tasks:
1. Classify the bug type (logic error, race condition, data corruption, config issue, dependency regression)
2. Identify affected layers (DB, API, cache, frontend, infra)
3. Estimate blast radius (how many users/features affected)
4. Assign initial severity: P1 (down) / P2 (degraded) / P3 (cosmetic)

Output: `docs/bug-triage.md`

---

## Phase 2: Hypothesis Generation

**Agent**: `debugger`

Based on triage, generate 3–5 hypotheses ranked by likelihood.

For each hypothesis:
- What would need to be true for this to be the cause
- What evidence supports or refutes it
- How to test it cheaply (log line, unit test, DB query)

Output: `docs/bug-hypotheses.md`

---

## Phase 3: Investigation

For each hypothesis (highest-likelihood first):

1. Write a minimal reproduction case or diagnostic query
2. Run it — check if it confirms or rules out the hypothesis
3. If confirmed → proceed to Phase 4
4. If ruled out → move to next hypothesis

Tools to use:
- `git bisect` to isolate the introducing commit
- DB query on production snapshot / staging
- Add temporary debug logging
- Read Langfuse traces to check LangGraph node execution state
- Check PostgreSQL `EXPLAIN ANALYZE` for slow queries

---

## Phase 4: Root Cause Analysis

**Agent**: `debugger`

Once hypothesis is confirmed:
1. Trace the exact code path that triggers the bug
2. Identify the original wrong assumption or missing guard
3. Check if the same pattern exists elsewhere (grep for similar code)

Output: `docs/bug-report.md`

```markdown
## Root Cause
[One paragraph: what is wrong and why]

## Triggering Condition
[Exact conditions under which bug manifests]

## Affected Code
[file:line references]

## Fix Proposal
[Minimal change that fixes root cause without side effects]

## Regression Prevention
[Test case that would catch this if it regressed]

## Similar Patterns
[Other places in codebase with the same anti-pattern]
```

---

## Phase 5: Fix & Test

**Agent**: `implementer`
**Skill**: [`../skills/implementer.md`](../skills/implementer.md)

1. Implement the fix from `docs/bug-report.md`
2. Write the regression test first (TDD for the fix)
3. Confirm test was failing before fix, passes after
4. Check similar patterns identified in Phase 4

---

## Phase 6: Verify Fix

**Agent**: `code-reviewer`
**Skill**: [`../skills/reviewer.md`](../skills/reviewer.md)

Quick pass on the fix diff only:
- Fix addresses root cause, not just symptom
- No new issues introduced
- Regression test is meaningful (would actually catch a regression)

Output: APPROVED or NEEDS_REVISION with notes.
