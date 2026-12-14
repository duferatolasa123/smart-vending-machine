from uuid import uuid4

from app.schemas.mcu import McuDispenseCommand, McuDispenseResult
from app.services.raspberry_pi_bridge import (
    DispenseBridge,
    SerialProtocolError,
    encode_dispense_command,
    parse_serial_response,
)


def make_command() -> McuDispenseCommand:
    return McuDispenseCommand(
        job_id=uuid4(),
        command_id="DISP-BRIDGE-01",
        machine_slot_id=uuid4(),
        slot_code="A1",
        motor_channel=1,
        quantity=1,
        x_position_mm=120,
        y_position_mm=240,
        pickup_height_mm=80,
    )


def test_command_encoding_matches_arduino_contract() -> None:
    encoded = encode_dispense_command(make_command())

    assert encoded == (
        "DISPENSE_V2 command_id=DISP-BRIDGE-01 x_mm=120 y_mm=240 "
        "pickup_z_mm=80 quantity=1 sensor_timeout=12"
    )


def test_response_parser_rejects_wrong_command_id() -> None:
    try:
        parse_serial_response(
            "COMPLETED command_id=OTHER sensor_confirmed=true",
            expected_command_id="DISP-BRIDGE-01",
        )
    except SerialProtocolError as error:
        assert "command ID" in str(error)
    else:
        raise AssertionError("A mismatched Arduino response was accepted.")


def test_bridge_forwards_final_result_and_ignores_started_message() -> None:
    command = make_command()
    written: list[str] = []
    reported: list[tuple[str, McuDispenseResult]] = []

    class Backend:
        def claim_next_job(self):
            return command

        def report_result(self, job_id, result):
            reported.append((job_id, result))
            return result

    class Serial:
        lines = iter([
            "STARTED command_id=DISP-BRIDGE-01 profile=XY_GRAB_RELEASE_V1",
            "COMPLETED command_id=DISP-BRIDGE-01 sensor_confirmed=true sensor_event_id=S-1",
        ])

        def write_line(self, line):
            written.append(line)

        def read_line(self, _timeout_seconds):
            return next(self.lines)

    result = DispenseBridge(Backend(), Serial()).process_once()

    assert written[0].startswith("DISPENSE_V2 command_id=DISP-BRIDGE-01")
    assert result.status == "COMPLETED"
    assert reported[0][1].sensor_confirmed is True


def test_bridge_reports_serial_timeout_as_failed() -> None:
    command = make_command()
    reported: list[McuDispenseResult] = []

    class Backend:
        def claim_next_job(self):
            return command

        def report_result(self, _job_id, result):
            reported.append(result)
            return result

    class Serial:
        def write_line(self, _line):
            pass

        def read_line(self, _timeout_seconds):
            return None

    result = DispenseBridge(
        Backend(),
        Serial(),
        clock=iter([1000.0, 1043.0]).__next__,
    ).process_once()

    assert result.status == "FAILED"
    assert reported[0].error_code == "BRIDGE_SERIAL_TIMEOUT"
