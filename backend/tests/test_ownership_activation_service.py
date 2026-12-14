from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from app.database import Base
from app.models.machines import Machine
from app.models.machine_ownerships import MachineOwnership
from app.models.orders import Order
from app.models.admins import Admin
from app.models.audit_logs import AuditLog
from app.services.ownership_activation_service import (
    activate_paid_machine_ownership,
    consume_owner_activation,
    provision_activation_account,
    transfer_machine_ownership,
)
from app.security.password import verify_password


def make_session() -> Session:
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    return Session(engine)


def make_paid_order(db: Session) -> Order:
    machine = Machine(
        machine_code="SM-OWNER-01",
        name="Owner test machine",
        status="online",
        lifecycle_status="PAYMENT_PENDING",
        is_active=True,
    )
    db.add(machine)
    db.flush()
    order = Order(
        order_number="ORD-OWNER-TEST",
        machine_id=machine.id,
        customer_name="Test Owner",
        customer_email="owner@example.com",
        status="PAID",
        subtotal=Decimal("10.00"),
        total_amount=Decimal("10.00"),
        currency="ETB",
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=5),
        paid_at=datetime.now(timezone.utc),
    )
    db.add(order)
    db.commit()
    return order


def test_activation_creates_owner_and_machine_ownership() -> None:
    db = make_session()
    try:
        order = make_paid_order(db)

        ownership = activate_paid_machine_ownership(db, order)
        db.commit()

        owner = db.get(Admin, ownership.ownership.owner_admin_id)
        machine = db.get(Machine, order.machine_id)
        assert owner is not None
        assert owner.email == "owner@example.com"
        assert any(role.code == "MACHINE_OWNER" for role in owner.roles)
        assert machine is not None
        assert machine.lifecycle_status == "ACTIVE_OWNER_CONTROL"
    finally:
        db.close()


def test_activation_is_idempotent_for_replayed_payment() -> None:
    db = make_session()
    try:
        order = make_paid_order(db)

        first = activate_paid_machine_ownership(db, order)
        db.commit()
        second = activate_paid_machine_ownership(db, order)
        db.commit()

        ownership_count = db.scalar(
            select(func.count()).select_from(MachineOwnership)
        )
        owner_count = db.scalar(
            select(func.count()).select_from(Admin).where(
                Admin.email == "owner@example.com"
            )
        )
        assert first.ownership.id == second.ownership.id
        assert ownership_count == 1
        assert owner_count == 1
    finally:
        db.close()


def test_owner_activation_token_is_single_use() -> None:
    db = make_session()
    try:
        order = make_paid_order(db)
        result = activate_paid_machine_ownership(db, order)
        db.commit()

        assert result.activation_token is not None
        owner = consume_owner_activation(
            db,
            result.activation_token,
            "a-secure-owner-password",
        )
        assert verify_password("a-secure-owner-password", owner.password_hash)
        assert owner.activation_token_hash is None
        assert owner.password_set_at is not None

        try:
            consume_owner_activation(
                db,
                result.activation_token,
                "another-password",
            )
        except Exception as error:
            assert "invalid or expired" in str(error)
        else:
            raise AssertionError("The activation token was reusable.")
    finally:
        db.close()


def test_machine_admin_account_can_be_provisioned_for_activation() -> None:
    db = make_session()
    try:
        account, token = provision_activation_account(
            db,
            full_name="Assigned Operator",
            email="operator@example.com",
            role_code="MACHINE_ADMIN",
            role_name="Machine Administrator",
            role_description="Delegated control of assigned machines.",
        )
        db.commit()

        assert account.email == "operator@example.com"
        assert token
        assert any(role.code == "MACHINE_ADMIN" for role in account.roles)
    finally:
        db.close()


def test_machine_ownership_can_be_transferred_and_audited() -> None:
    db = make_session()
    try:
        order = make_paid_order(db)
        activation = activate_paid_machine_ownership(db, order)
        db.commit()
        current_owner = db.get(Admin, activation.ownership.owner_admin_id)
        machine = db.get(Machine, order.machine_id)
        assert current_owner is not None
        assert machine is not None

        transfer = transfer_machine_ownership(
            db,
            machine=machine,
            current_owner=current_owner,
            new_owner_name="Replacement Owner",
            new_owner_email="replacement@example.com",
        )
        db.commit()

        records = db.scalars(
            select(MachineOwnership)
            .where(MachineOwnership.machine_id == machine.id)
            .order_by(MachineOwnership.created_at)
        ).all()
        assert [record.status for record in records] == ["ENDED", "ACTIVE"]
        assert transfer.owner.email == "replacement@example.com"
        assert transfer.activation_token
        assert db.scalar(
            select(func.count()).select_from(AuditLog).where(
                AuditLog.action == "MACHINE_OWNERSHIP_TRANSFERRED"
            )
        ) == 1
    finally:
        db.close()
