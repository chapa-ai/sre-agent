"""Shared utilities for the SRE Agent."""
from datetime import datetime, timezone


def utcnow() -> str:
    """Return current UTC time as ISO-8601 string with millisecond precision and Z suffix."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
