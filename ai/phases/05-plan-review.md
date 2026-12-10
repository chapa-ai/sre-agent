# Phase 5: Plan Review

**Previous phase**: [04-planning.md](04-planning.md)
**Next phase**: [06-implementation.md](06-implementation.md)
**Agent skill**: [`../skills/planner.md`](../skills/planner.md) (review task)

---

## Instructions

Review `docs/implementation-plan.md`. Different agent than who wrote it.

## Review Checklist

### Sizing
- [ ] No iteration is larger than L
- [ ] Each iteration is completable in one focused session
- [ ] Estimates are realistic (not optimistic)

### Ordering
- [ ] DB migrations precede code that uses them
- [ ] Types defined before they are used
- [ ] Backend complete before frontend integration

### Completeness
- [ ] Every API endpoint from `docs/tech-design.md` has an implementation iteration
- [ ] Every entity has a migration iteration
- [ ] Tests exist for every significant business logic iteration

### Risk Flags
- Does any iteration assume unavailable context or external dependencies?
- Are there steps that could break existing functionality?
- Is there a rollback plan for DB migrations?

## Output

Produce `docs/plan-review.md`.

Verdict:
- **APPROVED** — plan is ready for implementation
- **NEEDS_REVISION** — list specific issues and required changes

If NEEDS_REVISION → revise `docs/implementation-plan.md` and re-review.
