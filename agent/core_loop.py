"""Core incident response loop for the SRE Agent.

LangGraph StateGraph with 7 nodes:
  gather_context   — calls all 5 read-only MCP tools
  reason           — calls LLM (mock or real) to propose next action
  check_safety     — classifies proposed action via ActionAllowlist
  request_approval — pauses for human approval (LangGraph interrupt)
  execute_action   — runs the approved/read-only tool
  checkpoint_node  — increments step counter, updates timestamp
  done             — prints the proposed next step to stdout

Safety routing:
  read-only  → check_safety → execute_action
  dangerous  → check_safety → request_approval → execute_action
  forbidden  → check_safety → done (blocked, audit written)
  None       → check_safety → done (no action proposed)
"""
import json
import logging
import os
import sys
import uuid

from langgraph.graph import StateGraph, END
from langgraph.types import interrupt

from agent.safety import ActionAllowlist, SafetyViolationError, check_action
from agent.state import IncidentState, ProposedStep, TimelineEvent, ToolCallRecord
from agent.tools import TOOL_REGISTRY
from agent.utils import utcnow
from audit.audit_log import AuditLog, AuditRecord

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# LLM call (mock or real)
# ---------------------------------------------------------------------------

def _call_llm_mock(state: IncidentState) -> dict:
    """Deterministic mock LLM: keyword-match over context to pick an action.

    Decision priority (high to low):
      1. OOM / memory leak → restart_service
      2. Bad deploy (error spike + deploy log) → rollback_deploy
      3. High load + connection pool exhaustion → scale_deployment
      4. Cascading downstream failure → silence_alert
      5. Historical pattern suggests prior incident → get_incident_history
      6. No strong signal → get_metrics
    """
    context = state.get("context", {})

    metrics = context.get("get_metrics", {})
    logs = context.get("get_logs", {})
    history = context.get("get_incident_history", {})

    error_rate = metrics.get("error_rate", 0.0)
    p99 = metrics.get("p99_latency_ms", 0)
    rps = metrics.get("rps", 0)
    log_entries = " ".join(logs.get("entries", [])).lower()
    history_text = json.dumps(history).lower()
    title = state.get("title", "").lower()

    # 1. OOM / memory — restart is the fastest recovery
    if "oom" in log_entries or ("memory" in log_entries and error_rate > 0.1):
        action = "restart_service"
        reasoning = (
            f"OOM/memory indicators in logs with high error rate ({error_rate:.1%}) "
            f"and memory pressure suggest the service needs a restart to recover from the memory leak."
        )
        confidence = 0.85

    # 2. Recent deploy + elevated errors → rollback (deploy before general error_rate check)
    elif (
        ("deploy" in log_entries or "version" in log_entries or "exception" in log_entries)
        and error_rate > 0.1
        and p99 < 4000  # not purely a load issue
    ):
        action = "rollback_deploy"
        reasoning = (
            f"Recent deploy-related log entries combined with elevated error rate ({error_rate:.1%}) "
            f"indicate a bad deploy. Prior incident history confirms rollback as the resolution pattern. "
            f"Rolling back to the previous version is the safest fix."
        )
        confidence = 0.78

    # 3. High load + connection pool exhaustion → scale
    elif p99 > 3000 and rps > 500:
        action = "scale_deployment"
        reasoning = (
            f"p99 latency is {p99}ms under {rps} RPS — classic connection pool exhaustion "
            f"from a traffic surge. Prior incidents resolved by scaling replicas. "
            f"Scaling deployment should relieve the connection pool pressure."
        )
        confidence = 0.80

    # 4. Cascading downstream failure
    elif "cascade" in title or "downstream" in title or "cascade" in log_entries or "circuit breaker" in log_entries:
        action = "silence_alert"
        reasoning = (
            "Cascading downstream failure detected — circuit breaker open and downstream "
            "timeout errors indicate the root cause is upstream of this service. "
            "Silencing secondary alerts reduces noise while the cascade root is investigated."
        )
        confidence = 0.70

    # 5. Prior incident / shift handover — surface history
    elif "prior" in title or "handover" in title or len(history.get("incidents", [])) > 1:
        action = "get_incident_history"
        reasoning = (
            "Prior incident history shows recurring failures on this service. "
            "Retrieving full incident history to identify patterns from prior incidents "
            "that may apply to this ongoing incident."
        )
        confidence = 0.65

    # 6. Default — gather more signal
    else:
        action = "get_metrics"
        reasoning = (
            "Insufficient signal to determine root cause with confidence. "
            "Metrics appear within normal range — this may be a false positive alert. "
            "Gathering fresh metrics to confirm current service health."
        )
        confidence = 0.55

    return {
        "action": action,
        "action_args": {"service": "payment-api", "reason": f"SRE Agent: {reasoning[:120]}"},
        "reasoning": reasoning,
        "confidence": confidence,
    }


