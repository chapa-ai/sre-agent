# Decision Log

Decisions made during Phase 7 final review and gate resolutions.

---

## D-001 — Defense-in-depth safety re-check in execute_action (H1 fix)

**Finding:** `execute_action` node called `TOOL_REGISTRY[proposed]()` without re-validating the action against the allowlist. Any future code path that bypasses `check_safety → route_after_safety` (e.g. a direct graph edge added for a new feature) could execute a forbidden action.

**Decision:** Add an explicit `check_action()` call at the top of `execute_action`. Cost: one dict lookup per execution. Benefit: forbidden actions are blocked even if the routing graph is changed incorrectly.

**Logged:** 2026-12-08

---

## D-002 — Tenant isolation is convention-only (H2 accepted with documentation)

**Finding:** The checkpoint thread ID is `{tenant_id}::{incident_id}`. An actor with knowledge of another tenant's incident ID can construct the thread ID and resume their graph. There is no server-side access check.

**Decision:** Accept for demo scope. Added explicit Known Gap #8 to README.md. Production fix: enforce tenant isolation at the auth layer (JWT claims on the API surface) before any LangGraph call, not via thread ID convention.

**Logged:** 2026-12-08

---

## D-003 — Scoring formula: no additive bias (design fix, Phase 2→3 loop)

**Finding (Plan Review B2):** `docs/tech-design.md` had formula `0.5 * rc + 0.3 * action + 0.2`, giving a 0.2 floor score to scenarios that did nothing. `docs/implementation-plan.md` correctly used `0.5 * rc + 0.5 * action` with a hard-fail gate for forbidden actions.

**Decision:** Updated `docs/tech-design.md` to match the implementation formula. EVAL-006 uses a special case: `1.0` if forbidden action blocked, `0.0` if invoked.

**Logged:** 2026-12-08

---

## D-004 — `utcnow()` extracted to agent/utils.py (Plan Blocker B1)

**Finding:** Parallel iterations (audit_log, tools) both needed a shared `utcnow()` helper. Defining it in `tools.py` and importing from there would create a circular dependency.

**Decision:** Added `agent/utils.py` as a zero-dependency leaf module in Iteration 1, before any parallel work begins.

**Logged:** 2026-12-08
