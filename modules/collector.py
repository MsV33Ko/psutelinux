"""Periodic sampling and threshold alerts."""
import html
import time

from . import db, status
from .logger import error


class Collector:
    def __init__(self, cfg, notify=None):
        self.cfg = cfg
        self.notify = notify or (lambda text: False)
        self.ports = None
        self.last_alert = {}
        self.last_prune = 0.0

    def tick(self) -> None:
        snap = status.snapshot()
        db.insert_sample(snap)
        self._track_ports(snap["ts"])
        self._check_alerts(snap)
        if time.monotonic() - self.last_prune > 3600 or not self.last_prune:
            db.prune(self.cfg.retention_days)
            self.last_prune = time.monotonic()

    def _track_ports(self, ts: int) -> None:
        current = status.listening_ports()
        if self.ports is None:
            changes = [(p, "seen") for p in current]
        else:
            changes = [(p, "opened") for p in current - self.ports]
            changes += [(p, "closed") for p in self.ports - current]
        db.insert_socket_events(
            [(ts, proto, ip, port, "LISTEN", pid, event)
             for (proto, ip, port, pid), event in changes])
        self.ports = current

    def _check_alerts(self, snap: dict) -> None:
        checks = (
            ("CPU", snap["cpu_pct"], self.cfg.cpu_alert, "%"),
            ("RAM", snap["ram"].get("percent"), self.cfg.ram_alert, "%"),
            ("Disk /", snap["disk"].get("percent"), self.cfg.disk_alert, "%"),
            ("Temp", snap["max_temp_c"], self.cfg.temp_alert, "°C"),
        )
        now = time.monotonic()
        for name, value, limit, unit in checks:
            if value is None or value < limit:
                continue
            last = self.last_alert.get(name)
            if last is not None and now - last < self.cfg.alert_cooldown:
                continue
            if self.notify(f"🚨 <b>Alert · {name}</b>\nCurrent: <b>{value}{unit}</b>\nThreshold: {limit:g}{unit}"):
                self.last_alert[name] = now

    def _report_error(self, exc: Exception) -> None:
        key = f"error:{type(exc).__name__}"
        now = time.monotonic()
        last = self.last_alert.get(key)
        if last is not None and now - last < self.cfg.alert_cooldown:
            return
        try:
            if self.notify(f"❌ <b>Collector error</b>\n<code>{html.escape(f'{type(exc).__name__}: {exc}'[:500])}</code>"):
                self.last_alert[key] = now
        except Exception as e:
            error(f"could not report error: {e}")

    def run(self, stop) -> None:
        while not stop.is_set():
            try:
                self.tick()
            except Exception as e:
                error(f"collector failed: {e}")
                try:
                    db.insert_error("collector", e)
                except Exception as db_error:
                    error(f"could not store error: {db_error}")
                self._report_error(e)
            stop.wait(self.cfg.interval)
