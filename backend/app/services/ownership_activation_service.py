from __future__ import annotations

import secrets
import hashlib
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.admins import Admin
from app.models.machine_ownerships import MachineOwnership
from app.models.machines import Machine
from app.models.orders import Order
from app.models.roles import Role
from app.models.audit_logs import AuditLog
from app.security.password import hash_password


class OwnershipActivationError(Exception):
    """Raised when a paid order cannot activate machine ownership."""


@dataclass(frozen=True)
class OwnershipActivationResult:
    ownership: MachineOwnership
    activation_token: str | None


@dataclass(frozen=True)
class OwnershipTransferResult:
    ownership: MachineOwnership
    owner: Admin
    activation_token: str | None


def provision_activation_account(
    db: Session,
    *,
    full_name: str,
    email: str,
    role_code: str,
    role_name: str,
    role_description: str,
) -> tuple[Admin, str]:
    """Create an active account with a one-time password setup token."""

    normalized_email = email.strip().lower()
    existing = db.scalar(select(Admin).where(Admin.email == normalized_email))
    if existing is not None:
        raise OwnershipActivationError(
            "An administrator account with this email already exists."
        )

    role = db.scalar(select(Role).where(Role.code == role_code))
    if role is None:
        role = Role(
            code=role_code,
            name=role_name,
            description=role_description,
            is_system=True,
        )
        db.add(role)
        db.flush()

    activation_token = secrets.token_urlsafe(48)
    account = Admin(
        full_name=full_name.strip(),
        email=normalized_email,
        password_hash=hash_password(secrets.token_urlsafe(32)),
        is_active=True,
        activation_token_hash=hashlib.sha256(
            activation_token.encode("utf-8")
        ).hexdigest(),
        activation_expires_at=datetime.now(timezone.utc) + timedelta(hours=24),
        roles=[role],
    )
    db.add(account)
    db.flush()
    return account, activation_token


def activate_paid_machine_ownership(
    db: Session, order: Order
) -> OwnershipActivationResult:
    """Create or reuse the owner account and ownership for a paid order."""

    if not order.customer_name or not order.customer_email:
        raise OwnershipActivationError(
            "The paid order does not contain the purchaser identity required "
            "to activate ownership."
        )

    machine = db.scalar(
        select(Machine).where(Machine.id == order.machine_id).with_for_update()
    )
    if machine is None:
        raise OwnershipActivationError("The order machine no longer exists.")

    ownership = db.scalar(
        select(MachineOwnership)
        .where(
            MachineOwnership.machine_id == machine.id,
            MachineOwnership.status.in_(("PENDING", "ACTIVE", "TRANSFER_PENDING")),
        )
        .with_for_update()
    )

    email = order.customer_email.strip().lower()
    owner = db.scalar(select(Admin).where(Admin.email == email))
    activation_token: str | None = None
    if owner is None:
        activation_token = secrets.token_urlsafe(48)
        owner = Admin(
            full_name=order.customer_name.strip(),
            email=email,
            password_hash=hash_password(secrets.token_urlsafe(32)),
            is_active=True,
            activation_token_hash=hashlib.sha256(
                activation_token.encode("utf-8")
            ).hexdigest(),
            activation_expires_at=datetime.now(timezone.utc).replace(
                microsecond=0
            ) + timedelta(hours=24),
        )
        db.add(owner)
        db.flush()

    owner_role = db.scalar(select(Role).where(Role.code == "MACHINE_OWNER"))
    if owner_role is None:
        owner_role = Role(
            code="MACHINE_OWNER",
            name="Machine Owner",
            description="Controls machines assigned through ownership.",
            is_system=True,
        )
        db.add(owner_role)
        db.flush()

    if owner_role not in owner.roles:
        owner.roles.append(owner_role)

    if ownership is not None:
        if ownership.owner_admin_id != owner.id:
            raise OwnershipActivationError(
                "The machine already has a different active ownership record."
            )
        ownership.status = "ACTIVE"
        ownership.effective_at = ownership.effective_at or datetime.now(timezone.utc)
        ownership.source_order_id = ownership.source_order_id or order.id
    else:
        ownership = MachineOwnership(
            machine_id=machine.id,
            owner_admin_id=owner.id,
            source_order_id=order.id,
            status="ACTIVE",
            effective_at=order.paid_at or datetime.now(timezone.utc),
        )
        db.add(ownership)

    machine.lifecycle_status = "ACTIVE_OWNER_CONTROL"
    db.flush()
    return OwnershipActivationResult(
        ownership=ownership,
        activation_token=activation_token,
    )