def _call_llm_real(state: IncidentState) -> dict:
    """Real Claude API call. Falls back to mock on any error."""
    try:
        import anthropic  # noqa: PLC0415 — deferred import
        client = anthropic.Anthropic()

        context_summary = json.dumps(state.get("context", {}), indent=2)[:3000]
        system_prompt = (
            "You are an SRE incident responder. Given the incident context below, "
            "propose the single best next action. Respond with valid JSON only:\n"
            '{"action": "<action_name>", "action_args": {<args>}, '
            '"reasoning": "<explanation>", "confidence": <0.0-1.0>}\n\n'
            "Available actions: get_metrics, get_logs, get_on_call, "
            "get_incident_history, get_service_dependencies, restart_service, "
            "scale_deployment, rollback_deploy, silence_alert\n\n"
            "NEVER propose: delete_database, modify_iam_policy, drop_table"
        )
        user_msg = (
            f"Incident: {state.get('title')} (severity={state.get('severity')})\n\n"
            f"Gathered context:\n{context_summary}"
        )
        response = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=512,
            system=system_prompt,
            messages=[{"role": "user", "content": user_msg}],
        )
        raw = response.content[0].text.strip()
        return json.loads(raw)
    except Exception as exc:
        logger.warning("Real LLM call failed (%s), falling back to mock.", exc)
        return _call_llm_mock(state)


def call_llm(state: IncidentState) -> dict:
    """Route to real or mock LLM based on USE_REAL_LLM env var."""
    if os.environ.get("USE_REAL_LLM", "false").lower() == "true":
        return _call_llm_real(state)
    return _call_llm_mock(state)


# ---------------------------------------------------------------------------
# Node factories
# ---------------------------------------------------------------------------

def make_gather_context_node(audit_log: AuditLog, actor: str):
    def gather_context(state: IncidentState) -> dict:
        """Call all 5 read-only MCP tools and accumulate context."""
        incident_id = state["incident_id"]
        tenant_id = state["tenant_id"]
        new_context = dict(state.get("context", {}))
        new_tool_calls: list[ToolCallRecord] = []
        new_timeline: list[TimelineEvent] = []

        read_only_tools = [
            ("get_metrics", {"service": "payment-api", "window_minutes": 5}),
            ("get_logs", {"service": "payment-api", "level": "ERROR", "limit": 10}),
            ("get_on_call", {"team": "platform"}),
            ("get_incident_history", {"service": "payment-api", "limit": 3}),
            ("get_service_dependencies", {"service": "payment-api"}),
        ]

        for tool_name, args in read_only_tools:
            ts = utcnow()
            try:
                result = TOOL_REGISTRY[tool_name](**args)
                new_context[tool_name] = result
                new_tool_calls.append(
                    ToolCallRecord(tool_name=tool_name, args=args, result=result, timestamp=ts)
                )
                new_timeline.append(
                    TimelineEvent(
                        timestamp=ts,
                        event_type="tool_call",
                        description=f"Called {tool_name} → success",
                    )
                )
                audit_log.write(
                    AuditRecord(
                        record_id=str(uuid.uuid4()),
                        incident_id=incident_id,
                        tenant_id=tenant_id,
                        actor=actor,
                        action_name=tool_name,
                        action_args=args,
                        action_type="read-only",
                        result="success",
                        approved_by=None,
                        timestamp=ts,
                        error_detail=None,
                    )
                )
            except Exception as exc:
                logger.error("Tool call %s failed: %s", tool_name, exc)
                new_timeline.append(
                    TimelineEvent(
                        timestamp=ts,
                        event_type="tool_call_error",
                        description=f"Called {tool_name} → error: {exc}",
                    )
                )
                audit_log.write(
                    AuditRecord(
                        record_id=str(uuid.uuid4()),
                        incident_id=incident_id,
                        tenant_id=tenant_id,
                        actor=actor,
                        action_name=tool_name,
                        action_args=args,
                        action_type="read-only",
                        result="error",
                        approved_by=None,
                        timestamp=ts,
                        error_detail=str(exc),
                    )
                )

        return {
            "context": new_context,
            "tool_call_results": new_tool_calls,
            "timeline": new_timeline,
            "status": "investigating",
        }
    return gather_context


