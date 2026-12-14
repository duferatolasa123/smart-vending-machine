from datetime import datetime, timezone
from uuid import uuid4

import httpx

from app.schemas.mcu import McuDispenseResult
from app.services.raspberry_pi_adapters import (
    BackendMcuClient,
    StreamSerialTransport,
)


def test_backend_client_claims_job_with_machine_credentials() -> None:
    machine_id = uuid4()
    job_id = uuid4()
    slot_id = uuid4()

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["X-Machine-Token"] == "machine-token"
        assert str(machine_id) in str(request.url)
        return httpx.Response(
            200,
            json={
                "job_id": str(job_id),
                "command_id": "DISP-HTTP-01",
                "machine_slot_id": str(slot_id),
                "slot_code": "A1",
                "motor_channel": 1,
                "quantity": 1,
                "x_position_mm": 10,
                "y_position_mm": 20,
                "pickup_height_mm": 30,
            },
            request=request,
        )

    client = BackendMcuClient(
        base_url="https://api.example.com",
        machine_id=machine_id,
        machine_token="machine-token",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    command = client.claim_next_job()

    assert command is not None
    assert command.job_id == job_id
    assert command.command_id == "DISP-HTTP-01"
    client.close()


def test_stream_transport_writes_and_reads_newline_delimited_frames() -> None:
    class FakeStream:
        timeout = None

        def __init__(self):
            self.written = []

        def write(self, data):
            self.written.append(data)

        def readline(self):
            return b"COMPLETED command_id=DISP-1 sensor_confirmed=true\n"

    stream = FakeStream()
    transport = StreamSerialTransport(stream)

    transport.write_line("DISPENSE_V2 command_id=DISP-1")
    response = transport.read_line(2.5)

    assert stream.written == [b"DISPENSE_V2 command_id=DISP-1\n"]
    assert response == "COMPLETED command_id=DISP-1 sensor_confirmed=true"
    assert stream.timeout is None


def test_backend_client_posts_result_and_preserves_sensor_data() -> None:
    machine_id = uuid4()
    job_id = uuid4()
    now = datetime.now(timezone.utc)
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["body"] = request.read()
        return httpx.Response(
            200,
            json={
                "id": str(job_id),
                "order_id": str(uuid4()),
                "order_item_id": str(uuid4()),
                "machine_id": str(machine_id),
                "machine_slot_id": str(uuid4()),
                "status": "COMPLETED",
                "attempt_count": 1,
                "command_id": "DISP-HTTP-01",
                "error_code": None,
                "error_message": None,
                "started_at": now.isoformat(),
                "completed_at": now.isoformat(),
                "sensor_confirmed": True,
                "sensor_event_id": "S-1",
                "created_at": now.isoformat(),
                "updated_at": now.isoformat(),
            },
            request=request,
        )

    client = BackendMcuClient(
        base_url="https://api.example.com",
        machine_id=machine_id,
        machine_token="machine-token",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    response = client.report_result(
        str(job_id),
        McuDispenseResult(
            command_id="DISP-HTTP-01",
            status="COMPLETED",
            sensor_confirmed=True,
            sensor_event_id="S-1",
        ),
    )

    assert response.status == "COMPLETED"
    assert b"sensor_confirmed" in captured["body"]
    client.close()
