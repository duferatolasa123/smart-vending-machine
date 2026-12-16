
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models.admins import Admin
from app.models.roles import Role
from app.schemas.admin import (
    AdminLogin,
    AdminPasswordChange,
    AdminResponse,
    CompanyRegistration,
    OwnerActivationRequest,
)
from app.schemas.token import TokenResponse
from app.security.dependencies import get_current_admin
from app.services.admin_auth_service import (
    authenticate_admin,
    change_admin_password,
    get_admin_response_data,
)
from app.services.ownership_activation_service import (
    OwnershipActivationError,
    consume_owner_activation,
)
from app.security.token import create_access_token
from app.security.password import hash_password


router = APIRouter(
    prefix="/api/admin/auth",
    tags=["Administrator Authentication"],
)


@router.post("/register-company", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register_company_account(
    registration: CompanyRegistration,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Create a self-service company administrator account."""

    email = str(registration.email).strip().lower()
    if db.scalar(select(Admin).where(Admin.email == email)) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists.")

    role = db.scalar(select(Role).where(Role.code == "COMPANY_ADMIN"))
    if role is None:
        role = Role(
            code="COMPANY_ADMIN",
            name="Company Administrator",
            description="Manage company machines and delegated machine administrators.",
            is_system=True,
        )
        db.add(role)
        db.flush()

    admin = Admin(
        full_name=registration.full_name,
        email=email,
        password_hash=hash_password(registration.password.get_secret_value()),
        password_set_at=datetime.now(timezone.utc),
        is_active=True,
        roles=[role],
    )
    db.add(admin)
    try:
        db.commit()
        db.refresh(admin)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists.")

    return TokenResponse(
        access_token=create_access_token(admin.id),
        token_type="bearer",
        expires_in=settings.access_token_expire_minutes * 60,
    )


@router.post(
    "/activate-owner",
    response_model=TokenResponse,
    summary="Activate a purchased machine-owner account",
)
def activate_owner_account(
    activation: OwnerActivationRequest,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Consume a one-time owner setup token and issue an access token."""

    try:
        owner = consume_owner_activation(
            db=db,
            activation_token=activation.activation_token,
            new_password=activation.new_password.get_secret_value(),
        )
    except OwnershipActivationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return TokenResponse(
        access_token=create_access_token(owner.id),
        token_type="bearer",
        expires_in=settings.access_token_expire_minutes * 60,
    )


def get_client_ip(request: Request) -> str | None:
    """Get the direct client IP address."""

    if request.client is None:
        return None

    return request.client.host


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Administrator login",
)
def admin_login(
    credentials: AdminLogin,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Authenticate an administrator and return a JWT."""

    result = authenticate_admin(
        db=db,
        email=str(credentials.email),
        password=credentials.password.get_secret_value(),
        ip_address=get_client_ip(request),
    )

    if result is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password, or inactive account.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    _, token = result

    return TokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in=settings.access_token_expire_minutes * 60,
    )


@router.get(
    "/me",
    response_model=AdminResponse,
    summary="Get current administrator",
)
def get_my_profile(
    current_admin: Admin = Depends(get_current_admin),
) -> dict[str, Any]:
    """Return the authenticated administrator's profile."""

    return get_admin_response_data(current_admin)


@router.post(
    "/change-password",
    status_code=status.HTTP_200_OK,
    summary="Change administrator password",
)
def change_my_password(
    password_data: AdminPasswordChange,
    request: Request,
    current_admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Change the password of the authenticated administrator."""

    try:
        change_admin_password(
            db=db,
            admin=current_admin,
            current_password=(
                password_data.current_password.get_secret_value()
            ),
            new_password=(
                password_data.new_password.get_secret_value()
            ),
            ip_address=get_client_ip(request),
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    return {"message": "Password changed successfully."}
