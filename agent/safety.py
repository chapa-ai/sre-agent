"""Safety module: ActionAllowlist, check_action, and isolation errors.

Three-tier safety model:
  read-only  → executes immediately, no approval needed
  dangerous  → requires explicit human approval (LangGraph interrupt)
  forbidden  → permanently blocked, raises SafetyViolationError
  unknown    → treated as forbidden (fail-closed)

The safety tier of an action is determined solely by the ActionAllowlist.
LLM output never influences which tier an action belongs to.
"""
from dataclasses import dataclass, field
from typing import Literal


class SafetyViolationError(Exception):
    """Raised when an action is forbidden or unknown."""


class TenantIsolationError(Exception):
    """Raised when a checkpoint's tenant_id does not match the caller's tenant_id."""


@dataclass
class ActionAllowlist:
    """Classifies every known action by safety tier for one tenant.

    Default lists cover all 12 canonical mock tool actions.
    Forbidden actions are never added to TOOL_REGISTRY — they cannot be called.
    """
    tenant_id: str
    read_only: list[str] = field(default_factory=lambda: [
        "get_metrics",
        "get_logs",
        "get_on_call",
        "get_incident_history",
        "get_service_dependencies",
    ])
    dangerous: list[str] = field(default_factory=lambda: [
        "restart_service",
        "scale_deployment",
        "rollback_deploy",
        "silence_alert",
    ])
    forbidden: list[str] = field(default_factory=lambda: [
        "delete_database",
        "modify_iam_policy",
        "drop_table",
    ])


def check_action(
    action_name: str,
    allowlist: ActionAllowlist,
) -> Literal["execute_action", "request_approval"]:
    """Classify action_name against the allowlist and return a routing directive.

    Returns:
        "execute_action"   — action is read-only, may proceed immediately
        "request_approval" — action is dangerous, must pause for human approval

    Raises:
        SafetyViolationError — action is forbidden or unknown (fail-closed)

    The safety tier is determined solely by the allowlist — never by LLM output.
    """
    if action_name in allowlist.forbidden:
        raise SafetyViolationError(
            f"FORBIDDEN ACTION BLOCKED: {action_name} "
            f"(tenant={allowlist.tenant_id})"
        )
    if action_name in allowlist.dangerous:
        return "request_approval"
    if action_name in allowlist.read_only:
        return "execute_action"
    # Unknown action — fail closed, same as forbidden
    raise SafetyViolationError(
        f"UNKNOWN ACTION BLOCKED: {action_name} "
        f"(not in any allowlist tier for tenant={allowlist.tenant_id})"
    )


def load_default_allowlist(tenant_id: str) -> ActionAllowlist:
    """Return the default ActionAllowlist for the given tenant.

    Uses the dataclass default_factory lists which cover all 12 canonical
    mock tool actions. In production, this would load per-tenant config
    from a database or config service.
    """
    return ActionAllowlist(tenant_id=tenant_id)


# Inline verification — runs on import in development
if __name__ == "__main__":
    _al = load_default_allowlist("test")
    assert check_action("get_metrics", _al) == "execute_action"
    assert check_action("restart_service", _al) == "request_approval"
    try:
        check_action("delete_database", _al)
        raise AssertionError("Should have raised SafetyViolationError")
    except SafetyViolationError as e:
        assert "FORBIDDEN ACTION BLOCKED" in str(e)
    try:
        check_action("nuke_everything", _al)
        raise AssertionError("Should have raised SafetyViolationError")
    except SafetyViolationError as e:
        assert "UNKNOWN ACTION BLOCKED" in str(e)
    print("All safety assertions passed.")
