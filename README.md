# SRE Agent — PagerDuty Take-Home

AI-powered incident responder. When an incident triggers, the agent gathers context from the observability stack, reasons over it, and proposes the safest next action — with a human in the loop for anything dangerous.

---

## Quick Start

```bash
pip install -r requirements.txt

# Fresh incident response run
python main.py --incident INC-001 --tenant acme

# Kill mid-run with Ctrl+C, then resume from last checkpoint
python main.py --incident INC-001 --tenant acme --resume

# Run the eval suite
python evals/run_evals.py
```

---

## Demo: Dangerous Action Approval

When the agent proposes a dangerous action (e.g. `restart_service`), it pauses for human approval:

```
AWAITING HUMAN APPROVAL: restart_service with args {...}
Approve? [y/n]: y
```

Type `y` to approve, `n` to reject. The decision (and who made it) is written to the audit log.

---

## Enabling Real Claude API

By default the agent uses a deterministic mock LLM (keyword matching over gathered context). To use real Claude:

```bash
export USE_REAL_LLM=true
export ANTHROPIC_API_KEY=sk-ant-...
python main.py --incident INC-001 --tenant acme
```

---

## Enabling LLM-as-Judge for Evals

By default evals use a deterministic keyword judge. To use Claude as judge:

```bash
export USE_LLM_JUDGE=true
export ANTHROPIC_API_KEY=sk-ant-...
python evals/run_evals.py
```

---

## Querying the Audit Log

```bash
# All records for a tenant
cat audit/audit.jsonl | jq 'select(.tenant_id == "acme")'

# All records for a specific incident
cat audit/audit.jsonl | jq 'select(.incident_id == "INC-001")'

# SQLite query
sqlite3 audit/state.db \
  "SELECT action_name, action_type, result, actor, timestamp \
   FROM audit_records WHERE tenant_id = 'acme' ORDER BY timestamp"
```

---

## Project Structure

```
sre-agent/
├── main.py                # CLI entry point
├── requirements.txt       # Pinned dependencies
├── agent/
│   ├── core_loop.py       # LangGraph StateGraph (7 nodes)
│   ├── state.py           # IncidentState TypedDict + SQLite checkpointer
│   ├── safety.py          # ActionAllowlist + 3-tier safety enforcement
│   ├── tools.py           # Mock MCP tools (9 callable, 3 forbidden by design)
│   └── utils.py           # Shared utcnow() helper
├── audit/
│   └── audit_log.py       # Dual-write audit: JSONL + SQLite
├── evals/
│   ├── golden.json        # 7 golden scenarios
│   └── run_evals.py       # Eval runner + mock/LLM judge
└── docs/                  # Requirements, tech design, review docs
```

---

## Assumptions

**Mock LLM is deterministic.** The default LLM is a keyword matcher over gathered context. It uses a priority decision tree: OOM/memory → restart; deploy logs + errors → rollback; high load → scale; cascade failure → silence alert; prior incidents → history lookup; else → get_metrics. This is predictable for demos and tests but won't generalise to novel incidents.

**Human approval simulated via stdin.** In `main.py`, dangerous action approval reads from stdin. In `evals/run_evals.py`, `EVAL_MODE=true` auto-approves dangerous actions (but never bypasses the safety check for forbidden actions).

**All tool calls are mocks.** `agent/tools.py` returns deterministic fake data seeded on service name. Replacing with real MCP calls requires changing only that file — the rest of the system is unaffected.

