from datetime import datetime
from uuid import UUID

from app.schemas.common import BaseSchema, TimestampSchema


class MachineAdminMachineResponse(TimestampSchema):
    id: UUID
    machine_code: str
    name: str
    status: str
    lifecycle_status: str
    is_active: bool
    firmware_version: str | None
    last_seen_at: datetime | None
    permissions: list[str]
