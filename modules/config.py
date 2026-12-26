"""Settings from environment variables (and .env for manual runs)."""
import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_env_file(path: Path = ROOT / ".env") -> None:
    """Minimal .env reader; real environment variables take precedence."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


@dataclass(frozen=True)
class Config:
    token: str
    allowed_ids: frozenset
    interval: int
    retention_days: int
    cpu_alert: float
    ram_alert: float
    disk_alert: float
    temp_alert: float
    alert_cooldown: int


def load() -> Config:
    load_env_file()
    env = os.environ.get
    ids = env("TELEGRAM_ALLOWED_IDS", "").replace(" ", "").split(",")
    return Config(
        token=env("TELEGRAM_BOT_TOKEN", "").strip(),
        allowed_ids=frozenset(int(i) for i in ids if i),
        interval=max(5, int(env("COLLECT_INTERVAL", "60"))),
        retention_days=max(1, int(env("RETENTION_DAYS", "7"))),
        cpu_alert=float(env("CPU_ALERT", "90")),
        ram_alert=float(env("RAM_ALERT", "90")),
        disk_alert=float(env("DISK_ALERT", "90")),
        temp_alert=float(env("TEMP_ALERT", "85")),
        alert_cooldown=int(env("ALERT_COOLDOWN", "900")),
    )
