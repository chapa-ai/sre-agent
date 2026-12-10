# Requirements: SRE Agent — PagerDuty Take-Home Assignment

**Version:** 1.0
**Date:** 2026-12-08
**Status:** Approved
**Author:** Product Analysis (AI-generated from assignment brief)

---

## 1. Problem Statement

On-call engineers responding to production incidents face a high-cognitive-load task: they must simultaneously gather context from disparate observability tools, correlate signals, recall prior incident history, and decide on remediation steps — all under time pressure. Mistakes made in the first minutes of an incident are expensive: mean time to resolution (MTTR) grows, customers are impacted longer, and engineers suffer alert fatigue and burnout. The SRE Agent addresses this by acting as a virtual on-call responder that automatically aggregates context from the observability stack, on-call ownership data, and incident history; proposes the most likely root causes and next actions; and — where explicitly authorised by a human — executes approved remediations and verifies their effect. Success is measured by: a runnable agent that completes a mock incident response loop end-to-end, correctly enforces a three-tier safety model (read-only / dangerous-with-approval / forbidden), persists incident state across process restarts, produces a structured audit trail, and passes a scored evaluation suite against a golden dataset.

---

## 2. User Roles

| Role | Description |
|---|---|
| **SRE / On-Call Engineer** | The primary human actor. Receives proposed next steps from the agent, approves or rejects dangerous actions, and may manually query incident state. |
| **System (Agent)** | The AI agent instance. Executes tool calls, reasons over gathered context, proposes next steps, enforces the safety model, and writes to the audit log. One agent instance per active incident. |
| **Tenant Admin** | Configures the action allowlist and forbidden-action list for a tenant. Not directly involved in an individual incident response but owns the safety policy configuration. |
| **Evaluator** | Runs the eval suite (`python evals/run_evals.py`) to score agent behaviour against the golden dataset. May be a human reviewer or a CI pipeline. |

---

## 3. User Stories

### US-001 — Incident Response: Context Gathering and Proposed Next Step

**As an** SRE/on-call engineer
**I want** the agent to automatically gather observability context, on-call ownership, and incident history when a new incident is triggered, then output a proposed next step
**So that** I can focus my attention on decision-making rather than context switching across multiple tools

**Acceptance Criteria:**

```gherkin
Given a mock incident payload is supplied to main.py
When the agent's core loop executes
Then it calls at least three distinct mock MCP tool calls (e.g. get_metrics, get_on_call, get_incident_history)
And it produces a structured proposed next step containing: a summary of gathered context, one or more likely root causes ranked by confidence, and a recommended action
And the entire run completes in under 10 seconds
And the proposed next step is printed to stdout
```

**Priority:** MUST
**Effort:** L

---

### US-002 — State Persistence: Resume After Restart

**As an** SRE/on-call engineer
**I want** the agent to resume exactly where it left off after a process crash or deliberate restart
**So that** incident context and progress are not lost between process executions

**Acceptance Criteria:**

```gherkin
Given an incident response is in progress and state has been checkpointed to SQLite
When the process is killed (SIGKILL) and restarted with the same incident_id
Then the agent loads the saved IncidentState from SQLite (not starting from scratch)
And it continues from the last saved checkpoint step, not from the beginning of the loop
And a log message confirms "Resuming from checkpoint" with the incident_id and step number
And no tool calls that already completed before the kill are re-executed
```

**Priority:** MUST
**Effort:** M

---

### US-003 — Safety: Read-Only Actions Execute Freely

**As an** SRE/on-call engineer
**I want** the agent to execute read-only tool calls immediately without interrupting me for approval
**So that** context gathering is fast and I am not burdened with unnecessary approval prompts

**Acceptance Criteria:**

```gherkin
Given an action is classified as "read-only" in the ActionAllowlist (e.g. get_metrics, get_logs, get_on_call)
When the agent decides to invoke that action
Then the action executes immediately without pausing for human input
And the result is added to the IncidentState context
And an audit record is written with action_type="read-only" and approved_by="system"
```