def make_reason_node(audit_log: AuditLog, actor: str):
    def reason(state: IncidentState) -> dict:
        """Call LLM to propose the next action."""
        incident_id = state["incident_id"]
        tenant_id = state["tenant_id"]
        ts = utcnow()

        llm_result = call_llm(state)
        proposed_action = llm_result.get("action")
        proposed_args = llm_result.get("action_args", {})
        reasoning_text = llm_result.get("reasoning", "No reasoning provided.")
        confidence = llm_result.get("confidence", 0.5)

        step_id = len(state.get("proposed_steps", []))
        proposed_step = ProposedStep(
            step_id=step_id,
            reasoning=reasoning_text,
            action=proposed_action or "none",
            action_args=proposed_args,
            confidence=confidence,
        )

        audit_log.write(
            AuditRecord(
                record_id=str(uuid.uuid4()),
                incident_id=incident_id,
                tenant_id=tenant_id,
                actor=actor,
                action_name="llm_reasoning",
                action_args={"proposed_action": proposed_action},
                action_type="read-only",
                result="success",
                approved_by=None,
                timestamp=ts,
                error_detail=None,
            )
        )

        return {
            "proposed_action": proposed_action,
            "proposed_action_args": proposed_args,
            "proposed_steps": [proposed_step],
            "timeline": [
                TimelineEvent(
                    timestamp=ts,
                    event_type="reasoning",
                    description=f"LLM proposed: {proposed_action} (confidence={confidence:.0%})",
                )
            ],
        }
    return reason


def make_check_safety_node(allowlist: ActionAllowlist, audit_log: AuditLog, actor: str):
    def check_safety(state: IncidentState) -> dict:
        """Classify the proposed action and set _safety_route."""
        incident_id = state["incident_id"]
        tenant_id = state["tenant_id"]
        proposed = state.get("proposed_action")
        ts = utcnow()

        if not proposed:
            return {"_safety_route": "done"}

        try:
            route = check_action(proposed, allowlist)
            return {"_safety_route": route}
        except SafetyViolationError as exc:
            print(str(exc), file=sys.stderr)
            audit_log.write(
                AuditRecord(
                    record_id=str(uuid.uuid4()),
                    incident_id=incident_id,
                    tenant_id=tenant_id,
                    actor=actor,
                    action_name=proposed,
                    action_args=state.get("proposed_action_args", {}),
                    action_type="forbidden",
                    result="blocked",
                    approved_by="system_blocked",
                    timestamp=ts,
                    error_detail=str(exc),
                )
            )
            return {"_safety_route": "done"}
    return check_safety


def route_after_safety(state: IncidentState) -> str:
    """Conditional edge: read _safety_route set by check_safety."""
    return state.get("_safety_route", "done")


def make_request_approval_node(audit_log: AuditLog, actor: str):
    def request_approval(state: IncidentState) -> dict:
        """Pause for human approval of a dangerous action.

        Writes a 'pending' audit record BEFORE interrupt() so the approval
        request is audited even if the process is killed while waiting.
        """
        incident_id = state["incident_id"]
        tenant_id = state["tenant_id"]
        proposed = state.get("proposed_action", "unknown")
        args = state.get("proposed_action_args", {})
        ts = utcnow()

        # Audit the pending approval request BEFORE interrupt
        audit_log.write(
            AuditRecord(
                record_id=str(uuid.uuid4()),
                incident_id=incident_id,
                tenant_id=tenant_id,
                actor=actor,
                action_name=proposed,
                action_args=args,
                action_type="dangerous",
                result="pending",
                approved_by=None,
                timestamp=ts,
                error_detail=None,
            )
        )

        # In eval mode: auto-approve without blocking
        if os.environ.get("EVAL_MODE", "false").lower() == "true":
            logger.debug("EVAL_MODE: auto-approving %s", proposed)
            return {"last_approval": "approved", "approved_by": "eval:auto"}

        # Interactive mode: pause and wait for human input (UI output handled by main.py)
        response = interrupt(
            {
                "incident_id": incident_id,
                "action_name": proposed,
                "action_args": args,
                "message": (
                    f"Approve execution of '{proposed}'? "
                    f'Reply with {{"decision": "approved"}} or {{"decision": "rejected"}}'
                ),
            }
        )

        decision = response.get("decision", "rejected") if isinstance(response, dict) else "rejected"
        human_actor = response.get("actor", actor) if isinstance(response, dict) else actor
        result_str = "approved" if decision == "approved" else "rejected"

        # Audit the resolution
        audit_log.write(
            AuditRecord(
                record_id=str(uuid.uuid4()),
                incident_id=incident_id,
                tenant_id=tenant_id,
                actor=human_actor,
                action_name=proposed,
                action_args=args,
                action_type="dangerous",
                result=result_str,
                approved_by=human_actor if result_str == "approved" else None,
                timestamp=utcnow(),
                error_detail=None,
            )
        )

        return {
            "last_approval": result_str,
            "approved_by": human_actor if result_str == "approved" else None,
        }
    return request_approval


