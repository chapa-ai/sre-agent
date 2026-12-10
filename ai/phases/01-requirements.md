# Phase 1: Requirements

**Previous phase**: none (entry point)
**Next phase**: [02-design.md](02-design.md)
**Agent skill**: [`../skills/analyst.md`](../skills/analyst.md)

---

## Instructions

1. Read the feature request from the user.
2. Ask clarifying questions if any of the following are missing:
   - Who are the users of this feature?
   - What problem does this solve that can't be solved today?
   - Are there constraints (deadline, tech, budget)?
3. Apply the `analyst` skill to produce `docs/requirements.md`.
4. Run the gate check below.

## Gate Check

Before proceeding to Phase 2, verify `docs/requirements.md` contains:

- [ ] Problem statement (one paragraph)
- [ ] At least one user story with acceptance criteria
- [ ] Non-functional requirements section
- [ ] Out-of-scope section
- [ ] No unresolved open questions that block design

**PASS** → proceed to Phase 2
**FAIL** → iterate on requirements until all boxes checked