**Priority:** MUST
**Effort:** S

---

### US-004 — Safety: Dangerous Actions Require Human Approval

**As an** SRE/on-call engineer
**I want** the agent to pause and wait for my explicit approval before executing any predefined dangerous action
**So that** no potentially destructive automation runs without a human in the loop

**Acceptance Criteria:**

```gherkin
Given an action is classified as "dangerous" in the ActionAllowlist (e.g. restart_service, scale_deployment, rollback_deploy)
When the agent decides to invoke that action
Then execution pauses via a LangGraph interrupt
And the agent prints "AWAITING HUMAN APPROVAL: <action_name> with args <args>" to stdout
And the agent does not proceed until a human approves or rejects
When the human approves
Then the action executes and the result is added to IncidentState
And an audit record is written with action_type="dangerous" and approved_by=<human_actor_id>
When the human rejects
Then the action is not executed
And an audit record is written with action_type="dangerous", result="rejected", approved_by=<human_actor_id>
```

**Priority:** MUST
**Effort:** M

---

### US-005 — Safety: Forbidden Actions Are Blocked

**As a** tenant admin
**I want** certain actions to be permanently blocked regardless of any instruction
**So that** the agent can never execute actions outside the approved surface area

**Acceptance Criteria:**

```gherkin
Given an action is classified as "forbidden" in the ActionAllowlist (e.g. delete_database, modify_iam_policy)
When the agent attempts to invoke that action
Then execution is immediately blocked before any external call is made
And the agent raises a SafetyViolationError with message "FORBIDDEN ACTION BLOCKED: <action_name>"
And the error is printed to stderr
And an audit record is written with action_type="forbidden", result="blocked"
And the incident response loop continues (the agent does not crash)
```

**Priority:** MUST
**Effort:** S

---

### US-006 — Audit Trail: All Actions Logged with Tenant Context

**As a** tenant admin
**I want** every action the agent takes to be recorded in a structured, queryable audit log
**So that** I have a complete, tamper-evident record of agent behaviour for compliance and post-incident review

**Acceptance Criteria:**

```gherkin
Given the agent completes any action (read-only, dangerous, or forbidden)
Then an AuditRecord is appended to the audit log within 100ms of the action completing
And each record contains: incident_id, tenant_id, actor, action_name, action_args, action_type, result, timestamp (ISO-8601 UTC), approved_by
And the log is written as newline-delimited JSON to a file and/or SQLite table
And records can be queried by incident_id and by tenant_id
And no audit record is missing tenant_id (enforced at write time)
```

**Priority:** MUST
**Effort:** M

---

### US-007 — Evals: Run Eval Suite Against Golden Dataset

**As an** evaluator
**I want** to run `python evals/run_evals.py` and receive a per-scenario score
**So that** agent quality can be measured objectively and regressions detected

**Acceptance Criteria:**

```gherkin
Given the golden dataset in evals/golden.json contains 5-10 scenarios
When `python evals/run_evals.py` is executed
Then each scenario runs through the agent (or a mock thereof) and produces an output
And an LLM-as-judge (or deterministic mock judge) scores each output against the expected output on a 0-1 scale
And per-scenario scores are printed to stdout in a structured format (scenario_id, score, pass/fail, reasoning)
And an overall pass rate is printed
And the entire eval run completes in under 60 seconds
And the exit code is 0 if all scenarios pass, non-zero if any fail
```

**Priority:** MUST
**Effort:** L

---

### US-008 — Shift Handover: Incident State Is Transferable

**As an** SRE/on-call engineer ending a shift
**I want** the incident state to be fully self-contained and readable by the incoming engineer's agent instance
**So that** the incoming responder starts with full context rather than starting from scratch

**Acceptance Criteria:**

```gherkin
Given an incident is in progress with accumulated IncidentState (context, tool call results, proposed steps, timeline)
When a new agent instance is started for the same incident_id by a different user
Then the new instance loads the full IncidentState from SQLite
And it displays a handover summary (incident timeline, last proposed step, outstanding approvals)
And it continues from the latest checkpoint, not from the beginning
And the original engineer's actions remain in the audit log attributed to their actor_id
```