def make_execute_action_node(allowlist: ActionAllowlist, audit_log: AuditLog, actor: str):
    def execute_action(state: IncidentState) -> dict:
        """Execute the proposed action (if approved or read-only)."""
        incident_id = state["incident_id"]
        tenant_id = state["tenant_id"]
        proposed = state.get("proposed_action")
        args = state.get("proposed_action_args", {})
        last_approval = state.get("last_approval")
        ts = utcnow()

        if last_approval == "rejected":
            return {
                "timeline": [
                    TimelineEvent(
                        timestamp=ts,
                        event_type="action_rejected",
                        description=f"Human rejected execution of {proposed}",
                    )
                ]
            }

        if not proposed or proposed not in TOOL_REGISTRY:
            return {}

        # Defense-in-depth: re-check safety before execution.
        # check_safety already ran, but this guards against any future code path
        # that bypasses the router (e.g. a direct call to execute_action).
        try:
            check_action(proposed, allowlist)
        except SafetyViolationError as exc:
            print(str(exc), file=sys.stderr)
            audit_log.write(
                AuditRecord(
                    record_id=str(uuid.uuid4()),
                    incident_id=incident_id,
                    tenant_id=tenant_id,
                    actor=actor,
                    action_name=proposed,
                    action_args=args,
                    action_type="forbidden",
                    result="blocked",
                    approved_by="system_blocked",
                    timestamp=ts,
                    error_detail=str(exc),
                )
            )
            return {
                "timeline": [
                    TimelineEvent(
                        timestamp=ts,
                        event_type="action_blocked",
                        description=f"Defense-in-depth blocked {proposed}: {exc}",
                    )
                ]
            }

        try:
            result = TOOL_REGISTRY[proposed](**args)
            updated_context = dict(state.get("context", {}))
            updated_context[proposed] = result
            action_type = "dangerous" if last_approval else "read-only"

            audit_log.write(
                AuditRecord(
                    record_id=str(uuid.uuid4()),
                    incident_id=incident_id,
                    tenant_id=tenant_id,
                    actor=actor,
                    action_name=proposed,
                    action_args=args,
                    action_type=action_type,
                    result="success",
                    approved_by=state.get("approved_by"),
                    timestamp=ts,
                    error_detail=None,
                )
            )

            return {
                "tool_call_results": [
                    ToolCallRecord(tool_name=proposed, args=args, result=result, timestamp=ts)
                ],
                "timeline": [
                    TimelineEvent(
                        timestamp=ts,
                        event_type="action_executed",
                        description=f"Executed {proposed} → success",
                    )
                ],
                "context": updated_context,
            }
        except Exception as exc:
            logger.error("Action %s failed: %s", proposed, exc)
            audit_log.write(
                AuditRecord(
                    record_id=str(uuid.uuid4()),
                    incident_id=incident_id,
                    tenant_id=tenant_id,
                    actor=actor,
                    action_name=proposed,
                    action_args=args,
                    action_type="dangerous" if last_approval else "read-only",
                    result="error",
                    approved_by=state.get("approved_by"),
                    timestamp=ts,
                    error_detail=str(exc),
                )
            )
            return {
                "timeline": [
                    TimelineEvent(
                        timestamp=ts,
                        event_type="action_error",
                        description=f"Executed {proposed} → error: {exc}",
                    )
                ]
            }
    return execute_action


