# Agents Registry

All agents, their roles, model tiers, I/O contracts, and skill files.

See also:
- [`config/models.md`](config/models.md) — model tiering rules
- [`config/human-gates.md`](config/human-gates.md) — where humans approve
- [`config/orchestrator-pattern.md`](config/orchestrator-pattern.md) — Orchestrator + Workers pattern

---

## Orchestrator

### `orchestrator`
- **Model**: `claude-opus-4-6` (T1)
- **Role**: Decomposes the incoming task, routes subtasks to workers, monitors progress, aggregates results, surfaces human gates
- **Pattern**: [`config/orchestrator-pattern.md`](config/orchestrator-pattern.md)
- **Does NOT**: implement code, write tests, or make unilateral high-stakes decisions
- **Used in**: all workflows as the top-level coordinator

**Orchestrator loop**:
```
1. Read task + all context docs
2. Decompose into subtasks
3. Assign each subtask to a worker with a Worker Brief
4. Fan out in parallel where subtasks are independent
5. Collect worker outputs
6. Run worker reflection check (did each worker answer its task?)
7. Aggregate results → resolve conflicts
8. Surface human gate if decision required
9. Proceed or loop back
```

---

## Binding Strategy

Claude Code ships built-in subagents (`Agent` tool `subagent_type`) and built-in skills (`Skill` tool) that already implement several of the roles below — `designer`, `design-reviewer`, `planner`, `implementer`, `reviewer`, `researcher`, plus the `/design`, `/design-review`, `/plan`, `/implement`, `/review`, `/security-review` skills. Where a built-in exists, use it directly instead of re-deriving the role from a custom prompt — less duplication, and it's kept up to date outside this repo. Each worker below has a **Binding** field:

- **Built-in subagent: `<name>`** — call `Agent(subagent_type: "<name>", ...)` directly.
- **Built-in skill: `/<name>`** — invoke via `Skill(skill: "<name>")`.
- **Custom (no built-in)** — no equivalent exists; call `Agent(subagent_type: "general-purpose", ...)` with the role's `skills/*.md` file supplied as the system prompt. This is where this repo's stack-specific value (FastAPI/LangGraph/Qdrant patterns, business/product framing, plan-review, holistic pre-ship gate) actually lives.

| Role | Binding | Why |
|---|---|---|
| `product-manager` | Custom | No built-in equivalent — business/product judgment |
| `analyst` | Custom | Built-in `researcher` analyzes *code*, not business requirements |
| `architect` | Built-in subagent: `designer` | Same output contract (`docs/tech-design.md`); feed it `docs/requirements.md` as extra input alongside its usual `docs/research-report.md` |
| `design-reviewer` | Built-in subagent: `design-reviewer` | Direct match — reads `tech-design.md` + `research-report.md`, READY/BLOCKED verdict |
| `planner` | Built-in subagent: `planner` | Direct match — `tech-design.md` → `implementation-plan.md` |
| `plan-reviewer` | Custom | No built-in plan-review step exists |
| `implementer` | Built-in subagent: `implementer` | Direct match — implements one iteration from the plan |
| `code-reviewer` | Built-in subagent: `reviewer` (or `/review` skill) | Direct match — diff review by severity, general + security pass |
| `security-reviewer` | Built-in skill: `/security-review` | Direct match — OWASP-style audit of pending changes |
| `tester` | Custom | No built-in writes tests against an AC coverage matrix |
| `final-reviewer` | Custom | No built-in holistic pre-ship gate (requirements traceability + rollback readiness) |
| `debugger` | Custom | No built-in root-cause-analysis role |
| `formatter` | Custom (cheap, inline) | Simple enough to do inline in the orchestrating command without a subagent call |

---

## Worker Agents

### `product-manager`
- **Model**: `claude-opus-4-6` (T1) — business strategy and prioritization require judgment
- **Role**: Product Manager — owns the "why", defines success metrics, MoSCoW prioritization, RICE scoring
- **Input**: Business goal or OKR, user research notes, existing backlog
- **Output**: `docs/product-brief.md`
- **Skill**: [`skills/product-manager.md`](skills/product-manager.md)
- **Human gate after**: 🔴 Product brief approval before requirements phase
- **Runs before**: `analyst`

---

### `analyst`
- **Model**: `claude-opus-4-6` (T1) — ambiguous input, high downstream impact
- **Role**: Product & Requirements Analyst — turns product brief into testable acceptance criteria
- **Input**: `docs/product-brief.md` (or raw feature request)
- **Output**: `docs/requirements.md`
- **Skill**: [`skills/analyst.md`](skills/analyst.md)
- **Human gate after**: 🔴 Requirements approval before Phase 2

---

### `architect`
- **Model**: `claude-opus-4-6` (T1) — high-stakes, cross-layer decisions
- **Role**: System Designer
- **Input**: `docs/requirements.md`
- **Output**: `docs/tech-design.md`
- **Skill**: [`skills/architect.md`](skills/architect.md) (fed as extra stack-specific context to the built-in agent)
- **Binding**: Built-in subagent `designer`
- **Human gate after**: 🟡 Key design decisions surfaced before review

---

### `design-reviewer`
- **Model**: `claude-opus-4-6` (T1) — must catch what architect missed
- **Role**: Design Critic (different instance than architect)
- **Input**: `docs/tech-design.md`, `docs/requirements.md`
- **Output**: `docs/design-review.md` — READY / BLOCKED verdict
- **Skill**: [`skills/reviewer.md`](skills/reviewer.md)
- **Binding**: Built-in subagent `design-reviewer`
- **Human gate after**: 🔴 BLOCKED verdict requires human decision on how to proceed

