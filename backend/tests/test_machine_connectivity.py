from datetime import datetime, timedelta, timezone

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.machine_events import MachineEvent
from app.models.machines import Machine
from app.services.machine_connectivity_service import mark_stale_machines_offline


def make_session() -> Session:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    return Session(engine)


def test_stale_online_machine_becomes_offline_and_is_audited() -> None:
    db = make_session()
    try:
        machine = Machine(
            machine_code="STALE-01",
            name="Stale machine",
            status="online",
            lifecycle_status="ACTIVE_OWNER_CONTROL",
            is_active=True,
            last_seen_at=datetime.now(timezone.utc) - timedelta(minutes=10),
        )
        db.add(machine)
        db.commit()

        assert mark_stale_machines_offline(db) == 1
        db.commit()

        assert db.get(Machine, machine.id).status == "offline"
        event = db.scalar(
            select(MachineEvent).where(MachineEvent.machine_id == machine.id)
        )
        assert event is not None
        assert event.event_code == "HEARTBEAT_TIMEOUT"
    finally:
        db.close()


def test_fresh_heartbeat_is_not_marked_offline() -> None:
    db = make_session()
    try:
        machine = Machine(
            machine_code="FRESH-01",
            name="Fresh machine",
            status="online",
            lifecycle_status="ACTIVE_OWNER_CONTROL",
            is_active=True,
            last_seen_at=datetime.now(timezone.utc),
        )
        db.add(machine)
        db.commit()

        assert mark_stale_machines_offline(db) == 0
        assert db.get(Machine, machine.id).status == "online"
    finally:
        db.close()
