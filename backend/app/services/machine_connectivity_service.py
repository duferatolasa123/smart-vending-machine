from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models.machine_events import MachineEvent
from app.models.machines import Machine


def mark_stale_machines_offline(
    db: Session,
    machines: list[Machine] | None = None,
) -> int:
    """Mark online machines offline after their heartbeat expires."""

    now = datetime.now(timezone.utc)
    cutoff = now.timestamp() - settings.machine_heartbeat_timeout_seconds
    if machines is None:
        machines = db.scalars(
            select(Machine).where(
                Machine.is_active.is_(True),
                Machine.status == "online",
                Machine.last_seen_at.is_not(None),
            )
        ).all()

    changed = 0
    for machine in machines:
        if machine.last_seen_at is None:
            continue
        last_seen = machine.last_seen_at
        if last_seen.tzinfo is None:
            last_seen = last_seen.replace(tzinfo=timezone.utc)
        if last_seen.timestamp() > cutoff:
            continue

        machine.status = "offline"
        db.add(
            MachineEvent(
                machine_id=machine.id,
                event_type="MACHINE_CONNECTIVITY",
                severity="WARNING",
                event_code="HEARTBEAT_TIMEOUT",
                message="Machine heartbeat expired; machine marked offline.",
                event_data={
                    "last_seen_at": machine.last_seen_at.isoformat(),
                    "timeout_seconds": settings.machine_heartbeat_timeout_seconds,
                },
                occurred_at=now,
            )
        )
        changed += 1

    if changed:
        db.flush()
    return changed
