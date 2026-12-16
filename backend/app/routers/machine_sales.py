from uuid import UUID
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.admins import Admin
from app.models.machine_sale_listings import MachineSaleListing
from app.models.machines import Machine
from app.schemas.machine_sale import (
    MachineSaleListingCreate,
    MachineSaleListingResponse,
    MachineSaleListingUpdate,
)
from app.security.dependencies import require_company_admin


router = APIRouter(prefix="/api", tags=["Machine Sales"])


def _machine_fallback_listing(machine: Machine) -> MachineSaleListingResponse:
    """Expose a newly registered machine before a richer listing is saved."""

    return MachineSaleListingResponse(
        id=machine.id,
        model_code=machine.machine_code,
        name=machine.name,
        description=(
            machine.location_description
            or f"{machine.name} vending machine, ready for company configuration and sale."
        ),
        price=Decimal("0.00"),
        currency="ETB",
        image_key="smartvend-compact",
        image_data=None,
        specifications={
            "Status": machine.status,
            "Lifecycle": machine.lifecycle_status,
            "Serial": machine.serial_number or "Not assigned",
            "Firmware": machine.firmware_version or "Not reported",
        },
        is_published=True,
        is_machine_record=True,
        created_at=machine.created_at,
        updated_at=machine.updated_at,
    )


def _with_unlisted_machines(
    listings: list[MachineSaleListingResponse],
    db: Session,
) -> list[MachineSaleListingResponse]:
    listed_codes = {listing.model_code.strip().upper() for listing in listings}
    machines = db.scalars(
        select(Machine)
        .where(Machine.is_active.is_(True), Machine.is_for_sale.is_(True))
        .order_by(Machine.created_at.asc())
    ).all()
    return listings + [
        _machine_fallback_listing(machine)
        for machine in machines
        if machine.machine_code.strip().upper() not in listed_codes
    ]


@router.get("/sales/machines", response_model=list[MachineSaleListingResponse])
def list_public_machine_sales(db: Session = Depends(get_db)) -> list[MachineSaleListingResponse]:
    listings = db.scalars(
        select(MachineSaleListing)
        .where(MachineSaleListing.is_published.is_(True))
        .order_by(MachineSaleListing.created_at.asc())
    ).all()
    return _with_unlisted_machines(
        [MachineSaleListingResponse.model_validate(listing) for listing in listings],
        db,
    )


@router.get("/company/sales/machines", response_model=list[MachineSaleListingResponse])
def list_company_machine_sales(
    db: Session = Depends(get_db),
    _admin: Admin = Depends(require_company_admin),
) -> list[MachineSaleListingResponse]:
    listings = db.scalars(select(MachineSaleListing).order_by(MachineSaleListing.created_at.desc())).all()
    return _with_unlisted_machines(
        [MachineSaleListingResponse.model_validate(listing) for listing in listings],
        db,
    )


@router.post(
    "/company/sales/machines",
    response_model=MachineSaleListingResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_machine_sale_listing(
    listing_data: MachineSaleListingCreate,
    db: Session = Depends(get_db),
    admin: Admin = Depends(require_company_admin),
) -> MachineSaleListingResponse:
    values = listing_data.model_dump()
    values["model_code"] = listing_data.model_code.strip().upper()
    values["currency"] = listing_data.currency.strip().upper()
    listing = MachineSaleListing(**values, created_by_admin_id=admin.id)
    db.add(listing)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="That machine model code already exists.") from exc
    db.refresh(listing)
    return MachineSaleListingResponse.model_validate(listing)


@router.delete(
    "/company/sales/machines/{listing_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_machine_sale_listing(
    listing_id: UUID,
    db: Session = Depends(get_db),
    _admin: Admin = Depends(require_company_admin),
) -> None:
    """Remove a sale listing without deleting the physical machine record."""

    listing = db.get(MachineSaleListing, listing_id)
    if listing is None:
        machine = db.get(Machine, listing_id)
        if machine is None:
            raise HTTPException(status_code=404, detail="Machine sale listing not found.")
        machine.is_for_sale = False
        db.commit()
        return

    machine = db.scalar(select(Machine).where(Machine.machine_code == listing.model_code))
    if machine is not None:
        machine.is_for_sale = False
    db.delete(listing)
    db.commit()


@router.patch(
    "/company/sales/machines/{listing_id}",
    response_model=MachineSaleListingResponse,
)
def update_machine_sale_listing(
    listing_id: UUID,
    listing_data: MachineSaleListingUpdate,
    db: Session = Depends(get_db),
    _admin: Admin = Depends(require_company_admin),
) -> MachineSaleListingResponse:
    listing = db.get(MachineSaleListing, listing_id)
    if listing is None:
        raise HTTPException(status_code=404, detail="Machine sale listing not found.")
    updates = listing_data.model_dump(exclude_unset=True)
    if "currency" in updates:
        updates["currency"] = updates["currency"].strip().upper()
    for field, value in updates.items():
        setattr(listing, field, value)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="That machine model code already exists.") from exc
    db.refresh(listing)
    return MachineSaleListingResponse.model_validate(listing)
