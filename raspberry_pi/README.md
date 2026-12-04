# Raspberry Pi kiosk and Arduino bridge

The Raspberry Pi is the machine-side gateway. It should run:

1. The customer kiosk browser, serving the built `frontend` application.
2. A small hardware bridge that polls the hosted backend for dispense jobs.
3. A USB serial connection to the Arduino that drives motors and reads the drop sensor.

The Arduino must not be exposed to the public internet. The hosted backend remains the source of truth for payment, inventory, and job state.

## Dispense flow

```text
Customer -> Pi kiosk -> hosted API -> queued dispense job
                                      ^
Pi bridge -- HTTPS + X-Machine-Token
    |
    +-- USB serial -> Arduino -> motor + delivery sensor
    |
    +-- HTTPS result -> hosted API
```

The bridge uses these existing backend endpoints:

- `GET /api/mcu/{machine_id}/dispense/next`
- `POST /api/mcu/{machine_id}/dispense/{job_id}/result`

Send the machine token in the `X-Machine-Token` header. Store it only on the Pi, never in the frontend or Arduino firmware repository.

## XY gantry dispense contract

Each `machine_slots` row now stores the calibrated pickup position in
millimetres: `x_position_mm`, `y_position_mm`, and `pickup_height_mm`. The
demo seed maps the six products to a 3-column by 2-row shelf. These values are
machine calibration data, not customer input; adjust them after homing and
testing the real frame.

The backend's `GET .../dispense/next` response uses protocol version `2.0` and
includes `gantry_profile=XY_GRAB_RELEASE_V1` plus the slot coordinates. The Pi
must execute this sequence:

1. Home X and Y and verify both limit switches.
2. Move the belt/pulley carriage to `(x_position_mm, y_position_mm)`.
3. Lower the grabber to `pickup_height_mm`, close it, and verify the grip.
4. Raise the grabber, move to the customer pickup tray, lower, open the grabber,
   and retract to the safe position.
5. Wait for the delivery sensor. Only then report `COMPLETED` with
   `sensor_confirmed=true`.

The backend will decrement inventory and mark the order complete only after
that sensor-confirmed result. A timeout, jam, failed homing check, failed grip,
or missing sensor signal must be reported as `FAILED`.

## Arduino serial contract

Use a newline-delimited command/response protocol with an idempotent `command_id`. A bridge implementation should send a command equivalent to:

```text
DISPENSE_V2 command_id=<id> x_mm=<x> y_mm=<y> pickup_z_mm=<z> quantity=<quantity> sensor_timeout=<seconds>
```

The Arduino should respond with progress and a final result, for example:

```text
STARTED command_id=<id> profile=XY_GRAB_RELEASE_V1
COMPLETED command_id=<id> sensor_confirmed=true sensor_event_id=<id>
```

On timeout, jam, invalid channel, or a missing delivery-sensor signal, return `FAILED` with an error code. The Pi bridge then forwards the final status to the backend. Do not report `COMPLETED` unless the physical delivery sensor confirms the item.

Before connecting motors, confirm the Arduino board, motor-driver pins, sensor type, serial baud rate, motor run time, and electrical power isolation. Those hardware values cannot be safely guessed from this repository.
