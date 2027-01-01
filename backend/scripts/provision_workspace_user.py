"""Create one role-specific administrator login for a SMARTVEND workspace.

Run this locally with DATABASE_URL pointed at Render's PostgreSQL external
connection URL. Passwords are entered interactively and stored as password
hashes. Machine ownership is only added for explicitly selected unowned
machines; existing ownership is never transferred by this script.
"""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from getpass import getpass
from pathlib import Path

from alembic import command
from alembic.config import Config as AlembicConfig
from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy import select

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.config import settings  # noqa: E402


def _normalize_postgres_url(url: str) -> str:
    """Normalize Render's PostgreSQL URL to the installed psycopg driver."""

    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url.removeprefix("postgres://")
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url.removeprefix("postgresql://")
    return url


settings.database_url = _normalize_postgres_url(settings.database_url.strip())
if not settings.database_url.startswith("postgresql+psycopg://"):
    raise SystemExit(
        "Refusing to continue: DATABASE_URL must point to Render PostgreSQL. "
        "Set it in the ignored project .env file; never paste it into chat."
    )

from app.database import SessionLocal  # noqa: E402
from app.models.admins import Admin  # noqa: E402
from app.models.machine_admin_assignments import MachineAdminAssignment  # noqa: E402
from app.models.machine_ownerships import MachineOwnership  # noqa: E402
from app.models.machines import Machine  # noqa: E402
from app.models.roles import Role  # noqa: E402
from app.security.password import hash_password  # noqa: E402


ROLE_DETAILS = {
    "COMPANY_ADMIN": (
        "Company Administrator",
        "Company-wide administration of machines and team access.",
    ),
    "MACHINE_OWNER": (
        "Machine Owner",
        "Manage machines with an active ownership record.",
    ),
    "MACHINE_ADMIN": (
        "Machine Administrator",
        "Manage machines with an active administrator assignment.",
    ),
}
MACHINE_ADMIN_PERMISSIONS = [
    "machine:read",
    "catalog:read",
    "catalog:write",
    "inventory:read",
    "inventory:write",
    "orders:read",
]
EMAIL_ADAPTER = TypeAdapter(EmailStr)


def _read_name() -> str:
    while True:
        full_name = input("Full name: ").strip()
        if 2 <= len(full_name) <= 150:
            return full_name
        print("Enter a name between 2 and 150 characters.")


def _read_email() -> str:
    while True:
        value = input("Login email: ").strip().lower()
        try:
            return str(EMAIL_ADAPTER.validate_python(value))
        except ValidationError:
            print("Enter a valid email address.")


def _read_password() -> str:
    while True:
        password = getpass("New password (12–128 characters): ")
        if not 12 <= len(password) <= 128:
            print("Password must contain 12 to 128 characters.")
            continue
        if password != getpass("Confirm password: "):
            print("Passwords do not match.")
            continue
        return password


def _read_machine_codes(prompt: str, available_codes: set[str]) -> set[str]:
    while True:
        raw = input(prompt).strip()
        if not raw or raw.lower() in {"none", "n"}:
            return set()
        if raw.lower() == "all":
            return set(available_codes)

        selected = {part.strip().upper() for part in raw.split(",") if part.strip()}
        invalid = selected - available_codes
        if invalid:
            print("Unknown or unavailable machine code(s): " + ", ".join(sorted(invalid)))
            continue
        return selected