---

### `planner`
- **Model**: `claude-sonnet-4-6` (T2) — mechanical decomposition of approved design
- **Role**: Implementation Planner
- **Input**: `docs/tech-design.md` (approved)
- **Output**: `docs/implementation-plan.md`
- **Skill**: [`skills/planner.md`](skills/planner.md)
- **Binding**: Built-in subagent `planner`

---

### `plan-reviewer`
- **Model**: `claude-opus-4-6` (T1) — risk assessment requires broad judgment
- **Role**: Plan Critic — catches ordering mistakes, missing migrations, deferred tests, underestimates
- **Input**: `docs/implementation-plan.md`, `docs/tech-design.md`, `docs/requirements.md`
- **Output**: `docs/plan-review.md` — APPROVED / NEEDS_REVISION with BLOCKER/MAJOR/MINOR severity
- **Skill**: [`skills/plan-reviewer.md`](skills/plan-reviewer.md)
- **Human gate after**: 🔴 Plan approval before implementation starts

---

### `implementer`
- **Model**: `claude-sonnet-4-6` (T2) — scoped per iteration, well-defined input
- **Role**: Full-Stack Engineer
- **Input**: Worker Brief from orchestrator (iteration N, file list, done criteria)
- **Output**: Code + tests for that iteration
- **Skill**: [`skills/implementer.md`](skills/implementer.md) (stack-specific patterns fed as extra context)
- **Binding**: Built-in subagent `implementer`
- **Scope creep rule**: 🟡 If something outside scope is found → surface to orchestrator, do not self-expand

---

### `code-reviewer`
- **Model**: `claude-sonnet-4-6` (T2) — single-pass over known diff
- **Role**: Code Quality Reviewer
- **Input**: Git diff
- **Output**: `docs/code-review.md` — findings by severity with `file:line` refs
- **Skill**: [`skills/reviewer.md`](skills/reviewer.md)
- **Binding**: Built-in subagent `reviewer` (or `/review` skill)
- **Human gate**: 🔴 HIGH/CRITICAL findings require human approval of fix approach

---

### `security-reviewer`
- **Model**: `claude-sonnet-4-6` (T2) — checklist-driven, well-defined patterns
- **Role**: Security Auditor
- **Input**: Git diff
- **Output**: `docs/security-review.md`
- **Skill**: [`skills/security-reviewer.md`](skills/security-reviewer.md) (stack-specific checklist fed as extra context)
- **Binding**: Built-in skill `/security-review`
- **Human gate**: 🔴 Any security finding requires human approval before fix

---

### `tester`
- **Model**: `claude-sonnet-4-6` (T2) — scoped test writing
- **Role**: QA Engineer — unit tests (pytest), integration tests (FastAPI TestClient + real DB), evals for agent behaviour
- **Input**: `docs/requirements.md` (ACs become test cases), implementation files from current iteration
- **Output**: Test suite + `docs/test-report.md` with AC coverage matrix
- **Skill**: [`skills/tester.md`](skills/tester.md)
- **Coverage targets**: ≥ 80% new code, 100% auth/critical paths, 100% MUST ACs have integration tests

---

### `final-reviewer`
- **Model**: `claude-opus-4-6` (T1) — requires holistic system judgment
- **Role**: Pre-ship Gate — verifies requirements traceability, API contract compliance, observability, rollback readiness
- **Input**: All docs + running staging environment
- **Output**: `docs/final-review.md` — APPROVED | APPROVED WITH CONDITIONS | BLOCKED
- **Skill**: [`skills/final-reviewer.md`](skills/final-reviewer.md)
- **Human gate**: 🔴 Human must sign off before production deploy
- **Does NOT replace**: code review, security review, or test report — reads those as input

---

### `debugger`
- **Model**: `claude-opus-4-6` (T1) — root cause analysis is highly ambiguous
- **Role**: Bug Hunter / Root Cause Analyst
- **Input**: Bug report, logs, reproduction steps
- **Output**: `docs/bug-report.md`
- **Skill**: [`skills/debugger.md`](skills/debugger.md)
- **Human gate**: 🟡 Hypothesis list surfaced to human before investigation starts

---

### `formatter`
- **Model**: `claude-haiku-4-5-20251001` (T3) — no reasoning, just structure
- **Role**: Output Formatter / Summarizer
- **Input**: Raw agent output
- **Output**: Structured doc, PR description, summary
- **Used by**: orchestrator after aggregating worker results

---

## Model Tier Quick Reference

| Model | Tier | Token cost (relative) | Use for |
|---|---|---|---|
| `claude-opus-4-6` | T1 | $$$ | Orchestrator, ambiguous tasks, high-stakes decisions |
| `claude-sonnet-4-6` | T2 | $$ | Workers — scoped, well-defined tasks |
| `claude-haiku-4-5-20251001` | T3 | $ | Formatting, templating, summarization |

Mixed team ≈ 40% cheaper than all-Opus, minimal quality loss on worker tasks.

---

## Agent Routing Rules

| Trigger | Route to |
|---|---|
| New feature request | orchestrator → SDLC workflow |
| PR opened | orchestrator fans out: code-reviewer + security-reviewer in parallel |
| Bug report | orchestrator → bug-hunt workflow |
| Pre-release | orchestrator → full-verify (3 workers in parallel) |
| Hotfix P1 | skip orchestrator → debugger → implementer directly |
| Performance regression | orchestrator → perf-audit workflow |
