# Orchestrator + Workers Pattern

The most common production agentic pattern. One smart orchestrator plans and routes; specialized workers execute; orchestrator aggregates results.

---

## Pattern Structure

```
                    ┌─────────────────┐
                    │   ORCHESTRATOR  │  ← Opus
                    │  (plans + routes)│
                    └────────┬────────┘
                             │ decomposes task
                    ┌────────▼────────┐
                    │   Task Queue    │
                    └──┬──────┬───┬───┘
                       │      │   │
              ┌────────▼──┐ ┌─▼───▼──┐ ┌──────────┐
              │  Worker A │ │Worker B │ │ Worker C │  ← Sonnet
              │ (backend) │ │(frontend│ │ (tests)  │
              └─────┬─────┘ └────┬────┘ └────┬─────┘
                    │            │            │
                    │  reflect   │  reflect   │  reflect
                    └──────────┬─┴────────────┘
                               │
                    ┌──────────▼──────────┐
                    │     ORCHESTRATOR    │
                    │  (aggregates results│
                    │  + resolves conflicts│
                    └─────────────────────┘
                               │
                    ┌──────────▼──────────┐
                    │   Human Gate 🔴     │  (if needed)
                    └─────────────────────┘
```

---

## Orchestrator Responsibilities

1. **Decompose** — break the incoming task into independent subtasks
2. **Route** — assign each subtask to the right worker with full context
3. **Fan out** — launch workers in parallel where there are no dependencies
4. **Monitor** — detect if a worker is blocked or diverging
5. **Aggregate** — merge worker outputs, resolve conflicts
6. **Gate** — surface human decisions when needed, never self-approve high-stakes choices

**Model**: Opus — must hold the full task context and reason across worker outputs.

---

## Worker Responsibilities

1. **Accept scoped task** — one clearly defined subtask with all needed context
2. **Execute** — implement, review, or test the specific thing
3. **Reflect** — before returning, self-check: "Does my output actually answer the task?"
4. **Return structured output** — in the format the orchestrator expects

**Model**: Sonnet — well-defined input, single domain, reversible.

**Worker reflection prompt** (each worker runs this before returning):
```
Before returning my output, I verify:
- Does my output directly answer the task I was given?
- Are there any assumptions I made that the orchestrator should know about?
- Did I stay within my assigned scope? (if not, flag it, don't self-expand)
- Is my output format what the orchestrator expects?
```

---

## Context Passing

Workers receive a **Worker Brief** — not the full conversation, only what they need:

```markdown
## Worker Brief

**Your task**: [specific subtask description]
**Relevant files**: [list of files to read]
**Constraints**: [specific rules for this task]
**Output format**: [exactly what to return]
**Do NOT**: [explicit scope boundaries]
```

This keeps worker context small and focused. The orchestrator owns the full context.

---

## Fan-out Strategy

| Workers are independent | Run in **parallel** |
| Worker B needs Worker A's output | Run **sequentially** |
| Workers touch the same file | Run **sequentially** |

Example for full-verify workflow:
```
Orchestrator launches simultaneously:
  → code-reviewer (reads diff)
  → security-reviewer (reads diff)
  → tester (reads diff + requirements)

All three run in parallel → orchestrator aggregates 3 reports.
```

---

## Conflict Resolution

When two workers return conflicting findings (e.g., code-reviewer says "add caching here", security-reviewer says "this cache key is injectable"):

Orchestrator:
1. Identifies the conflict explicitly
2. Proposes resolution that satisfies both
3. If resolution requires a tradeoff → **Human Gate** 🔴

---

## Applying to Each Workflow

| Workflow | Orchestrator | Workers |
|---|---|---|
| `sdlc.md` | Runs SDLC chain, holds phase state | analyst, architect, design-reviewer, planner, implementer, reviewers |
| `full-verify.md` | Launches parallel reviews, aggregates | code-reviewer, tester, security-reviewer |
| `bug-hunt.md` | Drives hypothesis loop | debugger, implementer |
| `perf-audit.md` | Owns baseline + target | layer-specific analyzers |