def transfer_machine_ownership(
    db: Session,
    *,
    machine: Machine,
    current_owner: Admin,
    new_owner_name: str,
    new_owner_email: str,
) -> OwnershipTransferResult:
    """Transfer a machine to another owner and record the ownership change."""

    email = new_owner_email.strip().lower()
    if not email or not new_owner_name.strip():
        raise OwnershipActivationError("The new owner name and email are required.")
    if email == current_owner.email.strip().lower():
        raise OwnershipActivationError("The machine is already assigned to this owner.")

    ownership = db.scalar(
        select(MachineOwnership)
        .where(
            MachineOwnership.machine_id == machine.id,
            MachineOwnership.status == "ACTIVE",
            MachineOwnership.owner_admin_id == current_owner.id,
        )
        .with_for_update()
    )
    if ownership is None:
        raise OwnershipActivationError(
            "The current administrator is not the active owner of this machine."
        )

    owner = db.scalar(
        select(Admin).where(Admin.email == email)
    )
    activation_token: str | None = None
    if owner is None:
        owner, activation_token = provision_activation_account(
            db,
            full_name=new_owner_name,
            email=email,
            role_code="MACHINE_OWNER",
            role_name="Machine Owner",
            role_description="Controls machines assigned through ownership.",
        )
    elif not owner.is_active:
        raise OwnershipActivationError("The new owner account is inactive.")

    owner_role = db.scalar(select(Role).where(Role.code == "MACHINE_OWNER"))
    if owner_role is None:
        owner_role = Role(
            code="MACHINE_OWNER",
            name="Machine Owner",
            description="Controls machines assigned through ownership.",
            is_system=True,
        )
        db.add(owner_role)
        db.flush()
    if owner_role not in owner.roles:
        owner.roles.append(owner_role)

    if owner.password_set_at is None:
        activation_token = secrets.token_urlsafe(48)
        owner.activation_token_hash = hashlib.sha256(
            activation_token.encode("utf-8")
        ).hexdigest()
        owner.activation_expires_at = datetime.now(timezone.utc) + timedelta(hours=24)

    now = datetime.now(timezone.utc)
    previous_owner_id = ownership.owner_admin_id
    ownership.status = "ENDED"
    ownership.ended_at = now
    new_ownership = MachineOwnership(
        machine_id=machine.id,
        owner_admin_id=owner.id,
        status="ACTIVE",
        effective_at=now,
    )
    db.add(new_ownership)

    from app.models.machine_admin_assignments import MachineAdminAssignment

    assignments = db.scalars(
        select(MachineAdminAssignment).where(
            MachineAdminAssignment.machine_id == machine.id,
            MachineAdminAssignment.status.in_(('INVITED', 'ACTIVE')),
        )
    ).all()
    for assignment in assignments:
        assignment.status = "REVOKED"
        assignment.revoked_at = now

    db.add(
        AuditLog(
            admin_id=current_owner.id,
            action="MACHINE_OWNERSHIP_TRANSFERRED",
            entity_type="MACHINE",
            entity_id=str(machine.id),
            description="Machine ownership was transferred to another owner.",
            old_values={"owner_admin_id": str(previous_owner_id)},
            new_values={"owner_admin_id": str(owner.id)},
        )
    )
    db.flush()
    return OwnershipTransferResult(
        ownership=new_ownership,
        owner=owner,
        activation_token=activation_token,
    )


def consume_owner_activation(
    db: Session,
    activation_token: str,
    new_password: str,
) -> Admin:
    """Consume a valid one-time owner activation token."""

    token_hash = hashlib.sha256(activation_token.encode("utf-8")).hexdigest()
    now = datetime.now(timezone.utc)
    owner = db.scalar(
        select(Admin).where(
            Admin.activation_token_hash == token_hash,
            Admin.activation_expires_at > now,
            Admin.is_active.is_(True),
        )
    )
    if owner is None:
        raise OwnershipActivationError("The owner activation token is invalid or expired.")

    owner.password_hash = hash_password(new_password)
    owner.password_set_at = now
    owner.activation_token_hash = None
    owner.activation_expires_at = None
    db.add(
        AuditLog(
            admin_id=owner.id,
            action="OWNER_ACCOUNT_ACTIVATED",
            entity_type="ADMIN",
            entity_id=str(owner.id),
            description="Owner activated the account using a one-time setup token.",
        )
    )
    db.commit()
    db.refresh(owner)
    return owner
