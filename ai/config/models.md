# Model Tiering

Opus for orchestrators, Sonnet for workers, Haiku for formatting. Saves ~40% vs all-Opus with minimal quality loss. Fable is available as an opt-in T0 escalation for the rare task where stakes and complexity both justify its cost.

---

## Tier Assignment

| Tier | Model | Use When |
|---|---|---|
| **T0 — Escalation** | `claude-fable-5` | Opt-in only — see [Use Fable (T0)](#use-fable-t0-when) below. Not a default for any agent. |
| **T1 — Orchestrator** | `claude-opus-4-6` | Decomposing complex tasks, making architectural decisions, aggregating multi-agent results, ambiguous or high-stakes reasoning |
| **T2 — Worker** | `claude-sonnet-4-6` | Implementing a specific iteration, writing tests, running a scoped review pass, single-domain analysis |
| **T3 — Formatter** | `claude-haiku-4-5-20251001` | Summarizing output, generating boilerplate, converting formats, filling templates |

**Not used**: `claude-mythos-5` (Fable-equivalent capability without safety classifiers, limited availability via Project Glasswing). Never bind any agent or workflow to it — no legitimate role in this pipeline needs its unfiltered behavior, and its restricted availability would make workflows non-reproducible outside that program.

---

## Decision Rules

### Use Fable (T0) when:
- The task is genuinely both high-stakes *and* high-complexity — not just one or the other (routine high-stakes work still belongs on Opus)
- The task needs the full 1M-token context window in one pass — e.g. reviewing a large diff or design against the *entire* existing codebase instead of chunked/RAG'd excerpts
- A design-reviewer or final-reviewer pass touches security, payments, or the core data model, where the cost of a missed issue clearly outweighs 2x Opus pricing
- Escalation must be a deliberate, one-off choice per invocation — never a blanket default for an agent role. Default every agent to its assigned tier; reach for Fable only when a specific run's stakes/complexity warrant it, and note why in `docs/decisions.md`.

### Use Opus (T1) when:
- Task requires holding multiple competing constraints simultaneously
- Output will gate downstream agents (design review, plan review)
- Error here propagates to many workers (orchestrator role)
- Task involves security or data model decisions
- Ambiguity requires judgment, not just execution

### Use Sonnet (T2) when:
- Task is clearly scoped (implement iteration N, review file X)
- Input is well-defined (existing tech design, approved plan)
- Single-domain work (backend only, frontend only, tests only)
- Reversible — mistakes caught by the next review gate

### Use Haiku (T3) when:
- Pure formatting or templating (no reasoning required)
- Generating repetitive boilerplate from a spec
- Summarizing structured output into a shorter form
- Filling in a known doc template with provided values

---

## Per-Agent Model Assignments

| Agent | Model | Reason |
|---|---|---|
| orchestrator | Opus | Decomposes task, routes to workers, aggregates |
| analyst | Opus | Ambiguous input, sets foundation for everything downstream |
| architect | Opus | High-stakes design, constraints across layers |
| design-reviewer | Opus | Must catch what architect missed |
| plan-reviewer | Opus | Risk assessment requires broad judgment |
| planner | Sonnet | Mechanical decomposition of approved design |
| implementer | Sonnet | Scoped per iteration, well-defined input |
| code-reviewer | Sonnet | Single-pass over known diff |
| security-reviewer | Sonnet | Checklist-driven, well-defined patterns |
| tester | Sonnet | Test writing is scoped, reproducible |
| debugger | Opus | Root cause analysis is highly ambiguous |
| formatter/summarizer | Haiku | No reasoning, just structure |
| design-reviewer / final-reviewer (escalated) | Fable (T0, opt-in) | Only when the specific run is both high-stakes and high-complexity — see [Use Fable (T0)](#use-fable-t0-when) |

---

## Pricing Reference (per 1M tokens, input / output)

| Model | Price | Notes |
|---|---|---|
| `claude-fable-5` | $10 / $50 | T0 — 2x Opus cost, reserve for opt-in escalations only |
| `claude-opus-4-6` | $5 / $25 | T1 |
| `claude-sonnet-4-6` | $2 / $10 through 2026-08-31, then $3 / $15 | T2 — re-check the ~40%-cheaper-than-all-Opus estimate after the price change lands |
| `claude-haiku-4-5-20251001` | $1 / $5 | T3 |

---

## Context Management

Claude Code compacts conversation history automatically as it approaches the context limit — no manual `/compact` step needed mid-workflow.

What still matters for long SDLC runs: keep the durable state in `docs/` files (`requirements.md`, `tech-design.md`, `implementation-plan.md`, `decisions.md`), not in conversation history. Auto-compaction summarizes chat, but it can't reconstruct a decision that was never written to a file — so orchestrator/worker outputs should land in `docs/` as they're produced, not stay implicit in the transcript.
