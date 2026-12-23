# PsuteLinux

PsuteLinux is a small Linux system-monitoring project written in Python. It uses `psutil` to collect CPU, memory, disk, temperature, network, socket, and operating-system information, and SQLite for local event storage.

## Project status

The project is currently a Python module-based prototype:

- `main.py` initializes the SQLite database.
- `modules/status.py` exposes functions for reading system metrics.
- `modules/db.py` creates the database directory and `events` table.
- `modules/logger.py` configures application logging.
- No command-line interface or daemon setup is included yet.

## Requirements

- Python 3
- `psutil`
- Linux access to the system metrics you want to collect

## Installation

Clone the repository and install `psutil`:

```bash
python3 -m pip install --user psutil
```

## Run

From the project root:

```bash
python3 main.py
```

This initializes:

- Database: `db/psutelinux.db`
- Log file: `sys.log`

The log file is created in the current working directory.

## Database

The `events` table is created automatically by `modules/db.py`:

```sql
CREATE TABLE IF NOT EXISTS events (
    CPU TEXT,
    RAM TEXT,
    DISK TEXT,
    temperatures TEXT,
    NETWORK TEXT
);
```

The database and table are created using SQLite, so no database server is required.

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

`modules/logger.py` provides `debug`, `info`, `warn`, `error`, and `critical` helpers. Logging is configured at `INFO` level and writes to `sys.log`.

## Project layout

```text
main.py             Database initialization entry point
modules/db.py       SQLite database setup
modules/status.py   System metrics collection
modules/logger.py   Logging configuration and helpers
db/                 SQLite database files
docs/               Project documentation
systemd/            Reserved for future systemd service files
test/               Experiments and development tests
```

## Notes

Temperature sensor availability depends on the Linux kernel and host hardware. Network socket inspection and some network details can require elevated permissions. Values not available on a system are returned as empty dictionaries or zeros by the relevant metric functions.
