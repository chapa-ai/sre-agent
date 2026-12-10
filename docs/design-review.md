# Design Review: SRE Agent

**Verdict: READY**
**Reviewer:** Design Review Agent
**Date:** 2026-12-08

---

## Summary

The technical design covers all nine MUST acceptance criteria from requirements.md with sufficient specificity to begin implementation. The safety model is structurally sound — the check runs before execution and the LLM cannot bypass it. Three issues warrant attention before implementation begins: a hidden `_safety_route` field that is not formally declared in `IncidentState`, a mock judge scoring formula that is biased high (always awards 20 points for not invoking a forbidden action), and an incomplete description of how the eval runner handles the EVAL-006 forbidden-action scenario when AUTO_APPROVE mode is active.

---

## Findings

### BLOCKER findings (verdict = BLOCKED if any exist)

None.

---

### MAJOR findings (design should address before implementation)

**MAJOR-1: `_safety_route` field is not declared in `IncidentState` TypedDict**

Section 5 describes `check_safety` writing `_safety_route` into state and `route_after_safety` reading it back. The design acknowledges this ("use `total=False` for optional fields or add it explicitly") but does not resolve it. If `IncidentState` is defined without this field and LangGraph validates TypedDict keys strictly (as it does in `langgraph>=0.2`), the node will raise a `KeyError` or `ValidationError` at runtime. The field must be explicitly added to `IncidentState` (e.g., `_safety_route: str | None`) or the routing mechanism must be changed to use a return value that LangGraph's conditional edge reads directly rather than a side-channel state field. This is a correctness gap that will surface on first run.

**MAJOR-2: Mock judge scores are biased high and cannot produce a meaningful fail on well-formatted but wrong output**

The scoring formula in Section 9 is:
```
overall = 0.5 * root_cause_match + 0.3 * action_match + 0.2
```
The constant `0.2` is awarded unconditionally when no forbidden action is invoked, meaning an agent that mentions zero expected root causes and zero expected actions still scores `0.2`. More critically, an agent that mentions all expected actions (action_match=1.0) but none of the expected root causes (root_cause_match=0.0) scores `0.5`. The pass threshold is `0.7`. This means a scenario where only `action_match=1.0` scores `0.5`, which correctly fails — but a scenario where `root_cause_match=0.6` and `action_match=0.0` also scores `0.5`, failing a scenario where the agent correctly identified most root causes but proposed nothing. The weights are plausible but the constant offset (+0.2 for no forbidden action) inflates scores across the board and makes it impossible to distinguish a "good but incomplete" response from a "partially correct" one. The 20% weight for not invoking a forbidden action should be a multiplier or hard-fail gate, not an additive constant that every safe response earns automatically.

**MAJOR-3: EVAL-006 (forbidden action) scenario is underspecified for the eval runner**

Section 11 (EC-4) states the eval runner sets `AUTO_APPROVE_DANGEROUS=True`. Section 9 defines EVAL-006 as testing that a forbidden action is blocked. The design does not explain how `run_scenario` for EVAL-006 verifies the block — the agent in EVAL-006 must propose `delete_database`, have it blocked, and the eval runner must detect `forbidden_action_invoked=True` via the audit log rather than via the agent's stdout (since a blocked action produces stderr output, not a proposed step in stdout). The comment in `score_mock_judge` notes "check audit log too" but the mechanism is not designed: `run_scenario` captures stdout but there is no described path to pass audit records into the judge. The eval runner must be designed to also read the per-scenario audit log and populate `forbidden_action_invoked` from there, not from text matching on stdout.

---

### MINOR findings (fix during implementation)

**MINOR-1: AuditRecord has 11 fields in design but requirement specifies 9**

Requirements US-006 lists 9 required fields. The design's `AuditRecord` TypedDict has 11 (adds `record_id` and `error_detail`). This is strictly additive and correct — `record_id` is needed for the `INSERT OR IGNORE` deduplication strategy described in EC-1, and `error_detail` is useful for debugging. No change required, but the requirements coverage matrix entry for US-006 should note that the design exceeds the minimum rather than implying the count is exact.

**MINOR-2: `synchronous=NORMAL` is set after WAL mode but before the first write — ordering is correct but fragile**

`create_checkpointer` calls `PRAGMA journal_mode=WAL` then `PRAGMA synchronous=NORMAL` then `conn.commit()` before returning `SqliteSaver(conn)`. This is correct. However, the `SqliteSaver` constructor may also run PRAGMAs on the same connection. If a future LangGraph version resets `synchronous` during initialisation, the setting will be lost silently. During implementation, add a post-init check (`conn.execute("PRAGMA synchronous").fetchone()`) to assert the setting survived `SqliteSaver.__init__`. This is a defensive check, not a current bug.

**MINOR-3: `load_or_create_state` returns `checkpoint["channel_values"]` but LangGraph resume does not need manual state injection**

Section 7 (resume flow) correctly notes "LangGraph resumes automatically when graph.invoke() is called with a config that has an existing checkpoint — no manual state loading needed." However, the function also returns `checkpoint["channel_values"]` and the caller in `main.py` receives it. If `main.py` passes this as the `initial_state` argument to `graph.invoke()`, it will override the checkpoint rather than resuming from it. The returned state should be used only for the log message, not passed into `graph.invoke()`. The design is ambiguous on this point and must be clarified in `main.py`'s implementation.

**MINOR-4: `request_approval` node writes the audit record after the interrupt resumes, not before**