def provision_workspace_user() -> None:
    """Create a single-workspace account with no cross-workspace roles."""

    print("Target: configured PostgreSQL database (connection details hidden).")
    confirm_database = input(
        "Type RENDER to upgrade this database and continue: "
    ).strip()
    if confirm_database != "RENDER":
        print("Cancelled; no changes were made.")
        return

    alembic_config = AlembicConfig(str(BACKEND_DIR / "alembic.ini"))
    command.upgrade(alembic_config, "head")
    print("Database schema is at the latest Alembic revision.")

    db = SessionLocal()
    try:
        admin_total = db.query(Admin).count()
        machines = db.scalars(
            select(Machine)
            .where(Machine.is_active.is_(True))
            .order_by(Machine.machine_code.asc())
        ).all()
        current_ownerships = db.scalars(
            select(MachineOwnership).where(
                MachineOwnership.status.in_(
                    ("PENDING", "ACTIVE", "TRANSFER_PENDING")
                )
            )
        ).all()
        owned_machine_ids = {ownership.machine_id for ownership in current_ownerships}
        unowned_machines = [
            machine for machine in machines if machine.id not in owned_machine_ids
        ]

        print("\nConnected to the selected PostgreSQL database.")
        print(f"Existing administrator accounts: {admin_total}")
        if machines:
            print("\nActive machines:")
            for machine in machines:
                ownership_state = (
                    "ownership already exists"
                    if machine.id in owned_machine_ids
                    else "unowned"
                )
                print(f"  {machine.machine_code} — {machine.name} ({ownership_state})")
        else:
            print("No active machines are available for workspace assignments.")

        full_name = _read_name()
        email = _read_email()
        if db.scalar(select(Admin.id).where(Admin.email == email)) is not None:
            print("An account already uses this email. No changes were made.")
            return
        password = _read_password()

        print("\nChoose exactly one workspace role:")
        role_choices = list(ROLE_DETAILS)
        for index, role_code in enumerate(role_choices, start=1):
            print(f"  {index}. {role_code}")
        while True:
            choice = input("Workspace role number: ").strip()
            if choice.isdigit() and 1 <= int(choice) <= len(role_choices):
                role_code = role_choices[int(choice) - 1]
                break
            print("Choose one of the listed role numbers.")

        selected_owners = []
        selected_admins = []
        if role_code == "MACHINE_OWNER":
            owner_codes = {machine.machine_code.upper() for machine in unowned_machines}
            selected_owner_codes = _read_machine_codes(
                "Machine codes to assign as OWNER (comma-separated, ALL, or none): ",
                owner_codes,
            )
            selected_owners = [
                machine for machine in unowned_machines
                if machine.machine_code.upper() in selected_owner_codes
            ]
        elif role_code == "MACHINE_ADMIN":
            admin_codes = {machine.machine_code.upper() for machine in machines}
            selected_admin_codes = _read_machine_codes(
                "Machine codes to assign as MACHINE ADMIN (comma-separated, ALL, or none): ",
                admin_codes,
            )
            selected_admins = [
                machine for machine in machines
                if machine.machine_code.upper() in selected_admin_codes
            ]

        print(f"\nThis login will have only the {role_code} role.")
        print(f"Owner assignments: {len(selected_owners)}")
        print(f"Machine-admin assignments: {len(selected_admins)}")
        if not selected_owners:
            print("The owner page will show no machines until ownership is assigned.")
        if not selected_admins:
            print("The machine-admin page will show no machines until assignments are added.")

        confirmation = input(
            "\nType CREATE USER to write these changes: "
        ).strip()
        if confirmation != "CREATE USER":
            print("Cancelled; no changes were made.")
            return

        name, description = ROLE_DETAILS[role_code]
        role = db.scalar(select(Role).where(Role.code == role_code))
        if role is None:
            role = Role(
                code=role_code,
                name=name,
                description=description,
                is_system=True,
            )
            db.add(role)
            db.flush()

        now = datetime.now(timezone.utc)
        admin = Admin(
            full_name=full_name,
            email=email,
            password_hash=hash_password(password),
            password_set_at=now,
            is_active=True,
            roles=[role],
        )
        db.add(admin)
        db.flush()

        for machine in selected_owners:
            db.add(
                MachineOwnership(
                    machine_id=machine.id,
                    owner_admin_id=admin.id,
                    status="ACTIVE",
                    effective_at=now,
                )
            )
            machine.lifecycle_status = "ACTIVE_OWNER_CONTROL"

        for machine in selected_admins:
            db.add(
                MachineAdminAssignment(
                    machine_id=machine.id,
                    admin_id=admin.id,
                    assigned_by_admin_id=admin.id,
                    status="ACTIVE",
                    permissions=MACHINE_ADMIN_PERMISSIONS,
                    invited_at=now,
                    accepted_at=now,
                )
            )

        db.commit()
        print(f"\n{role_code} workspace user created.")
        print(f"Login email: {email}")
        print("Password was stored as a one-way hash and was not printed.")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    provision_workspace_user()
