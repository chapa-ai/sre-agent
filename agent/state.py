"""IncidentState TypedDict and state persistence for the SRE Agent.

State persistence uses LangGraph's SqliteSaver checkpointer.
Thread ID convention: "{tenant_id}::{incident_id}" — provides tenant isolation
at the checkpoint level without requiring schema changes.

WAL mode is set before the first checkpoint write to prevent corruption under
concurrent reads. At demo scale a single SQLite file covers both the checkpoint
store and the audit log (they use separate tables).
"""
import logging
import operator
import sqlite3
import sys
from typing import Annotated, TypedDict

from agent.safety import TenantIsolationError
from agent.utils import utcnow

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Sub-record types (used inside IncidentState lists)
# ---------------------------------------------------------------------------

class ToolCallRecord(TypedDict):
    tool_name: str
    args: dict
    result: dict
    timestamp: str


class ProposedStep(TypedDict):
    step_id: int
    reasoning: str
    action: str
    action_args: dict
    confidence: float


class TimelineEvent(TypedDict):
    timestamp: str
    event_type: str
    description: str


# ---------------------------------------------------------------------------
# IncidentState — the LangGraph graph state
# ---------------------------------------------------------------------------

class IncidentStateRequired(TypedDict):
    incident_id: str
    tenant_id: str
    title: str
    severity: str
    status: str
    context: dict
    tool_call_results: Annotated[list[ToolCallRecord], operator.add]
    proposed_steps: Annotated[list[ProposedStep], operator.add]
    timeline: Annotated[list[TimelineEvent], operator.add]
    current_step: int
    created_at: str
    updated_at: str
    proposed_action: str | None
    proposed_action_args: dict
    last_approval: str | None
    approved_by: str | None


class IncidentState(IncidentStateRequired, total=False):
    """Full state for one incident response session.

    _safety_route is optional — only written by check_safety, read by route_after_safety.
    It is never present in an initial state dict.
    """
    _safety_route: str | None


# ---------------------------------------------------------------------------
# Checkpointer setup
# ---------------------------------------------------------------------------

def create_checkpointer(db_path: str):
    """Create and return a SqliteSaver checkpointer with WAL mode enabled.

    Runs PRAGMA integrity_check before initialising SqliteSaver.
    Exits with code 1 if the database file is corrupt.

    Returns:
        SqliteSaver instance ready for use as a LangGraph checkpointer.
    """
    # Import here so the package being unavailable does not crash mock paths
    from langgraph.checkpoint.sqlite import SqliteSaver

    # Integrity check on existing DB (skipped for :memory: and new files)
    if db_path != ":memory:":
        try:
            probe = sqlite3.connect(db_path)
            result = probe.execute("PRAGMA integrity_check").fetchone()
            probe.close()
            if result and result[0] != "ok":
                logger.error(
                    "SQLite integrity check failed for %s: %s", db_path, result[0]
                )
                sys.exit(1)
        except sqlite3.DatabaseError as exc:
            logger.error("SQLite database error on startup for %s: %s", db_path, exc)
            sys.exit(1)

    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.commit()

    checkpointer = SqliteSaver(conn)
    return checkpointer


# ---------------------------------------------------------------------------
# Thread config
# ---------------------------------------------------------------------------

def build_thread_config(incident_id: str, tenant_id: str) -> dict:
    """Build the LangGraph thread config for a given incident+tenant pair.

    Thread ID format: "{tenant_id}::{incident_id}"
    This scopes checkpoints to the tenant at the LangGraph level.
    """
    return {"configurable": {"thread_id": f"{tenant_id}::{incident_id}"}}


# ---------------------------------------------------------------------------
# State factory
# ---------------------------------------------------------------------------

def build_initial_state(
    incident_id: str,
    tenant_id: str,
    title: str,
    severity: str = "P2",
) -> IncidentState:
    """Return a fully-initialised IncidentState for a new incident response session."""
    now = utcnow()
    return IncidentState(
        incident_id=incident_id,
        tenant_id=tenant_id,
        title=title,
        severity=severity,
        status="open",
        context={},
        tool_call_results=[],
        proposed_steps=[],
        timeline=[
            TimelineEvent(
                timestamp=now,
                event_type="incident_opened",
                description=f"Incident response started for {incident_id}: {title}",
            )
        ],
        current_step=0,
        created_at=now,
        updated_at=now,
        proposed_action=None,
        proposed_action_args={},
        last_approval=None,
        approved_by=None,
    )


# ---------------------------------------------------------------------------
# Resume / load logic
# ---------------------------------------------------------------------------

def load_or_create_state(
    incident_id: str,
    tenant_id: str,
    checkpointer,
    initial_payload: dict,
) -> tuple[dict | None, bool]:
    """Check whether a checkpoint exists for this incident+tenant.

    Returns:
        (channel_values, is_resume) where:
        - channel_values: the saved state dict (for logging only — do NOT pass
          as initial_state to graph.invoke(); LangGraph restores from checkpoint
          automatically when you pass None).
        - is_resume: True if a checkpoint was found, False if starting fresh.

    Raises:
        TenantIsolationError: if the checkpoint's tenant_id does not match the
            caller's tenant_id. This prevents one tenant from resuming another
            tenant's incident.
    """
    config = build_thread_config(incident_id, tenant_id)

    checkpoint = checkpointer.get(config)
    if checkpoint is None:
        logger.info("No checkpoint found for %s. Starting fresh.", incident_id)
        return None, False

    channel_values = checkpoint.get("channel_values", {})

    # Tenant isolation enforcement
    saved_tenant = channel_values.get("tenant_id")
    if saved_tenant != tenant_id:
        raise TenantIsolationError(
            f"Checkpoint tenant_id '{saved_tenant}' does not match "
            f"caller tenant_id '{tenant_id}' for incident {incident_id}. "
            f"Access denied."
        )

    step = channel_values.get("current_step", 0)
    msg = f"Resuming from checkpoint: {incident_id} step {step}"
    logger.info(msg)
    print(msg)

    # Return channel_values for logging only.
    # Caller MUST pass None (not channel_values) to graph.invoke() on resume —
    # LangGraph restores state from the checkpoint automatically.
    return channel_values, True
