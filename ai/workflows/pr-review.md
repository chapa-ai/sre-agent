# Workflow: PR Review

Fast, focused code review for incoming pull requests. Most common daily workflow.

## Trigger

- PR opened or marked ready for review
- `@reviewer` mention in PR
- Pre-merge check before squash

---

## Input

Provide:
- PR number or branch name
- Context: what problem does this PR solve?
- Any known areas of concern

---

## Phase 1: Orchestrator Scans PR (Opus)

**Model**: `claude-opus-4-8`

Orchestrator reads the full diff and classifies what changed:

```
Categories detected:
- [ ] Schema changes (migrations)
- [ ] Auth/security-sensitive code
- [ ] API contract changes (breaking vs non-breaking)
- [ ] New dependencies added
- [ ] Business logic
- [ ] UI only
- [ ] Config / infra
- [ ] Tests only
```

Routes to appropriate workers based on categories. Skips irrelevant checks (e.g. no security review for tests-only PR).

---

## Phase 2: Parallel Worker Reviews

### Always run (every PR):

**Worker A: Code Quality** — `claude-sonnet-5`

Focused on the diff only — not the whole codebase:
- Logic correctness in changed lines
- Python type hints (no missing annotations on public functions)
- Error handling at the boundaries changed
- Obvious performance issues (N+1, missing index for new query)
- Test coverage for changed logic

**Worker B: Consistency** — `claude-sonnet-5`

- Does the PR follow existing patterns in the codebase?
- New abstractions that duplicate existing ones?
- Naming consistent with the rest of the module?

### Conditional workers (based on categories):

**Worker C: Security** — `claude-sonnet-5` (if auth/API/config changed)

Fast OWASP pass on changed lines only:
- New endpoints have auth guard
- No SQL injection in new queries
- No secrets in new code
- CORS/validation correct for new routes

**Worker D: Migration Safety** — `claude-sonnet-5` (if migration files present)

Runs Phase 1 of `db-migration.md`:
- Additive vs destructive
- Down() exists and is correct
- Lock risk on large tables

---

## Phase 3: Orchestrator Aggregates

Opus reads all worker reports and:
1. Deduplicates overlapping findings
2. Ranks by severity
3. Adds context: "This pattern also appears in X other files"

---

## Phase 4: Human Gate

```
🔴 HUMAN GATE: PR Review Findings
(only if HIGH/CRITICAL found)

PR: #[number] — [title]

Blocking issues:
- [file:line] — [issue] — AI proposed fix: [description]

Non-blocking (author can decide):
- [list of MEDIUM/LOW]

A) Approve with suggested fixes
B) Request changes — send back to author
C) Approve as-is — accept risk
```

For PRs with only LOW/MEDIUM findings: auto-approve with comment, no human gate.

---

## Output Format

```markdown
## PR Review — #[number]: [title]

**Overall**: APPROVED / CHANGES REQUESTED

### Must Fix (HIGH/CRITICAL)
- `src/auth/guard.ts:42` — No auth guard on admin endpoint

### Should Fix (MEDIUM)
- `src/users/service.ts:87` — Unhandled promise rejection

### Consider (LOW)
- `src/utils/date.ts:12` — `any` type, use `Date | string`

### Good
- Tests cover the happy path and one edge case
- Migration is additive and has a valid down()
```

---

## Quick Review Mode

For small PRs (< 50 lines changed, no security surface):

Skip orchestrator — route directly to single `code-reviewer` Sonnet worker. Return findings in under 2 minutes.

Trigger: `@review quick` in PR comment.
