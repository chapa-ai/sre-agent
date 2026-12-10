# Workflow: Full SDLC

End-to-end feature pipeline. Orchestrator (Opus) coordinates; workers (Sonnet) execute; humans approve at key gates.

References:
- [`../config/orchestrator-pattern.md`](../config/orchestrator-pattern.md) — how orchestrator works
- [`../config/human-gates.md`](../config/human-gates.md) — full gate definitions
- [`../config/models.md`](../config/models.md) — model assignments

---

## Phase Chain

```
[1] Requirements (Opus)
        ↓ 🔴 HUMAN GATE: approve requirements
[2] Design (Opus)
        ↓ 🟡 HUMAN GATE: key design decisions
[3] Design Review (Opus)
        ↓ 🔴 HUMAN GATE: approve design / unblock
[4] Planning (Sonnet)
        ↓
[5] Plan Review (Opus)
        ↓ 🔴 HUMAN GATE: approve plan
[6] Implementation (Sonnet workers, parallel where possible)
        ↓ 🟡 HUMAN GATE: scope creep decisions
[7] Final Review (3 Sonnet workers in parallel, Opus aggregates)
        ↓ 🔴 HUMAN GATE: HIGH/CRITICAL findings
[8] Done — PR ready
```

---

## Orchestrator Startup

Before any phase, orchestrator (Opus) reads:
1. The feature request
2. All existing `docs/` files in the project
3. `CLAUDE.md` for project context

Then announces:
- Which phases will run
- Estimated model costs
- First human gate that will be encountered

---

## Phase 1: Requirements

**Worker**: `analyst` — `claude-opus-4-8`
**Detailed**: [`../phases/01-requirements.md`](../phases/01-requirements.md)

Orchestrator sends analyst a Worker Brief with the raw feature request. Analyst produces `docs/requirements.md`.

```
🔴 HUMAN GATE: Requirements Approval

Decision needed: Are these requirements correct and complete?

[shows docs/requirements.md summary]

Options:
A) Approve — proceed to design
B) Request changes — [describe what's wrong]
```

---

## Phase 2: Tech Design

**Worker**: `architect` — `claude-opus-4-8`
**Detailed**: [`../phases/02-design.md`](../phases/02-design.md)

Architect produces `docs/tech-design.md`.

Before handing to design-reviewer, orchestrator surfaces key decisions:

```
🟡 HUMAN GATE: Key Design Decisions

1. Data model: [summary of new tables/changes]
2. API: [breaking vs non-breaking changes]
3. LLM calls: [which nodes call LLM, token budget, caching strategy]

AI recommendation: [option] because [reason]

A) Proceed with this design
B) Change decision [N]: [your preference]
```

---

## Phase 3: Design Review

**Worker**: `design-reviewer` — `claude-opus-4-8` (different instance from architect)
**Detailed**: [`../phases/03-design-review.md`](../phases/03-design-review.md)

Produces `docs/design-review.md`.

If BLOCKED:
```
🔴 HUMAN GATE: Design Blocked

Issues found: [list]
AI recommendation: [fix approach]

A) Fix the design issues (return to Phase 2)
B) Accept risk and proceed anyway — OVERRIDE: [reason required]
```

---

## Phase 4: Implementation Planning

**Worker**: `planner` — `claude-sonnet-5`
**Detailed**: [`../phases/04-planning.md`](../phases/04-planning.md)

Produces `docs/implementation-plan.md`. No human gate — this phase is mechanical.

---

## Phase 5: Plan Review

**Worker**: `plan-reviewer` — `claude-opus-4-8`
**Detailed**: [`../phases/05-plan-review.md`](../phases/05-plan-review.md)

```
🔴 HUMAN GATE: Plan Approval

[shows implementation-plan.md summary: N iterations, estimates]

Reviewer flags: [any risks]
AI recommendation: Approve / revise iteration [N]

A) Approve — start implementation
B) Revise: [specific change]
```

---

## Phase 6: Implementation

**Workers**: `implementer` instances — `claude-sonnet-5`
**Detailed**: [`../phases/06-implementation.md`](../phases/06-implementation.md)

Orchestrator fans out iterations. Independent iterations run in parallel. Sequential where one depends on another.

```
Orchestrator schedules:
  Parallel batch 1: [migration] + [types/DTOs]
  Sequential:       [repository] → [service] → [controller]
  Parallel batch 2: [frontend] + [integration tests]
```

Each implementer worker gets a Worker Brief and reflects before returning:
> "Did I implement exactly what was asked? Did I stay in scope? Do tests pass?"

If scope creep detected:
```
🟡 HUMAN GATE: Scope Decision

Found while implementing iteration N:
[description of unexpected finding]

A) Add to current iteration
B) File follow-up ticket, skip for now
C) Stop and redesign
```

## Phase 7: Final Review

**Orchestrator fans out 3 workers simultaneously**:

```
Parallel:
  → code-reviewer     (claude-sonnet-5) → docs/code-review.md
  → security-reviewer (claude-sonnet-5) → docs/security-review.md
  → tester            (claude-sonnet-5) → docs/test-report.md

Orchestrator (Opus) aggregates all three → resolves conflicts
```

For HIGH/CRITICAL findings:
```
🔴 HUMAN GATE: Blocking Finding

[finding description, file:line]

AI proposed fix: [description]

A) Approve this fix
B) Use different approach: [describe]
C) Accept risk — OVERRIDE: [reason required]
```

MEDIUM/LOW findings: orchestrator fixes autonomously, logs in `docs/decisions.md`.

---

## Phase 8: Done

Formatter worker (`claude-haiku-4-5-20251001`) generates PR description from all docs.

Orchestrator produces final summary:
- Phases completed
- Human gates hit and decisions made
- Model usage breakdown (T1/T2/T3 calls)
- `docs/decisions.md` — full audit trail of all decisions