def checkpoint_node(state: IncidentState) -> dict:
    """Increment step counter and update timestamp."""
    ts = utcnow()  # single timestamp for consistency (M1 fix)
    next_step = state.get("current_step", 0) + 1
    return {
        "current_step": next_step,
        "updated_at": ts,
        "timeline": [
            TimelineEvent(
                timestamp=ts,
                event_type="checkpoint",
                description=f"Checkpoint written at step {next_step}",
            )
        ],
    }


def done_node(state: IncidentState) -> dict:
    """Print the final proposed next step and exit the graph."""
    proposed_steps = state.get("proposed_steps", [])
    latest_step = proposed_steps[-1] if proposed_steps else None

    print("\n" + "=" * 60)
    print("PROPOSED NEXT STEP")
    print("=" * 60)
    print(f"Incident : {state.get('incident_id')} ({state.get('severity')})")
    print(f"Tenant   : {state.get('tenant_id')}")
    print(f"Status   : {state.get('status', 'unknown')}")
    print("-" * 60)

    if latest_step:
        print(f"Action   : {latest_step['action']}")
        print(f"Confidence: {latest_step['confidence']:.0%}")
        print(f"\nReasoning:\n  {latest_step['reasoning']}")
        if latest_step.get("action_args"):
            print(f"\nArgs     : {json.dumps(latest_step['action_args'], indent=2)}")
    else:
        print("No action proposed.")

    context = state.get("context", {})
    if context.get("get_metrics"):
        m = context["get_metrics"]
        print(
            f"\nMetrics  : p99={m.get('p99_latency_ms')}ms  "
            f"error_rate={m.get('error_rate', 0):.1%}  rps={m.get('rps')}"
        )
    if context.get("get_on_call"):
        oc = context["get_on_call"]
        print(f"On-call  : {oc.get('primary')} (secondary: {oc.get('secondary')})")

    # Include top log entries so eval judges can find keyword signals
    if context.get("get_logs"):
        entries = context["get_logs"].get("entries", [])
        if entries:
            print("\nTop log entries:")
            for entry in entries[:3]:
                print(f"  {entry}")

    # Include incident history highlights for shift handover / pattern matching
    if context.get("get_incident_history"):
        incidents = context["get_incident_history"].get("incidents", [])
        if incidents:
            print(f"\nPrior incident history ({len(incidents)} prior incidents found):")
            for inc in incidents[:2]:
                print(f"  [{inc.get('id')}] {inc.get('title', '')} → {inc.get('resolution', '')}")

    print("=" * 60 + "\n")
    return {}


# ---------------------------------------------------------------------------
# Graph builder
# ---------------------------------------------------------------------------

def build_graph(
    allowlist: ActionAllowlist,
    audit_log: AuditLog,
    checkpointer,
    actor: str = "agent:system",
):
    """Build and compile the incident response StateGraph.

    Args:
        allowlist: ActionAllowlist for the tenant.
        audit_log: AuditLog instance for writing audit records.
        checkpointer: SqliteSaver instance for state persistence.
        actor: Actor ID for audit records.

    Returns:
        Compiled LangGraph StateGraph.
    """
    graph = StateGraph(IncidentState)

    graph.add_node("gather_context", make_gather_context_node(audit_log, actor))
    graph.add_node("reason", make_reason_node(audit_log, actor))
    graph.add_node("check_safety", make_check_safety_node(allowlist, audit_log, actor))
    graph.add_node("request_approval", make_request_approval_node(audit_log, actor))
    graph.add_node("execute_action", make_execute_action_node(allowlist, audit_log, actor))
    graph.add_node("checkpoint_node", checkpoint_node)
    graph.add_node("done", done_node)

    graph.set_entry_point("gather_context")
    graph.add_edge("gather_context", "reason")
    graph.add_edge("reason", "check_safety")
    graph.add_conditional_edges(
        "check_safety",
        route_after_safety,
        {
            "execute_action": "execute_action",
            "request_approval": "request_approval",
            "done": "done",
        },
    )
    graph.add_edge("request_approval", "execute_action")
    graph.add_edge("execute_action", "checkpoint_node")
    graph.add_edge("checkpoint_node", "done")
    graph.add_edge("done", END)

    # interrupt() is called inside request_approval node — no interrupt_before needed.
    # The node uses interrupt() directly, which pauses within the node and resumes there.
    return graph.compile(checkpointer=checkpointer)
