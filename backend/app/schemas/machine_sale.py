from decimal import Decimal
from uuid import UUID

from pydantic import Field

from app.schemas.common import BaseSchema, TimestampSchema


class MachineSaleListingCreate(BaseSchema):
    model_code: str = Field(min_length=2, max_length=80)
    name: str = Field(min_length=2, max_length=150)
    description: str = Field(min_length=10)
    price: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    currency: str = Field(default="ETB", min_length=3, max_length=3)
    image_key: str = Field(min_length=2, max_length=100)
    image_data: str | None = Field(default=None, max_length=2_000_000)
    specifications: dict[str, str] = Field(default_factory=dict)
    is_published: bool = True


class MachineSaleListingUpdate(BaseSchema):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    description: str | None = Field(default=None, min_length=10)
    price: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    image_key: str | None = Field(default=None, min_length=2, max_length=100)
    image_data: str | None = Field(default=None, max_length=2_000_000)
    specifications: dict[str, str] | None = None
    is_published: bool | None = None


class MachineSaleListingResponse(TimestampSchema):
    id: UUID
    model_code: str
    name: str
    description: str
    price: Decimal
    currency: str
    image_key: str
    image_data: str | None = None
    specifications: dict[str, str]
    is_published: bool
    is_machine_record: bool = False
