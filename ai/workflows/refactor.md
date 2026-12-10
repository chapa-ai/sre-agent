# Workflow: Safe Refactor

Structured workflow for refactoring existing code without breaking functionality. The key constraint: behavior must be identical before and after.

> Not yet wired as a `.claude/commands/*.md` slash command — run this manually by following the phases below. Agent names referenced here map to real Claude Code subagents/skills per `agents.md`'s Binding Strategy section (e.g. `implementer` → built-in `implementer` subagent, `code-reviewer` → built-in `reviewer` subagent).

## Trigger

- Technical debt cleanup
- Module restructuring
- Extracting shared logic
- Upgrading to new pattern (e.g., callbacks → async/await)

---

## Phase 1: Characterize Current Behavior

**Agent**: `tester`
**Skill**: [`../skills/tester.md`](../skills/tester.md)

Before touching any code:
1. Write a characterization test suite that captures current behavior (including edge cases and known quirks)
2. All tests must pass on the current code
3. These tests become the safety net

Output: `tests/characterization/` — test files that lock current behavior

Gate: 100% of characterization tests must pass before refactor begins.

---

## Phase 2: Define Refactor Scope

**Agent**: `architect`
**Skill**: [`../skills/architect.md`](../skills/architect.md)

1. List exactly which files will change
2. List which files will NOT change (blast radius boundary)
3. Define the target structure
4. Identify any breaking changes to public API (requires version bump)

Output: `docs/refactor-plan.md`

---

## Phase 3: Incremental Refactor

**Agent**: `implementer`
**Skill**: [`../skills/implementer.md`](../skills/implementer.md)

Rules:
- One logical change at a time (rename, extract, move — not combined)
- Run characterization tests after each step
- Commit after each passing step
- If tests break → revert immediately, do not push forward

---

## Phase 4: Post-Refactor Review

**Agent**: `code-reviewer`

Checks:
- [ ] All characterization tests still pass
- [ ] No new `any` types introduced
- [ ] Public API unchanged (or version bumped if changed)
- [ ] Code is actually simpler than before (not just different)
- [ ] No behavior change disguised as refactor

Output: APPROVED or list of issues.