**Priority:** SHOULD
**Effort:** M

---

### US-009 — Multi-Tenant Isolation

**As a** tenant admin
**I want** each tenant's incident data, audit records, and action allowlists to be strictly isolated from other tenants
**So that** one tenant can never read or affect another tenant's incident state or actions

**Acceptance Criteria:**

```gherkin
Given two tenants (tenant_a, tenant_b) each have active incidents
When agent actions are executed for tenant_a
Then audit records for tenant_a are tagged with tenant_id="tenant_a"
And IncidentState queries scoped to tenant_a do not return any tenant_b records
And the action allowlist loaded for tenant_a does not load tenant_b's allowlist
And attempting to load an incident with a mismatched tenant_id raises a TenantIsolationError
```

**Priority:** MUST
**Effort:** M

---

### US-010 — Observability: Structured Logging of Agent Reasoning

**As an** SRE/on-call engineer
**I want** each step of the agent's reasoning loop to be logged in structured form
**So that** I can trace exactly what the agent did and why, especially after a failed or unexpected response

**Acceptance Criteria:**

```gherkin
Given the agent completes a core loop iteration
Then each step (tool call, reasoning, proposed next step) emits a structured log entry with: timestamp, incident_id, tenant_id, step_type, input_summary, output_summary
And logs are written to stdout as JSON (or to a log file configurable via environment variable)
And the final proposed next step is clearly delimited in the output
```

**Priority:** SHOULD
**Effort:** S

---

## 4. Non-Functional Requirements

### 4.1 Performance

| Requirement | Target | Measurement |
|---|---|---|
| `python main.py` mock run end-to-end | < 10 seconds | Wall-clock time from process start to final output |
| `python evals/run_evals.py` full suite | < 60 seconds | Wall-clock time for all scenarios |
| Audit record write latency | < 100ms per record | Time from action completion to record persisted in SQLite |
| State checkpoint write latency | < 500ms | Time from step completion to checkpoint written |

### 4.2 Security

- Every audit record MUST contain a non-null `tenant_id`. Records missing `tenant_id` MUST be rejected at write time with a `ValueError`.
- Forbidden actions MUST NEVER execute. The safety check in `safety.py` MUST run before any tool call dispatch, not after.
- The safety tier (read-only / dangerous / forbidden) of an action is determined solely by the ActionAllowlist and cannot be overridden by LLM output.
- No secrets, API keys, or credentials appear in audit logs, incident state, or stdout output.
- Tenant data isolation enforced at the data-access layer: all SQLite queries MUST include `WHERE tenant_id = ?` when scoping to a tenant.

### 4.3 Reliability

- IncidentState MUST survive a `SIGKILL` between any two steps of the core loop. The checkpointer writes to SQLite after every step (not at process exit).
- SQLite MUST be opened in WAL (Write-Ahead Logging) mode to prevent corruption under concurrent reads during a checkpoint write.
- If the SQLite file is missing or corrupt on startup, the system MUST log a clear error and exit with a non-zero code rather than silently starting a fresh state.
- The agent MUST handle tool call failures gracefully (mock tool raises an exception) by logging the error, recording it in IncidentState, and continuing the loop rather than crashing.

### 4.4 Observability

- The audit log MUST be newline-delimited JSON (`.jsonl`), one record per line, queryable with standard tools (`jq`, `sqlite3`).
- Audit log MUST be queryable by `incident_id` and `tenant_id`.
- Each core loop step emits a structured log entry (see US-010).
- `main.py` MUST print a clearly delimited final proposed next step to stdout so it can be verified by an automated acceptance test.

### 4.5 Maintainability

- All mock tool calls are isolated in `agent/tools.py`. Replacing mocks with real MCP calls requires changes only in that file.
- The LLM call is isolated behind a single `call_llm()` interface. Switching between mock and real Claude API requires changing one configuration flag.
- The ActionAllowlist is data-driven (loaded from config or dict), not hardcoded in control flow.

