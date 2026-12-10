# Phase 4: Implementation Planning

**Previous phase**: [03-design-review.md](03-design-review.md) (must be APPROVED)
**Next phase**: [05-plan-review.md](05-plan-review.md)
**Agent skill**: [`../skills/planner.md`](../skills/planner.md)

---

## Instructions

1. Read `docs/tech-design.md` (approved).
2. Apply the `planner` skill to produce `docs/implementation-plan.md`.

## Iteration Sizing Guidelines

| Size | Duration | Example |
|---|---|---|
| S | < 30 min | Add a DB index, write a DTO |
| M | 30–90 min | Create a NestJS service + unit tests |
| L | 90–180 min | Full endpoint with integration tests |
| XL | > 3 hours | Split into multiple iterations |

No iteration should be XL. If something seems XL, decompose it further.

## Required Iteration Order

1. DB migrations (schema changes)
2. Types, interfaces, DTOs
3. Repository / data access layer
4. Service layer + unit tests
5. Controller / API layer + integration tests
6. Frontend components
7. Frontend integration
8. E2E tests

## Gate Check

Before proceeding to Phase 5:
- [ ] All iterations are S, M, or L (no XL)
- [ ] Every iteration has explicit done criteria
- [ ] Iterations are in correct dependency order
- [ ] Tests are woven in throughout, not deferred to the end
