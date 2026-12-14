from __future__ import annotations

import shlex
import time
from datetime import datetime, timezone
from typing import Callable, Protocol

from app.schemas.mcu import McuDispenseCommand, McuDispenseResult


class SerialProtocolError(ValueError):
    """Raised when the Arduino sends an invalid serial message."""


class McuBridgeClient(Protocol):
    def claim_next_job(self) -> McuDispenseCommand | None:
        """Claim one queued job from the hosted backend."""

    def report_result(
        self,
        job_id: str,
        result: McuDispenseResult,
    ) -> object:
        """Forward the final Arduino result to the hosted backend."""


class SerialTransport(Protocol):
    def write_line(self, line: str) -> None:
        """Write one newline-delimited command to the Arduino."""

    def read_line(self, timeout_seconds: float) -> str | None:
        """Read one line, returning None when the timeout expires."""


def encode_dispense_command(command: McuDispenseCommand) -> str:
    """Encode a backend dispense command for the Arduino serial contract."""

    return (
        "DISPENSE_V2 "
        f"command_id={command.command_id} "
        f"x_mm={command.x_position_mm} "
        f"y_mm={command.y_position_mm} "
        f"pickup_z_mm={command.pickup_height_mm} "
        f"quantity={command.quantity} "
        f"sensor_timeout={command.sensor_timeout_seconds}"
    )


def parse_serial_response(
    line: str,
    *,
    expected_command_id: str,
) -> tuple[str, dict[str, str]]:
    """Parse one Arduino response and enforce command correlation."""

    try:
        parts = shlex.split(line.strip())
    except ValueError as exc:
        raise SerialProtocolError("Malformed Arduino response.") from exc
    if not parts or parts[0] not in {"STARTED", "COMPLETED", "FAILED"}:
        raise SerialProtocolError("Unknown Arduino response type.")

    values: dict[str, str] = {}
    for part in parts[1:]:
        if "=" not in part:
            raise SerialProtocolError("Arduino response contains an invalid field.")
        key, value = part.split("=", 1)
        if not key or not value:
            raise SerialProtocolError("Arduino response contains an empty field.")
        values[key] = value

    if values.get("command_id") != expected_command_id:
        raise SerialProtocolError("Arduino response command ID does not match.")
    return parts[0], values


def _result_from_response(
    status: str,
    values: dict[str, str],
) -> McuDispenseResult:
    sensor_confirmed = values.get("sensor_confirmed", "false").lower()
    if sensor_confirmed not in {"true", "false"}:
        raise SerialProtocolError("Arduino sensor_confirmed value is invalid.")
    return McuDispenseResult(
        command_id=values["command_id"],
        status=status,
        sensor_confirmed=sensor_confirmed == "true",
        sensor_event_id=values.get("sensor_event_id"),
        error_code=values.get("error_code"),
        error_message=values.get("error_message"),
        completed_at=datetime.now(timezone.utc),
    )


class DispenseBridge:
    """Translate one backend job into one idempotent Arduino transaction."""

    def __init__(
        self,
        backend: McuBridgeClient,
        serial: SerialTransport,
        *,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.backend = backend
        self.serial = serial
        self.clock = clock

    def process_once(self) -> object | None:
        command = self.backend.claim_next_job()
        if command is None:
            return None

        self.serial.write_line(encode_dispense_command(command))
        deadline = self.clock() + command.sensor_timeout_seconds + 30
        while self.clock() < deadline:
            line = self.serial.read_line(max(0.0, deadline - self.clock()))
            if line is None:
                break
            status, values = parse_serial_response(
                line,
                expected_command_id=command.command_id,
            )
            if status == "STARTED":
                continue
            result = _result_from_response(status, values)
            return self.backend.report_result(str(command.job_id), result)

        timeout_result = McuDispenseResult(
            command_id=command.command_id,
            status="FAILED",
            error_code="BRIDGE_SERIAL_TIMEOUT",
            error_message="Arduino did not return a final dispense result in time.",
            completed_at=datetime.now(timezone.utc),
        )
        return self.backend.report_result(str(command.job_id), timeout_result)