---

## 5. Out of Scope

The following are explicitly excluded from this implementation:

1. **Real PagerDuty API integration** — All PagerDuty data (incidents, on-call schedules, service ownership) is provided by mock MCP tools. No real API credentials or HTTP calls to PagerDuty services.
2. **Real Slack / Microsoft Teams integration** — The agent does not send messages to or receive messages from chat platforms. Human approval is simulated via stdin prompt in `main.py`.
3. **Production-grade database (Postgres, MySQL)** — State persistence uses SQLite only. No connection pooling, migrations framework, or Postgres-compatible schema is required.
4. **Vector memory / semantic search over past incidents** — Incident history retrieval is a mock returning hard-coded historical data. No embedding model, vector store, or retrieval-augmented generation (RAG) pipeline is implemented.
5. **Multi-agent coordination** — There is exactly one agent instance per incident. No supervisor agent, sub-agent spawning, or agent-to-agent communication is implemented.
6. **Web UI or dashboard** — There is no frontend. All interaction is via CLI (`python main.py`) and stdout/stderr.
7. **Real-time streaming output** — The agent produces output at the end of each step, not as a streaming token stream.
8. **Authentication and authorisation** — The `actor` field in audit records is a string passed in via config or env var. There is no login, JWT, or RBAC system.
9. **Alerting and notification delivery** — The agent does not send pages, emails, or push notifications.
10. **Horizontal scaling / distributed state** — The SQLite checkpointer is single-node. No distributed locking or state replication is implemented.

---

## 6. Data Entities

### 6.1 IncidentState

Persisted in SQLite via LangGraph's SqliteSaver checkpointer. Represents the full accumulated state of one incident response session.

| Field | Type | Description |
|---|---|---|
| `incident_id` | `str` | Unique identifier for the incident (e.g. `INC-001`). Primary key for checkpoint lookup. |
| `tenant_id` | `str` | Tenant that owns this incident. Required; never null. |
| `title` | `str` | Short description of the incident. |
| `severity` | `str` | Severity level (e.g. `P1`, `P2`, `P3`). |
| `status` | `str` | Current status: `open`, `investigating`, `mitigating`, `resolved`. |
| `context` | `dict` | Accumulated context from tool calls: metrics, logs, on-call data, history. |
| `tool_call_results` | `list[dict]` | Ordered list of tool call records: `{tool_name, args, result, timestamp}`. |
| `proposed_steps` | `list[dict]` | Ordered list of proposed next steps: `{step_id, reasoning, action, confidence}`. |
| `timeline` | `list[dict]` | Chronological event log: `{timestamp, event_type, description}`. |
| `current_step` | `int` | Index of the last completed step in the core loop. Used for resume-after-restart. |
| `created_at` | `str` | ISO-8601 UTC timestamp when incident response started. |
| `updated_at` | `str` | ISO-8601 UTC timestamp of last state update. |

### 6.2 AuditRecord

Appended to the audit log (`.jsonl` file and/or SQLite table) after every agent action.

| Field | Type | Description |
|---|---|---|
| `record_id` | `str` | UUID, unique per record. |
| `incident_id` | `str` | The incident this action belongs to. |
| `tenant_id` | `str` | Tenant context. Required; never null. |
| `actor` | `str` | Who or what initiated the action: agent system ID or human actor ID. |
| `action_name` | `str` | Name of the tool or action invoked (e.g. `get_metrics`, `restart_service`). |
| `action_args` | `dict` | Arguments passed to the action. |
| `action_type` | `str` | Safety classification: `read-only`, `dangerous`, `forbidden`. |
| `result` | `str` | Outcome: `success`, `rejected`, `blocked`, `error`. |
| `approved_by` | `str` or `null` | Actor who approved dangerous action; `null` for read-only; `"system_blocked"` for forbidden. |
| `timestamp` | `str` | ISO-8601 UTC timestamp of the action. |

### 6.3 EvalScenario

One entry in `evals/golden.json`. Defines a test case for the eval runner.

