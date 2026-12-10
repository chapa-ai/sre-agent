# Phase 6: Implementation

**Previous phase**: [05-plan-review.md](05-plan-review.md) (must be APPROVED)
**Next phase**: [07-final-review.md](07-final-review.md)
**Agent skill**: [`../skills/implementer.md`](../skills/implementer.md)

---

## Instructions

Execute iterations from `docs/implementation-plan.md` one at a time.

## Per-Iteration Loop

```
1. Read iteration N from docs/implementation-plan.md
2. Read all files listed in the iteration
3. Implement the changes
4. Write/update tests
5. Run: tsc --noEmit (must pass)
6. Run: npm test (must pass)
7. Check off done criteria in the plan
8. Commit with message: "feat: iteration N — [name]"
9. Proceed to iteration N+1
```

## If Tests Fail

Do NOT move to the next iteration. Fix the current iteration first:
1. Read the test output carefully
2. Identify root cause (wrong logic vs wrong test)
3. Fix and re-run

## If TypeScript Errors Appear

Do NOT use `@ts-ignore` or `any` to suppress — fix the type issue.

## Context Loading

Before implementing each iteration, load:
- `docs/tech-design.md` — for API contracts and data model
- `docs/implementation-plan.md` — for current iteration scope
- The actual files you will modify — to understand existing patterns

## Commit Strategy

- One commit per iteration
- Message format: `feat(scope): iteration N — short description`
- Never commit failing tests
- Never commit with `console.log` left in

## Completion

All iterations checked off → proceed to Phase 7.
