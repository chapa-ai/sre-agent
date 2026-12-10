# Phase 3: Design Review

**Previous phase**: [02-design.md](02-design.md)
**Next phase**: [04-planning.md](04-planning.md)
**Agent skill**: [`../skills/reviewer.md`](../skills/reviewer.md)

---

## Instructions

Review `docs/tech-design.md` against `docs/requirements.md`.

This is a different agent than the one who wrote the design. Fresh eyes only.

## Review Focus Areas

### Completeness
- Does the design cover every acceptance criterion in requirements?
- Are all entity relationships defined?
- Are error states specified for every API endpoint?

### Technical Soundness
- Is the data model normalized appropriately?
- Are indexes defined for query patterns?
- Is the caching strategy safe (no stale reads that break business logic)?
- Are async operations handled correctly?

### Security
- Is authentication required on every non-public endpoint?
- Is authorization (not just authentication) specified?
- Is user input validated before reaching the DB?

### Scalability
- Will this design handle 10x current load without rewrites?
- Are there obvious bottlenecks (e.g., polling loop instead of event)?

## Output

Produce `docs/design-review.md` with findings by severity (CRITICAL / HIGH / MEDIUM / LOW).

Final verdict must be one of:
- **READY FOR PLANNING** — no CRITICAL or HIGH issues
- **BLOCKED** — list of issues that must be resolved before planning

If BLOCKED → return to Phase 2 with specific issues.
