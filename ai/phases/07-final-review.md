# Phase 7: Final Review

**Previous phase**: [06-implementation.md](06-implementation.md)
**Next phase**: Done — PR ready
**Agent skills**: [`../skills/reviewer.md`](../skills/reviewer.md), [`../skills/tester.md`](../skills/tester.md), [`../skills/security-reviewer.md`](../skills/security-reviewer.md)

---

## Instructions

Run three parallel reviews on the full feature diff.

## Parallel Reviews

### Review A: Code Quality
Apply `reviewer` skill to the full diff.
Output: `docs/code-review.md`

Focus:
- Correctness bugs
- TypeScript integrity (no `any`)
- Error handling completeness
- Test quality

### Review B: Functional Verification
Apply `tester` skill.
Output: `docs/test-report.md`

Focus:
- All acceptance criteria from `docs/requirements.md` have test coverage
- Happy path tested end-to-end
- Edge cases from design are tested
- Integration tests use real DB

### Review C: Security
Apply `security-reviewer` skill.
Output: `docs/security-review.md`

Focus:
- OWASP Top 10 checklist
- Auth/authz on all endpoints
- No injection vectors
- No sensitive data in logs

---

## Aggregated Gate

Block merge if any of:
- [ ] CRITICAL or HIGH in `docs/code-review.md`
- [ ] Missing coverage for acceptance criteria in `docs/test-report.md`
- [ ] CRITICAL or HIGH in `docs/security-review.md`

---

## Fix Loop

For each blocking issue:
1. Identify which agent should fix it (implementer for code, tester for tests)
2. Fix
3. Re-run only the affected review (not full suite)
4. Update the doc

---

## Done

All three reviews show PASSED. Generate PR description:

```markdown
## Changes
[Summary of what was built]

## Requirements
See docs/requirements.md

## Design
See docs/tech-design.md

## Test coverage
See docs/test-report.md

## Reviews
- Code: docs/code-review.md — PASSED
- Security: docs/security-review.md — PASSED
```
