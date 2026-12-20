"""Shared utility helpers for deterministic IDs, rounding, and timestamps."""

from __future__ import annotations

from datetime import datetime, timezone
import uuid


def utc_now() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


def utc_iso(dt: datetime | None = None) -> str:
    target = dt or utc_now()
    if target.tzinfo is None:
        target = target.replace(tzinfo=timezone.utc)
    return target.isoformat()


def short_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


def round_metric(value: float, digits: int = 4) -> float:
    return round(float(value), digits)
