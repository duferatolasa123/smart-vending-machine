# Raspberry Pi online kiosk and Arduino bridge

The Raspberry Pi is the machine-side device. The Pi does **not** host the
database or payment service. It connects outbound over HTTPS to the hosted
backend and runs two local processes:

1. A Chromium kiosk showing only the customer vending flow.
2. `bridge_runner.py`, which polls the hosted backend and controls the local
   Arduino over USB serial.

The Arduino must never be exposed to the public internet. The hosted backend
remains the source of truth for products, prices, payments, inventory, orders,
and dispense state.

## Online architecture

```text
Customer touchscreen
        |
        v
Pi Chromium kiosk: /shop -> /checkout -> /payment -> /order/{id}
        | HTTPS (public frontend API)
        v
Hosted backend + PostgreSQL + Chapa
        ^ HTTPS + X-Machine-Token
        |
Pi bridge_runner.py
        |
        +-- USB serial -> Arduino -> motors + delivery sensor
```

The kiosk build redirects every non-customer route back to `/shop` when
`VITE_KIOSK_MODE=true`. The final collection confirmation is shown only when
the backend has received a completed dispense result with
`sensor_confirmed=true`.

## 1. Prepare the hosted services

Deploy the backend and frontend somewhere with HTTPS. Configure the backend
with PostgreSQL and live Chapa settings as described in
[`PAYMENT_DEPLOYMENT.md`](../PAYMENT_DEPLOYMENT.md). The backend must be
reachable from the Pi at `https://YOUR-BACKEND-DOMAIN`.

Create or provision one machine record per physical machine. Save the
following values for this Pi:

- `MACHINE_ID`: the machine UUID;
- `MACHINE_TOKEN`: the one-time machine credential returned by the company
  machine-credential endpoint.

The machine token is a secret. Store it only on the Pi; never put it in the
frontend `.env`, browser JavaScript, Arduino firmware, or Git.

## 2. Build the Pi-only frontend

From the repository's `frontend` directory on the Pi:

```bash
cp .env.kiosk.example .env
nano .env
npm install
npm run build
```

Set the values in `frontend/.env`:

```dotenv
VITE_API_BASE_URL=https://YOUR-BACKEND-DOMAIN
VITE_KIOSK_MODE=true
VITE_MACHINE_ID=YOUR-MACHINE-UUID
```

`VITE_MACHINE_ID` is required for kiosk mode. The kiosk refuses to select a
different machine, even if another online machine is returned by the API.

Serve `frontend/dist` with Nginx or another local static web server. Configure
the server to fall back to `index.html` so direct `/shop`, `/checkout`, and
`/order/...` loads work.

Example Chromium launch:

```bash
chromium --kiosk --noerrdialogs --disable-session-crashed-bubble \
  --disable-infobars http://127.0.0.1/shop
```

The Pi needs internet access for the hosted API, Chapa payment page, and
payment verification. The frontend itself can be served locally from the Pi.

## 3. Install and configure the bridge

On Raspberry Pi OS:

```bash
cd raspberry_pi
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
cp bridge-env.example bridge.env
nano bridge.env
```

Example `bridge.env`:

```dotenv
BACKEND_URL=https://YOUR-BACKEND-DOMAIN
MACHINE_ID=YOUR-MACHINE-UUID
MACHINE_TOKEN=YOUR-MACHINE-TOKEN
SERIAL_PORT=/dev/ttyACM0
SERIAL_BAUD=115200
FIRMWARE_VERSION=pi-bridge-1.0
POLL_SECONDS=2
HEARTBEAT_SECONDS=30
```

Start it manually for commissioning:

```bash
. raspberry_pi/.venv/bin/activate
python raspberry_pi/bridge_runner.py
```

The runner sends a machine heartbeat, claims only jobs for its configured
machine, sends the movement command to the Arduino, and reports the final
sensor result to the hosted backend.

## 4. Run the bridge as a service

Create `/etc/systemd/system/smartvend-bridge.service`:

```ini
[Unit]
Description=SmartVend Raspberry Pi bridge
After=network-online.target
Wants=network-online.target

[Service]
WorkingDirectory=/opt/smartvend/raspberry_pi
EnvironmentFile=/opt/smartvend/raspberry_pi/bridge.env
ExecStart=/opt/smartvend/raspberry_pi/.venv/bin/python bridge_runner.py
Restart=always
RestartSec=5
User=pi

[Install]
WantedBy=multi-user.target
```

Enable it:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now smartvend-bridge
sudo journalctl -u smartvend-bridge -f
```

The bridge must be running before accepting real paid orders. If it stops,
the backend heartbeat will mark the machine offline and new orders should not
be accepted for that machine.

## Dispense flow and safety contract

The bridge uses:

- `GET /api/mcu/{machine_id}/dispense/next`
- `POST /api/mcu/{machine_id}/dispense/{job_id}/progress`
- `POST /api/mcu/{machine_id}/dispense/{job_id}/result`
- `POST /api/mcu/{machine_id}/heartbeat`

The Arduino command is newline-delimited and correlated by `command_id`.
`x_mm`/`y_mm` identify the calibrated centre of row 1, column 1 for that
product rack. `cells` is the backend-selected row/column list, in dispense
order; quantity must equal the number of cells:

```text
DISPENSE_V3 command_id=<id> x_mm=<rack_x> y_mm=<rack_y> pickup_z_mm=<z> quantity=<quantity> cells=1,1|1,2 sensor_timeout=<seconds>
```

The Arduino maps columns to X using `RACK_COLUMN_PITCH_MM` and rows to Y using
`RACK_ROW_PITCH_MM`. Set both to measured cell-centre spacing in
`SmartVendingMachine.ino`; zero leaves motion disabled. The Arduino homes,
moves to one exact cell, performs the existing grip/release sequence, waits for
a fresh delivery-sensor confirmation, then advances to the next listed cell.
It emits one `PROGRESS` response per confirmed item; the bridge persists each
sensor-confirmed cell before continuing. The terminal response
includes `delivered_quantity` and `delivered_cells`, including partial progress
on failure. Only a sensor-confirmed full quantity is a successful delivery:

```text
COMPLETED command_id=<id> sensor_confirmed=true delivered_quantity=<quantity> delivered_cells=<confirmed-cell-list> sensor_event_id=<id>
```

Timeouts, jams, failed homing, failed grip, invalid coordinates or command
parameters, and missing sensor signals must return `FAILED`. Never report
`COMPLETED` based only on motor movement.

Before connecting motors, verify the Arduino board, motor-driver pins, sensor
type, serial baud rate, motor timing, emergency stop, and electrical power
isolation. Those values cannot be safely inferred from this repository.
