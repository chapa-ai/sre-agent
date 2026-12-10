# Phase 2: Tech Design

**Previous phase**: [01-requirements.md](01-requirements.md)
**Next phase**: [03-design-review.md](03-design-review.md)
**Agent skill**: [`../skills/architect.md`](../skills/architect.md)

---

## Instructions

1. Read `docs/requirements.md`.
2. Apply the `architect` skill to produce `docs/tech-design.md`.
3. The design must cover every user story and acceptance criterion from requirements.

## Key Design Decisions to Resolve

- Which DB tables are created or modified?
- What are the API endpoints (method, path, auth, request/response)?
- What goes in Redis cache and why?
- What are the sequence flows for the primary user journeys?
- What edge cases could break the system?

## Gate Check

Before proceeding to Phase 3, verify `docs/tech-design.md` contains:

- [ ] Architecture diagram
- [ ] Data model with SQL schema
- [ ] API contract for all endpoints
- [ ] At least one sequence diagram
- [ ] Caching strategy (if applicable)
- [ ] At least 5 edge cases addressed
- [ ] All requirements from `docs/requirements.md` are covered

**PASS** → proceed to Phase 3
**FAIL** → complete missing sections
