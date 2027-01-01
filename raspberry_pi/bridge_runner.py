"""Online Raspberry Pi bridge for one SmartVend machine."""

from __future__ import annotations

import logging
import os
import shlex
import time
from datetime import datetime, timezone
from typing import Any

import httpx
import serial


LOGGER = logging.getLogger("smartvend.bridge")


def required_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def parse_response(line: str, command_id: str) -> tuple[str, dict[str, str]]:
    parts = shlex.split(line.strip())
    if not parts or parts[0] not in {"STARTED", "PROGRESS", "COMPLETED", "FAILED"}:
        raise ValueError("Unknown Arduino response type")
    values: dict[str, str] = {}
    for part in parts[1:]:
        if "=" not in part:
            raise ValueError("Arduino response contains an invalid field")
        key, value = part.split("=", 1)
        if not key or not value:
            raise ValueError("Arduino response contains an empty field")
        values[key] = value
    if values.get("command_id") != command_id:
        raise ValueError("Arduino response command ID does not match")
    return parts[0], values


class Backend:
    def __init__(self, base_url: str, machine_id: str, token: str) -> None:
        self.machine_id = machine_id
        self.client = httpx.Client(
            base_url=base_url.rstrip("/"),
            headers={"X-Machine-Token": token},
            timeout=20,
        )

    def heartbeat(self) -> None:
        response = self.client.post(
            f"/api/mcu/{self.machine_id}/heartbeat",
            json={"firmware_version": os.environ.get("FIRMWARE_VERSION", "pi-bridge-1.0")},
        )
        response.raise_for_status()

    def next_job(self) -> dict[str, Any] | None:
        response = self.client.get(f"/api/mcu/{self.machine_id}/dispense/next")
        response.raise_for_status()
        return response.json()

    def report(self, job_id: str, result: dict[str, Any]) -> None:
        response = self.client.post(
            f"/api/mcu/{self.machine_id}/dispense/{job_id}/result",
            json=result,
        )
        response.raise_for_status()

    def report_progress(self, job_id: str, progress: dict[str, Any]) -> None:
        response = self.client.post(
            f"/api/mcu/{self.machine_id}/dispense/{job_id}/progress",
            json=progress,
        )
        response.raise_for_status()

    def close(self) -> None:
        self.client.close()


def failed_result(command_id: str, error_code: str, message: str) -> dict[str, Any]:
    return {
        "command_id": command_id,
        "status": "FAILED",
        "sensor_confirmed": False,
        "delivered_quantity": 0,
        "delivered_positions": [],
        "error_code": error_code,
        "error_message": message,
        "completed_at": datetime.now(timezone.utc).isoformat(),
    }


def process_job(backend: Backend, device: serial.Serial, job: dict[str, Any]) -> None:
    command_id = str(job["command_id"])
    cells = "|".join(
        f"{cell['row_number']},{cell['column_number']}"
        for cell in job["rack_positions"]
    )
    command = (
        f"DISPENSE_V3 command_id={command_id} "
        f"x_mm={job['x_position_mm']} y_mm={job['y_position_mm']} "
        f"pickup_z_mm={job['pickup_height_mm']} quantity={job['quantity']} "
        f"cells={cells} "
        f"sensor_timeout={job.get('sensor_timeout_seconds', 12)}\n"
    )
    device.write(command.encode("ascii"))
    deadline = time.monotonic() + int(job.get("sensor_timeout_seconds", 12)) + 30
    try:
        while time.monotonic() < deadline:
            line = device.readline().decode("ascii").strip()
            if not line:
                continue
            status, values = parse_response(line, command_id)
            if status == "PROGRESS":
                LOGGER.info(
                    "Dispense %s confirmed item %s/%s from row %s, column %s",
                    command_id,
                    values.get("delivered", "?"),
                    values.get("total", "?"),
                    values.get("row", "?"),
                    values.get("column", "?"),
                )
                try:
                    backend.report_progress(
                        str(job["job_id"]),
                        {
                            "command_id": command_id,
                            "delivered": int(values["delivered"]),
                            "total": int(values["total"]),
                            "row_number": int(values["row"]),
                            "column_number": int(values["column"]),
                            "sensor_event_id": values.get("sensor_event_id"),
                        },
                    )
                except Exception:
                    LOGGER.exception("Could not persist progress for dispense %s; continuing to terminal result", command_id)
                continue
            if status == "STARTED":
                continue
            delivered_positions = []
            for cell in values.get("delivered_cells", "").split("|"):
                if not cell or cell == "none":
                    continue
                row, column = cell.split(",", 1)
                delivered_positions.append({"row_number": int(row), "column_number": int(column)})
            backend.report(
                str(job["job_id"]),
                {
                    "command_id": command_id,
                    "status": status,
                    "sensor_confirmed": values.get("sensor_confirmed", "false").lower() == "true",
                    "delivered_quantity": int(values.get("delivered_quantity", len(delivered_positions))),
                    "delivered_positions": delivered_positions,
                    "sensor_event_id": values.get("sensor_event_id"),
                    "error_code": values.get("error_code"),
                    "error_message": values.get("error_message"),
                    "completed_at": datetime.now(timezone.utc).isoformat(),
                },
            )
            return
        backend.report(
            str(job["job_id"]),
            failed_result(command_id, "BRIDGE_SERIAL_TIMEOUT", "Arduino did not return a final result in time."),
        )
    except Exception as exc:
        LOGGER.exception("Dispense job failed: %s", job["job_id"])
        backend.report(str(job["job_id"]), failed_result(command_id, "BRIDGE_SERIAL_ERROR", str(exc)))


def main() -> None:
    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"))
    backend = Backend(required_env("BACKEND_URL"), required_env("MACHINE_ID"), required_env("MACHINE_TOKEN"))
    device = serial.Serial(
        port=required_env("SERIAL_PORT"),
        baudrate=int(os.environ.get("SERIAL_BAUD", "115200")),
        timeout=1,
    )
    poll_seconds = float(os.environ.get("POLL_SECONDS", "2"))
    heartbeat_seconds = float(os.environ.get("HEARTBEAT_SECONDS", "30"))
    next_heartbeat = 0.0
    try:
        while True:
            now = time.monotonic()
            if now >= next_heartbeat:
                backend.heartbeat()
                next_heartbeat = now + heartbeat_seconds
            job = backend.next_job()
            if job:
                process_job(backend, device, job)
            else:
                time.sleep(poll_seconds)
    finally:
        device.close()
        backend.close()


if __name__ == "__main__":
    main()
