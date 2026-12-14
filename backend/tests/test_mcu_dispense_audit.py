import hashlib
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from collections.abc import Generator

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models.categories import Category
from app.models.dispense_jobs import DispenseJob
from app.models.inventory import Inventory
from app.models.machine_events import MachineEvent
from app.models.machine_slots import MachineSlot
from app.models.machines import Machine
from app.models.order_items import OrderItem
from app.models.orders import Order
from app.models.products import Product


def make_context() -> tuple[TestClient, Session, Machine, str, DispenseJob]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    db = Session(engine)
    token = "dispense-audit-machine-token"
    machine = Machine(
        machine_code="AUDIT-01",
        name="Audit machine",
        status="online",
        lifecycle_status="ACTIVE_OWNER_CONTROL",
        is_active=True,
        machine_token_hash=hashlib.sha256(token.encode()).hexdigest(),
    )
    category = Category(name="Audit category")
    product = Product(
        category=category,
        name="Audit product",
        sku="AUDIT-SKU-01",
        price=Decimal("10.00"),
    )
    slot = MachineSlot(
        machine=machine,
        product=product,
        slot_code="A1",
        slot_number=1,
        motor_channel=1,
        capacity=10,
    )
    inventory = Inventory(slot=slot, quantity=2, reserved_quantity=1)
    order = Order(
        order_number="AUDIT-ORDER-01",
        machine=machine,
        status="PAID",
        subtotal=Decimal("10.00"),
        total_amount=Decimal("10.00"),
        currency="ETB",
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
    )
    item = OrderItem(
        order=order,
        product=product,
        machine_slot=slot,
        quantity=1,
        unit_price=Decimal("10.00"),
        line_total=Decimal("10.00"),
    )
    job = DispenseJob(
        order=order,
        order_item=item,
        machine=machine,
        machine_slot=slot,
        status="QUEUED",
        command_id="DISP-AUDIT-01",
    )
    db.add_all([machine, category, product, slot, inventory, order, item, job])
    db.commit()
    db.refresh(job)

    def override_db() -> Generator[Session, None, None]:
        yield db

    app.dependency_overrides[get_db] = override_db
    return TestClient(app), db, machine, token, job


def test_dispense_result_replay_is_idempotent_and_audited() -> None:
    client, db, machine, token, job = make_context()
    try:
        claim = client.get(
            f"/api/mcu/{machine.id}/dispense/next",
            headers={"X-Machine-Token": token},
        )
        assert claim.status_code == 200
        assert claim.json()["command_id"] == job.command_id

        payload = {
            "command_id": job.command_id,
            "status": "COMPLETED",
            "sensor_confirmed": True,
            "sensor_event_id": "SENSOR-01",
        }
        first = client.post(
            f"/api/mcu/{machine.id}/dispense/{job.id}/result",
            headers={"X-Machine-Token": token},
            json=payload,
        )
        replay = client.post(
            f"/api/mcu/{machine.id}/dispense/{job.id}/result",
            headers={"X-Machine-Token": token},
            json=payload,
        )

        assert first.status_code == 200
        assert replay.status_code == 200
        assert replay.json()["status"] == "COMPLETED"
        events = db.scalars(
            select(MachineEvent)
            .where(MachineEvent.machine_id == machine.id)
            .order_by(MachineEvent.created_at)
        ).all()
        assert [event.event_code for event in events] == [
            "DISPENSE_COMMAND_ISSUED",
            "DISPENSE_CONFIRMED",
            "DISPENSE_RESULT_REPLAY",
        ]
    finally:
        app.dependency_overrides.clear()
        db.close()