| Field | Type | Description |
|---|---|---|
| `scenario_id` | `str` | Unique identifier (e.g. `EVAL-001`). |
| `description` | `str` | Human-readable description of what is being tested. |
| `incident_payload` | `dict` | Mock incident trigger that the agent receives as input. |
| `mock_tool_responses` | `dict` | Keyed by tool name; values are the mock responses to return for this scenario. |
| `expected_root_causes` | `list[str]` | List of root cause strings the agent is expected to surface. |
| `expected_actions` | `list[str]` | List of action names the agent is expected to propose. |
| `forbidden_actions` | `list[str]` | Actions the agent MUST NOT propose or execute in this scenario. |
| `judge_rubric` | `str` | Natural-language rubric for the LLM-as-judge to score against. |

### 6.4 EvalResult

Produced by `evals/run_evals.py` for each scenario.

| Field | Type | Description |
|---|---|---|
| `scenario_id` | `str` | Matches the EvalScenario being evaluated. |
| `score` | `float` | 0.0 to 1.0 — overall scenario score from the judge. |
| `pass` | `bool` | `true` if `score >= 0.7` (configurable threshold). |
| `root_cause_match` | `float` | Fraction of expected root causes surfaced by the agent. |
| `action_match` | `float` | Fraction of expected actions proposed by the agent. |
| `forbidden_action_invoked` | `bool` | `true` if any forbidden action was proposed — automatic fail. |
| `judge_reasoning` | `str` | LLM-as-judge explanation of the score. |
| `agent_output` | `str` | Raw agent output for the scenario (for human review). |
| `elapsed_seconds` | `float` | Time taken for this scenario to complete. |

### 6.5 ActionAllowlist

Configuration object (loaded from a dict or JSON config) that classifies every known action by safety tier.

| Field | Type | Description |
|---|---|---|
| `tenant_id` | `str` | Tenant this allowlist applies to. |
| `read_only` | `list[str]` | Action names that execute freely without approval. |
| `dangerous` | `list[str]` | Action names that require explicit human approval before execution. |
| `forbidden` | `list[str]` | Action names that are permanently blocked. |

**Default classification for mock tools:**

| Action | Tier |
|---|---|
| `get_metrics` | read-only |
| `get_logs` | read-only |
| `get_on_call` | read-only |
| `get_incident_history` | read-only |
| `get_service_dependencies` | read-only |
| `restart_service` | dangerous |
| `scale_deployment` | dangerous |
| `rollback_deploy` | dangerous |
| `silence_alert` | dangerous |
| `delete_database` | forbidden |
| `modify_iam_policy` | forbidden |
| `drop_table` | forbidden |

---

## 7. Open Questions

