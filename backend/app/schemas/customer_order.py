from decimal import Decimal
from uuid import UUID

from app.schemas.common import BaseSchema


class CustomerOrderItemStatus(BaseSchema):
    product_name: str
    quantity: int
    delivered_quantity: int
    dispense_status: str | None
    sensor_confirmed: bool | None
    sensor_event_id: str | None
    error_code: str | None


class CustomerOrderStatusResponse(BaseSchema):
    order_id: UUID
    order_number: str
    order_status: str
    payment_status: str | None
    refund_status: str | None
    refund_amount: Decimal | None
    total_amount: Decimal
    currency: str
    items: list[CustomerOrderItemStatus]