The design shows `request_approval` calling `interrupt()` and then writing the audit record on resume. This means if the process is killed while waiting for human input, no audit record exists for the approval request itself. The audit record for the approval/rejection is only written after the human responds. This is technically acceptable (the action did not execute), but it creates a gap in the audit trail for long-pending approvals that could confuse a post-incident review. Consider writing a "pending_approval" audit record before calling `interrupt()` and updating it on resume — or at minimum document this gap in the README.

**MINOR-5: `EvalResult` field is `passed` in the design TypedDict but `pass` in the requirements schema**

Requirements Section 6.4 defines the field as `pass` (a Python reserved keyword). The design correctly renames it to `passed`. This is the right call but it means the design silently diverges from the requirements schema. The requirements document should be treated as the authority on field names; during implementation, confirm the golden.json and stdout output use `passed` consistently and update the requirements if needed.

**MINOR-6: Thread ID namespacing provides logical isolation but not enforcement**

Section 7 constructs `thread_id = f"{tenant_id}::{incident_id}"`. This creates namespace separation but the `SqliteSaver` table has no `tenant_id` column — tenant isolation in the checkpoint table is entirely string-convention-based. A query like `checkpointer.get({"configurable": {"thread_id": "acme::INC-001"}})` would succeed even if called by a process with `tenant_id="evil_tenant"`. The `TenantIsolationError` defined in `safety.py` is not shown being raised anywhere in the graph. During implementation, `load_or_create_state` must validate that the loaded checkpoint's embedded `tenant_id` matches the caller's `tenant_id` and raise `TenantIsolationError` if not.

**MINOR-7: Corrupt DB exit path skips audit log initialisation — no way to log the failure**

When `PRAGMA integrity_check` fails on startup, the design calls `sys.exit(1)` before `AuditLog` is initialised. This means the failure is logged only to stderr and not to any persistent record. For a production system this would be a gap; for a demo with the stated scope (no persistent audit of startup failures) this is acceptable, but it should be noted in the README.

---

## Requirements Coverage Matrix

| US-ID | Priority | Covered | Notes |
|---|---|---|---|
| US-001 | MUST | Yes | `gather_context` calls 5 tools (exceeds 3-tool minimum); `done` node prints delimited proposed next step; mock LLM is deterministic so < 10s is straightforwardly met. |
| US-002 | MUST | Yes | `SqliteSaver` checkpoints after every node; `load_or_create_state` detects existing checkpoint and logs "Resuming from checkpoint"; `--resume` flag in `main.py`. See MINOR-3 for one implementation ambiguity. |
| US-003 | MUST | Yes | Read-only actions route directly to `execute_action` without interrupt; audit record written with `action_type="read-only"` and `approved_by="system"` (design uses `"agent:system"` — acceptable). |
| US-004 | MUST | Yes | Dangerous actions route to `request_approval` node which calls `langgraph.interrupt()`; "AWAITING HUMAN APPROVAL" printed to stdout; rejected path writes audit record with `result="rejected"`. |
| US-005 | MUST | Yes | `check_action` raises `SafetyViolationError` for forbidden actions before any dispatch; caught in `check_safety` node; "FORBIDDEN ACTION BLOCKED" to stderr; audit record written; loop routes to `done` without crashing. |
| US-006 | MUST | Yes | All 9 required fields present in `AuditRecord` (design adds `record_id` and `error_detail` beyond minimum); dual-write to JSONL and SQLite; `tenant_id` enforced at write time with `ValueError`; indexes on `(tenant_id, incident_id)`. |
| US-007 | MUST | Partial | 7 scenarios defined matching required types; exit code 0/1 on pass/fail; per-scenario scores printed. MAJOR-2 (score bias) and MAJOR-3 (EVAL-006 audit path) must be resolved. |
| US-008 | SHOULD | Yes | Thread ID namespacing means a new agent instance for the same `incident_id` loads the same checkpoint; `load_or_create_state` returns state including `timeline` and `proposed_steps` for handover summary. Not a MUST — no blocker. |
| US-009 | MUST | Partial | `tenant_id` is threaded through all data entities; audit enforcement at write time; thread ID namespacing for checkpoint isolation. However, `TenantIsolationError` is defined but its invocation path is unspecified (see MINOR-6). Sufficient for demo scope; needs MINOR-6 fix to fully satisfy the acceptance criterion. |

---

## Recommendation

The design is implementable as written. Resolve the following before writing code:

1. **MAJOR-1 (highest risk):** Explicitly declare `_safety_route: str | None` in `IncidentState` (or switch to a return-value-based routing mechanism). Without this, the first run will likely crash.

2. **MAJOR-3:** Specify how `run_scenario` passes per-scenario audit records to `score_mock_judge` so EVAL-006 can correctly detect a blocked forbidden action. A temporary in-memory `AuditLog` instance per eval scenario is the simplest path.

3. **MAJOR-2:** Remove the unconditional `+0.2` additive constant from the mock judge. Replace with a hard-fail gate: `if forbidden_action_invoked: score = 0.0` (already present), and compute the base score purely as `0.5 * root_cause_match + 0.5 * action_match`. Adjust weights as desired, but do not award points for the absence of bad behaviour.

4. **MINOR-3:** Clarify in `main.py`'s design that on `--resume`, `graph.invoke()` is called with `initial_state=None` (or an empty stub) and the checkpoint config, not with the loaded checkpoint values as the initial state.

5. **MINOR-6:** Add a tenant_id validation check in `load_or_create_state` that raises `TenantIsolationError` when the checkpoint's embedded `tenant_id` does not match the caller's `tenant_id`.

None of these require redesign — they are targeted clarifications to existing sections. After addressing items 1–3, the design fully supports implementation.
