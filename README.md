# PsuteLinux

PsuteLinux is a small Linux system-monitoring project written in Python. It uses `psutil` to collect CPU, memory, disk, temperature, network, socket, and operating-system information, and SQLite for local event storage.

## Features

- Periodic collection into SQLite (`samples`, `socket_events`, `errors`) with retention.
- Telegram bot: `/status /cpu /ram /disk /net /temps /ports /history /id`, restricted to allowed user IDs.
- Alerts for CPU, RAM, disk, temperature and collector errors.
- Messages that fail to send are saved (newest 500, up to the retention period) and resent when Telegram is reachable.
- systemd service.

## Run manually

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp -n .env.example .env        # then fill in the token and your ID
.venv/bin/python main.py       # one-off status
.venv/bin/python main.py run   # collector + bot
python3 -m unittest test.test_app -v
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

Logs go to stderr (journald under systemd). Set `LOG_FILE` to also write a file.

## Project layout

```text
main.py             Status command and service entry point
modules/config.py   Environment settings
modules/collector.py Sampling and alerts
modules/bot.py      Telegram bot
modules/db.py       SQLite database setup
modules/status.py   System metrics collection
modules/logger.py   Logging configuration and helpers
db/                 SQLite database files
docs/               Project documentation
systemd/            Service unit and install script
test/               Experiments and development tests
```

## Notes

Temperature sensor availability depends on the Linux kernel and host hardware. Network socket inspection and some network details can require elevated permissions. Values not available on a system are returned as empty dictionaries or zeros by the relevant metric functions.
