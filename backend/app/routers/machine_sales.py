from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.admins import Admin
from app.models.machine_sale_listings import MachineSaleListing
from app.schemas.machine_sale import (
    MachineSaleListingCreate,
    MachineSaleListingResponse,
    MachineSaleListingUpdate,
)
from app.security.dependencies import require_company_admin


router = APIRouter(prefix="/api", tags=["Machine Sales"])


@router.get("/sales/machines", response_model=list[MachineSaleListingResponse])
def list_public_machine_sales(db: Session = Depends(get_db)) -> list[MachineSaleListingResponse]:
    listings = db.scalars(
        select(MachineSaleListing)
        .where(MachineSaleListing.is_published.is_(True))
        .order_by(MachineSaleListing.created_at.asc())
    ).all()
    return [MachineSaleListingResponse.model_validate(listing) for listing in listings]


@router.get("/company/sales/machines", response_model=list[MachineSaleListingResponse])
def list_company_machine_sales(
    db: Session = Depends(get_db),
    _admin: Admin = Depends(require_company_admin),
) -> list[MachineSaleListingResponse]:
    listings = db.scalars(select(MachineSaleListing).order_by(MachineSaleListing.created_at.desc())).all()
    return [MachineSaleListingResponse.model_validate(listing) for listing in listings]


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
