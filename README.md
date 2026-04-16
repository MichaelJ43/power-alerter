# power-alerter

Small **Raspberry Pi** service that reads two GPIO “utility sense” lines, derives **nominal / degraded / out** power states, logs **mock email** alerts on transitions, and exposes a minimal **HTTP API** for polling.

## States and alerts

- **nominal**: both sense paths OK  
- **degraded**: exactly one OK → alert **Power degraded** (from nominal only)  
- **out**: neither OK → alert **Power out** (from nominal or degraded)  
- Return to nominal from any non-nominal → alert **Power restored**

The first stable GPIO sample after startup establishes a **baseline** (no alert). Optional boot quiet period suppresses **alerts only** (see `QUIET_SECONDS_AFTER_BOOT`); status still updates.

## Requirements

- Raspberry Pi OS (or similar), Python **3.10+**
- User in the **`gpio`** group (recommended: dedicated service user)
- **3.3 V–safe** digital signals on two BCM pins (use relays, opto-isolators, or level shifters—never wire mains directly to GPIO)

## Install (on the Pi)

```bash
sudo adduser --system --group poweralerter
sudo usermod -aG gpio poweralerter
sudo mkdir -p /opt/power-alerter
sudo cp -a . /opt/power-alerter/
cd /opt/power-alerter
sudo python3 -m venv venv
sudo -u poweralerter ./venv/bin/pip install .
```

Create `/etc/power-alerter.env` (example):

```bash
GPIO_A_BCM=17
GPIO_B_BCM=27
ACTIVE_HIGH=1
GPIO_PULL=up
DEBOUNCE_MS=100
SAMPLE_MS=50
QUIET_SECONDS_AFTER_BOOT=30
HOST=0.0.0.0
PORT=8080
```

Install systemd:

```bash
sudo cp deploy/power-alerter.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now power-alerter.service
sudo journalctl -u power-alerter -f
```

Adjust `WorkingDirectory`, `ExecStart` paths, and `EnvironmentFile` in the unit if you install elsewhere.

## HTTP endpoints

- `GET /health` → `{"ok": true}`  
- `GET /status` → JSON snapshot (`a_ok`, `b_ok`, `state`, `raw_a`, `raw_b`, `last_transition`, `last_alert`, `uptime_s`)  
- `GET /` → plain text with the same fields (handy for `curl`)

## Environment variables

| Variable | Default | Meaning |
|----------|---------|---------|
| `GPIO_A_BCM` | `17` | BCM number for sensor A |
| `GPIO_B_BCM` | `27` | BCM number for sensor B |
| `ACTIVE_HIGH` | `1` | If `1`, line **high** = path OK; if `0`, **low** = OK |
| `GPIO_PULL` | `up` | `up`, `down`, or `none` (internal pull) |
| `DEBOUNCE_MS` | `100` | Time pair must be stable before committing |
| `SAMPLE_MS` | `50` | Loop sleep between reads |
| `QUIET_SECONDS_AFTER_BOOT` | `0` | Seconds after start during which alerts are suppressed |
| `HOST` | `0.0.0.0` | Bind address |
| `PORT` | `8080` | Listen port |
| `USE_MOCK_GPIO` | `0` | Set to `1` to use gpiozero’s **mock** pins (laptops / CI; not real hardware) |

## Mock email

Alerts call `notify()`, which logs a JSON line prefixed with `MOCK_EMAIL` at **WARNING** level (visible in `journalctl`). Replace `notify()` with SMTP or another channel when you have delivery details.

## Development

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
USE_MOCK_GPIO=1 pytest
```

Run locally (mock GPIO):

```bash
export USE_MOCK_GPIO=1
power-alerter
# or: uvicorn power_alerter.app:app --host 0.0.0.0 --port 8080
```

## Tests

```bash
pytest
```

State machine and debouncer are covered without hardware.