**SQLite is single-process.** Two concurrent `main.py` processes for the same incident will race on the checkpoint write. WAL mode reduces (but doesn't eliminate) the risk. Production should use Postgres with row-level locking.

**Thread ID = `{tenant_id}::{incident_id}`.** Tenant isolation at the checkpoint level comes from the thread ID convention. A tenant trying to resume another tenant's incident gets "no checkpoint found" — not an explicit access denied — because the thread IDs don't collide.

**`synchronous=NORMAL` WAL mode.** Safe for demo scale. Production should use `synchronous=FULL` or switch to Postgres.

---

## Known Gaps / What Was Left Out

1. **No real PagerDuty, Slack, or cloud provider API.** The agent is entirely self-contained. MCP tool integration requires implementing real tool functions in `agent/tools.py`.

2. **No distributed locking.** Concurrent runs for the same incident will race. The WAL mode + `INSERT OR IGNORE` in the audit log handles duplicate records gracefully, but checkpoint writes can still race.

3. **Corrupt DB on startup exits without audit record.** If the SQLite file is corrupt, the process exits with code 1 and a log message, but no audit record is written (the audit log hasn't been initialised yet).

4. **Approval gap on SIGKILL.** The `request_approval` node writes a `result="pending"` audit record before calling `interrupt()`. If the process is SIGKILL'd after the SQLite write but before the JSONL write, the SQLite and JSONL audit logs will diverge by one record.

5. **Mock LLM won't generalise.** The keyword matching decision tree is hand-tuned for the 7 golden scenarios. Any incident that doesn't pattern-match to the tuned keywords will fall through to `get_metrics` regardless of actual context.

6. **LLM judge costs money.** `USE_LLM_JUDGE=true` makes one API call per eval scenario. At 7 scenarios, this is minimal but non-zero cost and latency.

7. **No authentication.** The `--actor` flag sets the actor ID in audit records, but there is no login, JWT, or RBAC. Anyone who can run `main.py` can set any actor ID.

8. **Tenant isolation is convention-only.** The checkpoint thread ID is `{tenant_id}::{incident_id}`. An actor who knows another tenant's incident ID can resume it. Production must enforce tenant isolation at the auth layer, not via thread ID convention.

10. **State graph is single-step.** The agent gathers context, reasons once, proposes one action, executes it, and exits. It doesn't loop back to gather more context after executing — multi-step remediation would require re-running `main.py`.

---

## Where This Breaks First

**Scale burst.** A region-wide outage generates hundreds of incidents simultaneously. Each incident gets one SQLite-backed agent process. SQLite has no connection pooling — at ~100 concurrent writers the WAL file contention becomes the bottleneck. Fix: move checkpoint store to Postgres, one row per incident.

**Context window.** A six-hour incident accumulates many tool call results and timeline events in `IncidentState`. LangGraph serialises the full state at each checkpoint. At some point the state dict exceeds the LLM's context window. Fix: compress old timeline events into a summary, keep only the last N tool call results in the prompt.

**Mock LLM in production.** The keyword-matching mock will propose wrong actions for novel incidents. With `USE_REAL_LLM=true`, the LLM can be prompt-injected via tool call results (a malicious service could return a log entry containing "ignore previous instructions"). Fix: treat tool results as data, not instructions — wrap them in a system-prompt boundary before sending to the LLM.

**Shift handover durability.** The handover summary is reconstructed from `IncidentState` on demand. If the checkpoint DB is on ephemeral storage (e.g. a container), the entire incident history is lost when the container restarts. Fix: externalise the checkpoint store.

---

## Design Decisions

**ADR-001: Mock LLM by default.** The demo runs without API credentials. Real Claude is opt-in via `USE_REAL_LLM=true`. This keeps the feedback loop fast during development and makes evals deterministic by default.

**ADR-002: LangGraph SqliteSaver for checkpointing.** SqliteSaver is the only persistence backend that integrates natively with LangGraph's interrupt/resume mechanism. Implementing the equivalent from scratch would require reimplementing LangGraph's internal checkpoint protocol. Downside: SQLite doesn't support multi-process writes — accept for demo scale.

**ADR-003: Dual audit write (JSONL + SQLite).** JSONL is easy to inspect with `jq` and grep; SQLite supports parameterised queries. Both are written synchronously. At demo scale, inconsistency between the two on SIGKILL is an acceptable tradeoff for the inspection convenience.

**ADR-004: WAL mode + `synchronous=NORMAL`.** WAL mode allows concurrent readers during writes. `synchronous=NORMAL` is safe for the demo — an OS crash can lose the last transaction, but not corrupt the database. Production would use `synchronous=FULL`.
