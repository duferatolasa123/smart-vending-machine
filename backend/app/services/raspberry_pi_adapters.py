from __future__ import annotations

from typing import Any, Protocol
from uuid import UUID

import httpx

from app.schemas.dispense_job import DispenseJobResponse
from app.schemas.mcu import McuDispenseCommand, McuDispenseProgress, McuDispenseResult
from app.services.raspberry_pi_bridge import McuBridgeClient, SerialTransport


class McuBridgeHttpError(RuntimeError):
    """Raised when the hosted MCU API cannot serve the bridge request."""


class LineStream(Protocol):
    timeout: float | None

    def write(self, data: bytes) -> Any:
        """Write bytes to a serial stream."""

    def readline(self) -> bytes:
        """Read one newline-delimited frame."""


class BackendMcuClient(McuBridgeClient):
    """Authenticated HTTP adapter used by the Raspberry Pi bridge."""

    def __init__(
        self,
        *,
        base_url: str,
        machine_id: UUID,
        machine_token: str,
        client: httpx.Client | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.machine_id = machine_id
        self.machine_token = machine_token
        self.client = client or httpx.Client(base_url=self.base_url, timeout=20)

    @property
    def _headers(self) -> dict[str, str]:
        return {"X-Machine-Token": self.machine_token}

    def claim_next_job(self) -> McuDispenseCommand | None:
        response = self.client.get(
            f"{self.base_url}/api/mcu/{self.machine_id}/dispense/next",
            headers=self._headers,
        )
        self._raise_for_status(response)
        payload = response.json()
        return None if payload is None else McuDispenseCommand.model_validate(payload)

    def report_result(
        self,
        job_id: str,
        result: McuDispenseResult,
    ) -> DispenseJobResponse:
        response = self.client.post(
            f"{self.base_url}/api/mcu/{self.machine_id}/dispense/{job_id}/result",
            headers=self._headers,
            json=result.model_dump(mode="json"),
        )
        self._raise_for_status(response)
        return DispenseJobResponse.model_validate(response.json())

    def report_progress(self, job_id: str, progress: McuDispenseProgress) -> DispenseJobResponse:
        response = self.client.post(
            f"{self.base_url}/api/mcu/{self.machine_id}/dispense/{job_id}/progress",
            headers=self._headers,
            json=progress.model_dump(mode="json"),
        )
        self._raise_for_status(response)
        return DispenseJobResponse.model_validate(response.json())

    @staticmethod
    def _raise_for_status(response: httpx.Response) -> None:
        if response.is_error:
            detail = response.text
            raise McuBridgeHttpError(
                f"MCU API request failed with HTTP {response.status_code}: {detail}"
            )

    def close(self) -> None:
        self.client.close()


class StreamSerialTransport(SerialTransport):
    """Adapter for pyserial-compatible newline-delimited streams."""

    def __init__(self, stream: LineStream) -> None:
        self.stream = stream

    def write_line(self, line: str) -> None:
        self.stream.write((line.rstrip("\r\n") + "\n").encode("ascii"))

    def read_line(self, timeout_seconds: float) -> str | None:
        previous_timeout = getattr(self.stream, "timeout", None)
        try:
            self.stream.timeout = timeout_seconds
            raw_line = self.stream.readline()
        except (TimeoutError, OSError):
            return None
        finally:
            self.stream.timeout = previous_timeout
        if not raw_line:
            return None
        return raw_line.decode("ascii").strip()
