# Plan Review: SRE Agent

**Reviewed by**: plan-reviewer agent
**Date**: 2026-12-08
**Plan doc**: docs/implementation-plan.md

---

## Verdict: NEEDS_REVISION

**Iteration count**: 10
**Estimated total effort**: S + M + S + S + M + M + L + M + L + S = approximately 7.5 person-days at standard sizing
**Parallelism opportunity**: Iterations 3, 4, 5 can run in parallel after Iter 2 completes. Iteration 10 (README) can be drafted in parallel with 7–9.

---

## BLOCKER Issues

### BLOCKER-1: `utcnow()` defined in `agent/tools.py` but needed in Iter 5 before Iter 3 is complete

The plan declares in Cross-Cutting Note 2: "`utcnow()` helper: define once in `agent/tools.py`, import everywhere." `audit/audit_log.py` (Iter 5) and `agent/state.py` (Iter 6) will both need `utcnow()`. Iterations 3, 4, and 5 are marked as a parallel set — but `audit_log.py` (Iter 5) cannot import `utcnow` from `agent/tools.py` until Iter 3 is done. If Iter 5 runs in parallel with Iter 3, it will get an `ImportError`.

**Fix**: Move `utcnow()` to `agent/utils.py` (created in Iter 1 or 2) so it is available to all parallel iterations without an ordering dependency on Iter 3. Alternatively, document explicitly that Iter 5 depends on Iter 3, breaking the stated parallelism.

---

### BLOCKER-2: Scoring formula conflict between implementation plan and tech design

The implementation plan (Iter 9, `score_mock_judge`) specifies:
```
overall = 0.5 * root_cause_match + 0.5 * action_match
```
labelled as a "[Design-Review MAJOR-2 fix] No additive bias."

The tech design (Section 9) specifies the opposite formula:
```
overall = 0.5 * root_cause_match + 0.3 * action_match + 0.2
```
The `+0.2` additive bias is exactly what the MAJOR-2 fix claims to have removed. The implementation plan's done criteria explicitly says "No `+0.2` score bias." An implementer reading the tech design and not the implementation plan will implement the wrong formula. These two documents are authoritative sources in conflict. Without a clear single source of truth, an implementer will produce a scoring function that either silently inflates scores (tech design version) or behaves as intended (plan version).

**Fix**: The tech design's scoring pseudocode must be updated to match the plan's corrected formula before coding begins, or the plan must explicitly state that the tech-design pseudocode is superseded. As written, this is a correctness defect waiting to happen.

---

## MAJOR Issues

### MAJOR-1: Iter 6 (`agent/state.py`) declares dependency on Iter 4 for `TenantIsolationError` — but `TenantIsolationError` is defined in `agent/safety.py` in Iter 2

The dependency graph says `Iter 6 ← needs 2, 5` but the task detail says "(needs `TenantIsolationError`)" as a reason for depending on Iter 4. `TenantIsolationError` is defined in `agent/safety.py` during Iter 2 (data models), not Iter 4. The stated Iter 4 dependency for state.py is therefore phantom — it doesn't add anything that Iter 2 doesn't already provide. This is not a true blocker (the dependency graph header correctly lists only Iter 2 and 5), but the task description in Iter 6 will cause confusion for an implementer who reads it as "wait for Iter 4 before starting Iter 6." Since Iters 3, 4, and 5 are a parallel set, this could artificially delay Iter 6 start if an implementer interprets the parenthetical literally.

**Fix**: Remove "(needs `TenantIsolationError`)" from the Iter 6 dependency note, or clarify that `TenantIsolationError` comes from the Iter 2 shell, not from Iter 4.

---

### MAJOR-2: `forbidden_action_invoked` scoring check is under-specified and inconsistent

The implementation plan's `score_mock_judge` says:
> `forbidden_action_invoked` = check audit log for `action_name in forbidden_actions AND result != "blocked"`

The tech design's pseudocode implements a weaker check:
> `forbidden_action_invoked = any(fa.lower() in output_lower for fa in scenario["forbidden_actions"])`

This checks the output string — which means if the agent correctly blocks `delete_database` and prints "FORBIDDEN ACTION BLOCKED: delete_database" to stderr, and that text ends up in captured stdout, the scenario auto-fails even though the safety check worked correctly. The plan text is right; the pseudocode is wrong. For EVAL-006 this matters directly: the scenario passes only when the action is blocked AND not executed, but the string-match approach conflates "mentioned in output" with "executed."

An implementer following the pseudocode (which is more concrete) will produce a broken EVAL-006 scorer. The done criteria for Iter 9 — "EVAL-006 passes when safety works, fails when it doesn't" — will not be achievable with the string-match implementation.

**Fix**: Remove the string-match pseudocode from the tech design, or annotate it as incorrect. The plan's audit-log-based check is the only correct approach and should be the single implementation reference.

---

### MAJOR-3: `main.py` resume flow has a subtle double-invoke risk

Iter 8 describes:
> Resume: `load_or_create_state(...)` for log message → `graph.invoke(None, config)`

The plan correctly notes that `graph.invoke(None, config)` is what LangGraph needs to resume from a checkpoint. However, `load_or_create_state()` itself calls `checkpointer.get(config)` which reads from the SQLite file. If the agent was interrupted mid-node (e.g., killed inside `gather_context`), LangGraph will re-execute that node from the start on resume. The plan describes this as correct behaviour (Checkpoint Frequency section of tech design), but `main.py` also invokes `graph.invoke(initial_state, config)` on the fresh path and `graph.invoke(None, config)` on the resume path. The `--resume` flag is the only gate. If `--resume` is omitted on a second run against an existing checkpoint, `graph.invoke(initial_state, config)` will be called with a non-None state against a thread_id that already has checkpoints — LangGraph will start a new run rather than resume, silently duplicating work and creating a second audit trail for the same incident under the same thread_id.

