"""Structured audit trail for the SRE Agent.

Every agent action — read-only, dangerous (approved or rejected), or forbidden (blocked) —
is written to two stores:
  1. audit/audit.jsonl  — newline-delimited JSON, easy to inspect with jq
  2. SQLite audit_records table — queryable by tenant_id and incident_id

Dual-write rationale: JSONL for human inspection, SQLite for programmatic queries.
At demo scale both writes are synchronous and local so consistency loss is minimal.

tenant_id enforcement: AuditLog.write() raises ValueError if tenant_id is missing.
This is a hard invariant — no audit record may exist without tenant attribution.
"""
import json
import os
import sqlite3
from typing import TypedDict


class AuditRecord(TypedDict):
    record_id: str
    incident_id: str
    tenant_id: str
    actor: str
    action_name: str
    action_args: dict
    action_type: str    # "read-only" | "dangerous" | "forbidden"
    result: str         # "success" | "rejected" | "blocked" | "error" | "pending"
    approved_by: str | None
    timestamp: str
    error_detail: str | None


_CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS audit_records (
    record_id    TEXT PRIMARY KEY,
    incident_id  TEXT NOT NULL,
    tenant_id    TEXT NOT NULL,
    actor        TEXT NOT NULL,
    action_name  TEXT NOT NULL,
    action_args  TEXT NOT NULL,  -- JSON string
    action_type  TEXT NOT NULL,
    result       TEXT NOT NULL,
    approved_by  TEXT,
    timestamp    TEXT NOT NULL,
    error_detail TEXT
);
"""

_CREATE_IDX_TENANT = """
CREATE INDEX IF NOT EXISTS idx_audit_tenant
    ON audit_records (tenant_id, incident_id);
"""

_CREATE_IDX_INCIDENT = """
CREATE INDEX IF NOT EXISTS idx_audit_incident
    ON audit_records (incident_id);
"""


class AuditLog:
    """Dual-write audit log: JSONL file + SQLite table.

    Usage:
        log = AuditLog("audit/state.db", "audit/audit.jsonl")
        log.write(record)
        records = log.query("acme", "INC-001")
        log.close()

    Approval gap note: for dangerous actions, callers should write a record with
    result="pending" BEFORE calling interrupt(), then a second record with
    result="approved" or result="rejected" after the human responds. This ensures
    an approval request is audited even if the process is killed while waiting.
    """

    def __init__(self, db_path: str, jsonl_path: str) -> None:
        self._db_path = db_path
        self._jsonl_path = jsonl_path

        # Ensure parent directories exist
        os.makedirs(os.path.dirname(db_path) if os.path.dirname(db_path) else ".", exist_ok=True)
        os.makedirs(os.path.dirname(jsonl_path) if os.path.dirname(jsonl_path) else ".", exist_ok=True)

        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.execute(_CREATE_TABLE_SQL)
        self._conn.execute(_CREATE_IDX_TENANT)
        self._conn.execute(_CREATE_IDX_INCIDENT)
        self._conn.commit()

    def write(self, record: AuditRecord) -> None:
        """Persist an audit record to both SQLite and JSONL.

        Raises:
            ValueError: if tenant_id is missing or empty — hard invariant.
        """
        if not record.get("tenant_id"):
            raise ValueError(
                f"AuditRecord rejected: tenant_id is required. "
                f"Record: {record.get('record_id', '<no id>')}"
            )

        # SQLite write — INSERT OR IGNORE handles duplicate record_id on resume
        self._conn.execute(
            """
            INSERT OR IGNORE INTO audit_records
                (record_id, incident_id, tenant_id, actor, action_name,
                 action_args, action_type, result, approved_by, timestamp, error_detail)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record["record_id"],
                record["incident_id"],
                record["tenant_id"],
                record["actor"],
                record["action_name"],
                json.dumps(record.get("action_args", {})),
                record["action_type"],
                record["result"],
                record.get("approved_by"),
                record["timestamp"],
                record.get("error_detail"),
            ),
        )
        self._conn.commit()

        # JSONL write — append one line
        with open(self._jsonl_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(record) + "\n")

    def query(self, tenant_id: str, incident_id: str) -> list[AuditRecord]:
        """Return all audit records for a tenant+incident, ordered by timestamp.

        Uses parameterised query — never string interpolation.
        """
        cursor = self._conn.execute(
            """
            SELECT record_id, incident_id, tenant_id, actor, action_name,
                   action_args, action_type, result, approved_by, timestamp, error_detail
            FROM audit_records
            WHERE tenant_id = ? AND incident_id = ?
            ORDER BY timestamp
            """,
            (tenant_id, incident_id),
        )
        rows = cursor.fetchall()
        result: list[AuditRecord] = []
        for row in rows:
            result.append(
                AuditRecord(
                    record_id=row[0],
                    incident_id=row[1],
                    tenant_id=row[2],
                    actor=row[3],
                    action_name=row[4],
                    action_args=json.loads(row[5]),
                    action_type=row[6],
                    result=row[7],
                    approved_by=row[8],
                    timestamp=row[9],
                    error_detail=row[10],
                )
            )
        return result

    def close(self) -> None:
        """Close the SQLite connection."""
        self._conn.close()
