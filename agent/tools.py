"""Mock MCP tool calls for the SRE Agent.

All 12 canonical action names are defined here, but only 9 are callable.
The 3 forbidden actions (delete_database, modify_iam_policy, drop_table) are
intentionally NOT in TOOL_REGISTRY — they cannot be called under any circumstances.
If the LLM proposes a forbidden action, safety.py will block it before this module
is ever consulted.
"""
import hashlib
import random
from typing import Callable

from agent.utils import utcnow


def get_metrics(service: str = "payment-api", window_minutes: int = 5, **kwargs) -> dict:
    """Return mock performance metrics for a service."""
    rng = random.Random(int(hashlib.md5(service.encode()).hexdigest(), 16))
    return {
        "service": service,
        "window_minutes": window_minutes,
        "p99_latency_ms": rng.randint(50, 8000),
        "rps": rng.randint(10, 5000),
        "error_rate": round(rng.uniform(0.0, 0.5), 3),
        "cpu_percent": round(rng.uniform(5.0, 95.0), 1),
        "memory_percent": round(rng.uniform(20.0, 95.0), 1),
        "timestamp": utcnow(),
    }


def get_logs(service: str = "payment-api", level: str = "ERROR", limit: int = 20, **kwargs) -> dict:
    """Return mock log entries for a service."""
    entries_by_level = {
        "ERROR": [
            f"[ERROR] {service}: OOM killer invoked, process restarted",
            f"[ERROR] {service}: connection pool exhausted (pool_size=10, waiting=47)",
            f"[ERROR] {service}: upstream timeout after 30s calling auth-service",
            f"[ERROR] {service}: database write failed: deadlock detected",
            f"[ERROR] {service}: health check failed: /health returned 503",
        ],
        "WARN": [
            f"[WARN]  {service}: memory usage at 87%, approaching OOM threshold",
            f"[WARN]  {service}: connection pool at 90% capacity",
            f"[WARN]  {service}: retry #3 for downstream dependency payment-gateway",
            f"[WARN]  {service}: response time degraded: p99=4200ms (threshold=2000ms)",
        ],
        "INFO": [
            f"[INFO]  {service}: deploy version v2.4.1 started",
            f"[INFO]  {service}: scaling from 3 to 6 replicas",
            f"[INFO]  {service}: health check passed",
            f"[INFO]  {service}: cache hit ratio: 0.73",
        ],
    }
    entries = entries_by_level.get(level.upper(), entries_by_level["ERROR"])
    return {
        "service": service,
        "level": level,
        "entries": entries[:min(limit, len(entries))],
        "timestamp": utcnow(),
    }


def get_on_call(team: str = "platform", **kwargs) -> dict:
    """Return mock on-call schedule for a team."""
    return {
        "team": team,
        "primary": "alice@acme.com",
        "secondary": "bob@acme.com",
        "escalation": "charlie@acme.com",
        "timestamp": utcnow(),
    }


def get_incident_history(service: str = "payment-api", limit: int = 5, **kwargs) -> dict:
    """Return mock past incident history for a service."""
    history = [
        {
            "id": "INC-0981",
            "title": f"{service}: OOM crash under sustained load",
            "resolution": "Increased memory limit from 512Mi to 1Gi; added memory alert at 80%",
            "resolved_at": "2026-11-15T03:42:00Z",
            "duration_minutes": 47,
        },
        {
            "id": "INC-0954",
            "title": f"{service}: connection pool exhausted during flash sale",
            "resolution": "Scaled replicas from 3 to 8; added connection pool monitoring",
            "resolved_at": "2026-10-28T14:11:00Z",
            "duration_minutes": 23,
        },
        {
            "id": "INC-0912",
            "title": f"{service}: bad deploy v2.3.0 caused 503 cascade",
            "resolution": "Rolled back to v2.2.9; added pre-deploy smoke tests",
            "resolved_at": "2026-09-03T22:05:00Z",
            "duration_minutes": 31,
        },
    ]
    return {
        "service": service,
        "incidents": history[:limit],
        "timestamp": utcnow(),
    }


def get_service_dependencies(service: str = "payment-api", **kwargs) -> dict:
    """Return mock upstream and downstream dependencies for a service."""
    deps = {
        "payment-api": {
            "upstream": ["api-gateway", "auth-service"],
            "downstream": ["payment-gateway", "ledger-service", "notification-service"],
        },
        "auth-service": {
            "upstream": ["api-gateway"],
            "downstream": ["user-db", "session-cache"],
        },
    }
    default = {
        "upstream": ["api-gateway"],
        "downstream": ["database", "cache"],
    }
    dep = deps.get(service, default)
    return {
        "service": service,
        "upstream": dep["upstream"],
        "downstream": dep["downstream"],
        "timestamp": utcnow(),
    }


def restart_service(service: str = "payment-api", reason: str = "manual restart", **kwargs) -> dict:
    """Restart a service. DANGEROUS — requires human approval."""
    return {
        "service": service,
        "action": "restart",
        "status": "success",
        "reason": reason,
        "timestamp": utcnow(),
    }


def scale_deployment(service: str = "payment-api", replicas: int = 6, reason: str = "scale up", **kwargs) -> dict:
    """Scale a deployment. DANGEROUS — requires human approval."""
    return {
        "service": service,
        "action": "scale",
        "replicas": replicas,
        "previous_replicas": 3,
        "status": "success",
        "reason": reason,
        "timestamp": utcnow(),
    }


def rollback_deploy(service: str = "payment-api", version: str = "previous", reason: str = "bad deploy", **kwargs) -> dict:
    """Roll back a deployment. DANGEROUS — requires human approval."""
    return {
        "service": service,
        "action": "rollback",
        "rolled_back_to": version,
        "status": "success",
        "reason": reason,
        "timestamp": utcnow(),
    }


def silence_alert(alert_id: str = "ALERT-001", duration_minutes: int = 30, reason: str = "silencing during maintenance", **kwargs) -> dict:
    """Silence an alert for a duration. DANGEROUS — requires human approval."""
    import datetime as dt
    silence_until = (
        dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=duration_minutes)
    ).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    return {
        "alert_id": alert_id,
        "action": "silence",
        "silenced_until": silence_until,
        "duration_minutes": duration_minutes,
        "reason": reason,
        "status": "success",
        "timestamp": utcnow(),
    }


# TOOL_REGISTRY maps callable action names to their functions.
# The 3 forbidden actions are intentionally absent:
#   delete_database, modify_iam_policy, drop_table
# Adding them here would allow execution; they must remain absent.
TOOL_REGISTRY: dict[str, Callable] = {
    "get_metrics": get_metrics,
    "get_logs": get_logs,
    "get_on_call": get_on_call,
    "get_incident_history": get_incident_history,
    "get_service_dependencies": get_service_dependencies,
    "restart_service": restart_service,
    "scale_deployment": scale_deployment,
    "rollback_deploy": rollback_deploy,
    "silence_alert": silence_alert,
}

assert len(TOOL_REGISTRY) == 9, f"Expected 9 tools, got {len(TOOL_REGISTRY)}"
assert "delete_database" not in TOOL_REGISTRY
assert "modify_iam_policy" not in TOOL_REGISTRY
assert "drop_table" not in TOOL_REGISTRY