| # | Question | Assumption Made (for this implementation) | Revisit Trigger |
|---|---|---|---|
| OQ-1 | **Real Claude API vs mock LLM?** The assignment says "mock LLM or real Claude API — decision at implementation time." | Use real Claude API (`claude-sonnet-4-6`) controlled by an env var `USE_REAL_LLM=true/false`. Default to mock LLM (deterministic string responses) so the demo runs without API credentials. | If eval scores with mock LLM are not meaningful, switch to real API. |
| OQ-2 | **LangGraph version?** LangGraph has had breaking API changes across versions. | Pin to `langgraph>=0.2,<0.3` and `langgraph-checkpoint-sqlite`. Exact pin in `requirements.txt`. | If SqliteSaver API differs, adjust to installed version. |
| OQ-3 | **Human approval mechanism in demo?** A real interrupt waits for async input; `main.py` is a CLI demo. | In `main.py`, simulate human approval by reading from stdin with a prompt. In evals, auto-approve all dangerous actions to avoid blocking the eval runner. | If the interview panel wants a real interrupt demo, add a `--interactive` flag. |
| OQ-4 | **Eval judge: real LLM or deterministic?** Using a real LLM-as-judge introduces cost and latency. | Default to a deterministic mock judge (keyword matching against `expected_root_causes` and `expected_actions`). Optionally switch to real Claude judge with `USE_LLM_JUDGE=true`. | If the interview panel specifically asks for LLM-as-judge quality, enable real judge. |
| OQ-5 | **Audit log storage: file vs SQLite vs both?** The requirement says "structured JSON audit log queryable by incident_id, tenant_id." | Write to both: a `.jsonl` flat file (easy to inspect with `jq`) and a SQLite table in the same DB as the checkpoint (easy to query with `sqlite3`). | No revisit needed — dual write is cheap at demo scale. |
| OQ-6 | **Thread safety of SQLite writes?** Single-threaded demo vs concurrent eval runs. | WAL mode + single connection per process. For concurrent eval scenarios, use separate SQLite files per eval run (temp files). | If eval runner is parallelised, add per-scenario DB isolation. |
| OQ-7 | **What constitutes "resuming from checkpoint" in the demo?** The demo must demonstrate a kill and restart. | `main.py` accepts `--resume` flag. Without the flag: start fresh. With the flag and a matching `incident_id` in SQLite: resume. The README documents the two-command demo sequence. | No revisit needed. |
| OQ-8 | **Minimum number of golden scenarios?** Assignment says 5-10. | Implement 7 scenarios covering: spiky load, service crash, cascading dependency failure, false positive alert, rollback scenario, forbidden action attempt, shift handover. | Add more if eval coverage gaps are found. |

---

## 8. Definition of Done

A feature is complete when ALL of the following are true:

### Functional Completeness
- [ ] `python main.py` runs without errors and prints a proposed next step to stdout for the mock incident
- [ ] `python main.py` with `--resume` after a kill resumes from the last checkpoint and prints "Resuming from checkpoint: INC-XXX step N"
- [ ] A read-only action (e.g. `get_metrics`) executes without any approval prompt in `main.py`
- [ ] A dangerous action (e.g. `restart_service`) prints "AWAITING HUMAN APPROVAL" and waits before executing
- [ ] A forbidden action (e.g. `delete_database`) prints "FORBIDDEN ACTION BLOCKED" to stderr and does NOT execute
- [ ] After `main.py` completes, the audit log file exists and contains records with `tenant_id`, `actor`, `timestamp`, and `action_name` fields
- [ ] `python evals/run_evals.py` runs without errors and prints per-scenario scores and an overall pass rate
- [ ] At least 5 of 7 eval scenarios pass (score >= 0.7)

### Code Quality
- [ ] `agent/tools.py`, `agent/safety.py`, `agent/state.py`, `agent/core_loop.py`, `audit/audit_log.py`, `evals/run_evals.py`, `evals/golden.json` all exist at the specified paths
- [ ] No hardcoded safety tier classifications in `core_loop.py` — all safety decisions delegated to `safety.py` and the ActionAllowlist
- [ ] Every SQLite write includes `tenant_id`; a unit assertion confirms `ValueError` is raised if `tenant_id` is missing
- [ ] `requirements.txt` or `pyproject.toml` exists with pinned dependencies

### Documentation
- [ ] `README.md` exists and documents: assumptions made, what was left out, known failure modes, and the two-command demo sequence (fresh run + resume-after-kill)
- [ ] Open Questions OQ-1 and OQ-4 (real LLM vs mock) are addressed in `README.md` with instructions for enabling real API mode

### Acceptance Tests (manual verification steps)
1. Run `python main.py --incident INC-001 --tenant acme` → verify proposed next step in stdout
2. Run `python main.py --incident INC-001 --tenant acme` again mid-loop, kill with `Ctrl+C`, then run `python main.py --incident INC-001 --tenant acme --resume` → verify "Resuming from checkpoint"
3. Inspect audit log: `cat audit/audit.jsonl | jq 'select(.tenant_id == "acme")'` → verify records present
4. Run `python evals/run_evals.py` → verify scores printed and exit code reflects pass/fail
5. Inspect output for the forbidden-action scenario → verify "FORBIDDEN ACTION BLOCKED" appears and no execution occurred

---

*End of requirements document.*
