# SRE Agent — PagerDuty Take-Home Assignment

AI-powered SRE incident responder. Take-home for Senior AI Engineer (P4) position at PagerDuty.

## Quick Start

```
/sdlc <feature request>
```

---

## Assignment Source

Full assignment description: `docs/assignment.pdf` — read it before starting any phase.

## Assignment Context

**PagerDuty SRE Agent** acts as a virtual on-call responder. When an incident triggers, it:
- Gathers context from observability stack, on-call data, service ownership, past incidents
- Suggests root causes and next actions
- Runs approved automations (with explicit human authorization)
- Works alongside humans in Slack/Teams/PagerDuty console
- Carries memory forward so the next incident starts further ahead

### Constraints (from assignment)
- One responder ↔ one agent instance per incident
- Third-party data available only through MCP tool calls
- Read-only actions + small set of predefined actions requiring human approval
- No autonomous actions
- Multi-tenant SaaS deployment

---

## What to Build

### Session 1 — Core agent (runnable code required)
Deep dives in code:
1. **State** — incident state persists across process restart; shift handover works
2. **Actions and safety** — allowlist: read-only executes freely; predefined dangerous actions require human approval (interrupt); forbidden actions are blocked

Also needed: runnable core loop (incident → tool calls → reasoning → proposed next step).

### Session 2 — Production (code required)
Deep dives in code:
1. **Evals** — golden dataset + eval runner + LLM-as-judge
2. **Audit trail** — every agent action logged with tenant_id, actor, timestamp, action

---

## Acceptance Criteria

| Component | Criterion |
|---|---|
| Core loop | `python main.py` runs, outputs proposed next step for a mock incident |
| State | Kill process, restart — agent resumes from saved state, not from scratch |
| Safety | read-only → executes; dangerous → prints "awaiting human approval"; forbidden → blocked with error |
| Evals | `python evals/run_evals.py` outputs per-scenario scores |
| Audit trail | After run, audit log contains all agent actions with tenant_id, actor, timestamp |

---

## Evaluation Criteria (from PDF)

1. Operational reasoning — spiky load, partial failure, humans under stress (not reference architecture)
2. Dual concerns — LLM-specific (non-determinism, context limits, eval, cost) + distributed systems simultaneously
3. Self-critique — find failure modes in own design before interviewer does
4. Trade-off explanation — clear reasoning, handles counter-arguments

---

## Target Project Structure

```
sre-agent/
├── CLAUDE.md
├── README.md                  # assumptions, what was left out, where it breaks
├── main.py                    # demo run
├── agent/
│   ├── core_loop.py           # incident → tool calls → reasoning → next step
│   ├── state.py               # checkpointer (SQLite), incident state persistence
│   ├── safety.py              # action allowlist + human approval interrupt
│   └── tools.py               # mock MCP tool calls
├── evals/
│   ├── golden.json            # golden dataset (5-10 scenarios)
│   └── run_evals.py           # eval runner + LLM-as-judge mock
└── audit/
    └── audit_log.py           # structured audit trail
```

---

## Tech Stack
- Python 3.13
- LangGraph (state graph + interrupt for human-in-the-loop)
- SQLite (checkpointer for state persistence)
- Mock MCP tools (no real external calls)
- Mock LLM (or real Claude API — decision at implementation time)

---

## Directory Layout

```
CLAUDE.md               # This file — entry point
.claude/commands/       # Slash commands (/sdlc, /pr-review, /hotfix)
ai/
  agents.md             # Agent registry
  config/               # Models, human gates, orchestrator pattern
  workflows/            # SDLC, bug-hunt, etc.
  skills/               # analyst, architect, implementer, reviewer, tester...
docs/                   # Generated: requirements.md, tech-design.md, etc.
```

---

## Core Principles (adapted for this project)

1. **Human gates on dangerous actions** — agent proposes, human approves
2. **State survives restarts** — checkpointer in SQLite, migrate to Postgres in prod
3. **Tenant isolation** — every action tagged with tenant_id
4. **Mocks for everything external** — tools, incident data, model call if needed
5. **README is honest** — assumptions, omissions, failure modes stated explicitly
