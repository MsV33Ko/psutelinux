# PsuteLinux

PsuteLinux is a small Linux system-monitoring project written in Python. It uses `psutil` to collect CPU, memory, disk, temperature, network, socket, and operating-system information, and SQLite for local event storage.

## Features

- Periodic collection into SQLite (`samples`, `socket_events`, `errors`) with retention.
- Telegram bot with a dashboard, inline buttons and a command menu, restricted to allowed user IDs.
- Alerts for CPU, RAM, disk, temperature and collector errors.
- Messages that fail to send are saved (newest 500, up to the retention period) and resent when Telegram is reachable.
- systemd service.

## Requirements

- Linux with Python 3 and `venv` (Debian/Ubuntu: `sudo apt install python3-venv`)
- `psutil` (listed in `requirements.txt`)
- systemd, to run as a service

## Telegram setup

1. Create a bot with `@BotFather` and put its token in `TELEGRAM_BOT_TOKEN`.
2. Start the program, then send `/id` to your bot in a private chat.
3. Add that number to `TELEGRAM_ALLOWED_IDS` and restart.

| Command | Shows |
|---|---|
| `/status` | CPU, memory, disk and temperature summary |
| `/cpu`, `/ram`, `/disk` | A single metric |
| `/net` | Traffic counters and interfaces |
| `/temps` | Temperature sensors |
| `/ports` | Listening ports |
| `/history [hours]` | Average and maximum (default 1 hour) |
| `/id` | Your Telegram user ID |
| `/help` | Command list |

## Configuration

The service reads `/etc/psutelinux.env`; manual runs read `.env` in the project root.

```ini
TELEGRAM_BOT_TOKEN=123456789:AAExampleTokenReplaceMe
TELEGRAM_ALLOWED_IDS=111111111,222222222
COLLECT_INTERVAL=60
RETENTION_DAYS=7
CPU_ALERT=90
RAM_ALERT=90
DISK_ALERT=90
TEMP_ALERT=85
ALERT_COOLDOWN=900
ALERT_SAMPLES=3
```

| Variable | Meaning |
|---|---|
| `TELEGRAM_BOT_TOKEN` | Bot token. If empty, only data collection runs |
| `TELEGRAM_ALLOWED_IDS` | Comma-separated user IDs that may read data and receive alerts |
| `COLLECT_INTERVAL` | Seconds between samples (minimum 5) |
| `RETENTION_DAYS` | Days to keep stored data |
| `CPU_ALERT`, `RAM_ALERT`, `DISK_ALERT` | Alert thresholds in percent |
| `TEMP_ALERT` | Temperature threshold in °C |
| `ALERT_COOLDOWN` | Minimum seconds between repeated alerts while a value stays high |
| `ALERT_SAMPLES` | Consecutive samples needed to raise or clear an alert |

Put comments on their own lines, and never commit your token.

## Run manually

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp -n .env.example .env        # then fill in the token and your ID
.venv/bin/python main.py       # one-off status
.venv/bin/python main.py run   # collector + bot
.venv/bin/python -m unittest test.test_app -v
```

## Install as a service

```bash
sudo ./systemd/install.sh
sudo nano /etc/psutelinux.env
sudo systemctl restart psutelinux
journalctl -u psutelinux -f
```

## Stop or uninstall

```bash
sudo systemctl stop psutelinux            # stop until next boot
sudo systemctl disable --now psutelinux   # stop and do not start at boot
sudo ./systemd/uninstall.sh               # remove, keep settings and data
sudo ./systemd/uninstall.sh --purge       # also delete settings, data and user
```

The service stores data in `/var/lib/psutelinux`. It runs unprivileged, so PIDs of other users' sockets are not visible.

## Metrics API

The functions in `modules/status.py` can be imported and used by other Python code:

```python
from modules.status import cpu_percentage, ram, disk, temps, net_interfaces

print(cpu_percentage())
print(ram())
print(disk("/"))
print(temps())
print(net_interfaces())
```

Available functions include:

- `cpu_percentage(interval=0.5)` - CPU usage percentage
- `ram()` - memory and swap usage
- `disk(path="/")` - disk usage for a path
- `temps()` - maximum detected temperature per sensor chip
- `net_interfaces()` - interface state, address, MAC, MTU, and speed
- `net_io()` - network traffic counters
- `active_sockets(kind="inet", limit=100)` - active TCP/UDP socket connections

## Logging

Logs go to stderr (journald under systemd). To also write a file, set the `LOG_FILE` environment variable. In manual runs, export it in the shell (it is not read from `.env`). For the service, add it to `/etc/psutelinux.env` with a path under `/var/lib/psutelinux`.

## Project layout

```text
main.py             Status command and service entry point
modules/config.py   Environment settings
modules/collector.py Sampling and alerts
modules/bot.py      Telegram bot
modules/db.py       SQLite storage and unsent message queue
modules/status.py   System metrics collection
modules/logger.py   Logging configuration and helpers
db/                 SQLite database files
docs/               Project documentation
systemd/            Service unit, install and uninstall scripts
requirements.txt    Python dependencies
.env.example        Settings template
test/               Experiments and development tests
```

## Notes

Temperature sensor availability depends on the Linux kernel and host hardware. Network socket inspection and some network details can require elevated permissions. Values not available on a system are returned as empty dictionaries or zeros by the relevant metric functions.
