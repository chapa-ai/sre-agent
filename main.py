"""SRE Agent — demo entry point.

Usage:
    # Fresh run:
    python main.py --incident INC-001 --tenant acme

    # Resume after kill:
    python main.py --incident INC-001 --tenant acme --resume

    # With real Claude API:
    USE_REAL_LLM=true ANTHROPIC_API_KEY=sk-ant-... python main.py --incident INC-001 --tenant acme

Environment variables (see .env.example):
    USE_REAL_LLM         Use real Claude API for reasoning (default: false)
    SRE_AGENT_DB_PATH    SQLite database path (default: audit/state.db)
    SRE_AGENT_JSONL_PATH Audit JSONL log path (default: audit/audit.jsonl)
    SRE_AGENT_ACTOR      Actor ID for audit records (default: agent:system)

Interrupt handling:
    When the LLM proposes a dangerous action, the graph pauses via interrupt().
    main.py detects this via graph.get_state() and prompts for y/n approval.
    Resuming passes Command(resume={"decision": "approved"/"rejected"}) back to
    the graph so request_approval node can complete.
"""
import argparse
import logging
import os
import sys

from langgraph.types import Command

from agent.core_loop import build_graph
from agent.safety import TenantIsolationError, load_default_allowlist
from agent.state import build_initial_state, build_thread_config, create_checkpointer, load_or_create_state
from audit.audit_log import AuditLog


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="SRE Agent — AI-powered incident responder (PagerDuty take-home)"
    )
    parser.add_argument("--incident", required=True, help="Incident ID (e.g. INC-001)")
    parser.add_argument("--tenant", required=True, help="Tenant ID (e.g. acme)")
    parser.add_argument(
        "--resume", action="store_true", default=False,
        help="Resume from the last saved checkpoint for this incident",
    )
    parser.add_argument(
        "--actor", default=os.environ.get("SRE_AGENT_ACTOR", "agent:system"),
        help="Actor ID written to audit records (default: agent:system)",
    )
    parser.add_argument("--severity", default="P2", help="Incident severity (default: P2)")
    return parser.parse_args()


def _get_interrupt_payload(graph_state) -> dict | None:
    """Extract interrupt payload from a paused graph state, if any."""
    for task in graph_state.tasks:
        for intr in getattr(task, "interrupts", []):
            value = getattr(intr, "value", None)
            if isinstance(value, dict):
                return value
    return None


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
        stream=sys.stderr,
    )
    logger = logging.getLogger("sre_agent")

    args = parse_args()

    db_path = os.environ.get("SRE_AGENT_DB_PATH", "audit/state.db")
    jsonl_path = os.environ.get("SRE_AGENT_JSONL_PATH", "audit/audit.jsonl")

    os.makedirs(os.path.dirname(db_path) if os.path.dirname(db_path) else "audit", exist_ok=True)

    audit_log = AuditLog(db_path, jsonl_path)
    checkpointer = create_checkpointer(db_path)
    allowlist = load_default_allowlist(args.tenant)
    graph = build_graph(allowlist, audit_log, checkpointer, actor=args.actor)
    config = build_thread_config(args.incident, args.tenant)

    try:
        if args.resume:
            try:
                _state, is_resume = load_or_create_state(
                    args.incident, args.tenant, checkpointer, {}
                )
                if not is_resume:
                    print(
                        f"ERROR: No checkpoint found for incident={args.incident} "
                        f"tenant={args.tenant}. "
                        "Cannot resume. Run without --resume to start fresh.",
                        file=sys.stderr,
                    )
                    sys.exit(1)
            except TenantIsolationError as exc:
                print(f"ERROR: {exc}", file=sys.stderr)
                sys.exit(1)

            # Pass None — LangGraph restores state from checkpoint automatically
            graph.invoke(None, config)

        else:
            initial_state = build_initial_state(
                incident_id=args.incident,
                tenant_id=args.tenant,
                title=f"Incident {args.incident}",
                severity=args.severity,
            )
            graph.invoke(initial_state, config)

        # Check if graph is paused at an interrupt (dangerous action approval)
        graph_state = graph.get_state(config)
        while graph_state.next:
            # Graph is paused — check for interrupt payload
            payload = _get_interrupt_payload(graph_state)
            if payload:
                action_name = payload.get("action_name", "unknown action")
                action_args = payload.get("action_args", {})
                print(f"\nAWAITING HUMAN APPROVAL: {action_name} with args {action_args}")
            else:
                print(f"\nAWAITING HUMAN APPROVAL: paused at {graph_state.next}")

            try:
                decision_input = input("Approve? [y/n]: ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                decision_input = "n"

            decision = "approved" if decision_input == "y" else "rejected"
            logger.info("Human decision: %s for action in %s", decision, args.incident)

            graph.invoke(
                Command(resume={"decision": decision, "actor": args.actor}),
                config,
            )
            graph_state = graph.get_state(config)

    except TenantIsolationError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        print("\nInterrupted. State has been checkpointed.", file=sys.stderr)
        sys.exit(130)
    finally:
        audit_log.close()


if __name__ == "__main__":
    main()
