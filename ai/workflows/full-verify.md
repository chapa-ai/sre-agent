# Workflow: Full Verification

Pre-release verification. Orchestrator (Opus) fans out three Sonnet workers in parallel, aggregates results, surfaces human gates for blockers.

---

## Orchestrator Role

`claude-opus-4-6` — reads the full diff, decomposes into three parallel review tasks, sends each worker a scoped Brief, aggregates results, resolves conflicts.

---

## Step 1: Orchestrator Reads Context

```
Orchestrator reads:
  - git diff (feature branch vs main)
  - docs/requirements.md  (acceptance criteria source)
  - docs/tech-design.md   (expected behavior)
```

Then fans out three workers simultaneously:

---

## Step 2: Parallel Worker Sweep

### Worker A: Code Review
**Model**: `claude-sonnet-4-6`
**Worker Brief from orchestrator**:
```
Task: Review the attached diff for code correctness issues.
Focus: logic bugs, unhandled nulls, async errors, missing type hints, N+1 queries.
Do NOT review: security (separate worker), style, or out-of-scope files.
Output format: docs/code-review.md — findings with file:line, severity LOW/MEDIUM/HIGH/CRITICAL.
```
**Skill**: [`../skills/reviewer.md`](../skills/reviewer.md)

Worker reflects before returning:
> "Did I catch issues only in the diff? Are file:line refs accurate? Did I assign severities correctly?"

---

### Worker B: Functional Verification
**Model**: `claude-sonnet-4-6`
**Worker Brief from orchestrator**:
```
Task: Verify that all acceptance criteria in docs/requirements.md are covered by tests.
Focus: test existence, happy path coverage, edge cases from requirements.
Do NOT write new tests — report what's missing.
Output format: docs/test-report.md — criteria list with COVERED/MISSING status.
```
**Skill**: [`../skills/tester.md`](../skills/tester.md)

---

### Worker C: Security Audit
**Model**: `claude-sonnet-4-6`
**Worker Brief from orchestrator**:
```
Task: Audit the diff for OWASP Top 10 vulnerabilities and stack-specific risks.
Stack: FastAPI, PostgreSQL (SQLAlchemy), Qdrant, LangGraph, Vue 3.
Output format: docs/security-review.md — findings with file:line, severity.
```
**Skill**: [`../skills/security-reviewer.md`](../skills/security-reviewer.md)

---

## Step 3: Orchestrator Aggregates

Opus reads all three reports and:
1. Checks for conflicts (e.g., code-reviewer says "add caching" but security-reviewer flags that cache key)
2. Resolves LOW-MEDIUM conflicts autonomously, logs in `docs/decisions.md`
3. Surfaces HIGH/CRITICAL and all security findings to human

---

## Step 4: Human Gate

```
🔴 HUMAN GATE: Verification Findings

BLOCKING issues:
[list of HIGH/CRITICAL with file:line and proposed fix]

AI recommendation for each:
- [finding 1]: fix approach A
- [finding 2]: fix approach B

A) Approve all proposed fixes
B) Override specific finding: [which one, different approach]
C) Accept risk: [OVERRIDE with reason]
```

---

## Step 5: Fix & Re-verify

For each approved fix:
- Orchestrator routes to `implementer` (Sonnet) with exact fix scope
- After fix: re-run only the affected worker (not full suite)
- Orchestrator updates the report

---

## Step 6: Sign-off

All three reports PASSED. Formatter (`claude-haiku-4-5-20251001`) generates PR description.