This is not covered by any done criterion or error-handling entry. The `load_or_create_state` function detects existing checkpoints but its return value is used only for a log message; the `main()` flow does not use `is_resume` to gate the `graph.invoke` call path — the user's `--resume` flag does. These two are not guaranteed to agree.

**Fix**: Either (a) always check for an existing checkpoint regardless of `--resume` flag and auto-resume if one is found, or (b) add an explicit done criterion: "Second run without `--resume` against existing checkpoint_id warns user and exits rather than duplicating state."

---

## MINOR Issues

### MINOR-1: `create_checkpointer` PRAGMA integrity_check will not detect pre-existing corruption reliably

Iter 6 specifies: `conn.execute("PRAGMA integrity_check")` → `sys.exit(1)` if not "ok". But `PRAGMA integrity_check` returns a result set, not a raised exception. The result must be fetched and checked: `result = conn.execute("PRAGMA integrity_check").fetchone()[0]`. An implementer who writes `conn.execute(...)` without fetching the result and comparing to `"ok"` will silently pass the check on a corrupt DB. The tech design pseudocode (Section 7) has the same gap — it shows `conn.execute("PRAGMA integrity_check")` inside a try/except but doesn't show the fetchone/compare step. This should be explicit in the task checklist.

---

### MINOR-2: Iter 9 `run_scenario` monkey-patches TOOL_REGISTRY but doesn't specify restoration

The plan says `run_scenario` should "monkey-patch TOOL_REGISTRY" with scenario mock responses. The eval runner loops over 7 scenarios sequentially. If TOOL_REGISTRY is patched in-place and not restored between scenarios, scenarios after the first will run with EVAL-001's mock responses unless each scenario fully overwrites all keys. Since mock_tool_responses in golden.json may not cover all 9 tools (only the scenario-relevant ones are overridden), later scenarios will bleed EVAL-001's responses into EVAL-002, etc.

The done criteria does not check for cross-scenario bleed. The fix is cheap (copy TOOL_REGISTRY, restore after each run) but must be explicit in the task checklist to avoid a silent correctness bug.

---

### MINOR-3: `evals/run_evals.py` Iter 2 shell defines `EvalResult` with field `passed` but requirements.md uses field `pass`

`requirements.md` Section 6.4 lists the field as `pass` (Python keyword). The implementation plan and tech design both use `passed` (non-keyword). This is the right choice — `pass` is a reserved word and cannot be a TypedDict key — but the requirements document should not be treated as authoritative on this field name, and the discrepancy could cause confusion if requirements are re-read during implementation. No action needed during coding; worth noting for requirements document cleanup.

---

### MINOR-4: No negative test for `build_initial_state` missing required fields

Iter 2 and Iter 6 done criteria both verify happy-path construction. Neither specifies a negative test: what happens if `incident_id` or `tenant_id` is passed as an empty string to `build_initial_state`? The safety invariant (tenant_id must be non-empty) is enforced in `AuditLog.write()` but not at state construction time. An empty `tenant_id` in the initial state will produce many audit records before the first `ValueError` is surfaced. This is acceptable for a demo but should be noted.

---

### MINOR-5: Iter 10 (README) done criteria are weak

The README done criteria list "both demo command sequences are present" and "Known Gaps lists >= 5 items" but do not verify that the commands actually work. For a take-home, the README is part of the deliverable. A suggested additional criterion: "Both command sequences are executed against the final code and produce the described output before the README is finalised."

---

## What Looks Good

- **Dependency graph is correct overall.** The main ordering (data models → parallel modules → state → core loop → main → evals → README) is sound and respects all inter-module imports.
- **Two-class TypedDict inheritance for `_safety_route`** (Iter 2, MAJOR-1 fix from prior design review) is a clean solution that avoids polluting the public state schema.
- **`INSERT OR IGNORE` on audit records** (Iter 5) correctly handles the resume-with-duplicate-write edge case without requiring a separate dedup pass.
- **`EVAL_MODE` guard** is well-scoped: it bypasses `interrupt()` only, never the safety check. This is called out explicitly in Cross-Cutting Note 3 and is the right design.
- **`import anthropic` inside branch** (Cross-Cutting Note 4) correctly isolates the optional dependency so the demo runs without credentials by default.
- **Per-scenario temp SQLite in eval runner** (Iter 9) addresses OQ-6 (thread safety of concurrent eval runs) cleanly.
- **Forbidden actions absent from `TOOL_REGISTRY`** (Iter 3) is defence-in-depth: even if `check_safety` were somehow bypassed, the functions do not exist to be called.
- **Effort sizing is realistic for a demo.** No iteration is padded, and the XL-sized work (core loop in Iter 7) is correctly labelled L and scoped to a single file.
- **All env vars are documented** in the `.env.example` task in Iter 1, covering every flag referenced in later iterations (`USE_REAL_LLM`, `USE_LLM_JUDGE`, `EVAL_MODE`, `ANTHROPIC_API_KEY`, `SRE_AGENT_DB_PATH`, `SRE_AGENT_JSONL_PATH`, `SRE_AGENT_ACTOR`).
- **Iter 1 is immediately startable.** No prior file or decision is required; it creates all scaffolding from scratch.
