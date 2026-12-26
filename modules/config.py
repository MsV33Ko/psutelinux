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
    alert_samples: int


class ConfigError(ValueError):
    pass


def _number(name: str, default: str, cast):
    value = os.environ.get(name, default)
    try:
        return cast(value)
    except ValueError:
        raise ConfigError(f"{name} must be a number, got {value!r}") from None


def load() -> Config:
    load_env_file()
    env = os.environ.get
    ids = env("TELEGRAM_ALLOWED_IDS", "").replace(" ", "").split(",")
    try:
        allowed_ids = frozenset(int(i) for i in ids if i)
    except ValueError:
        raise ConfigError("TELEGRAM_ALLOWED_IDS must be numeric IDs separated by commas "
                          "(send /id to the bot to get yours)") from None
    return Config(
        token=env("TELEGRAM_BOT_TOKEN", "").strip(),
        allowed_ids=allowed_ids,
        interval=max(5, _number("COLLECT_INTERVAL", "60", int)),
        retention_days=max(1, _number("RETENTION_DAYS", "7", int)),
        cpu_alert=_number("CPU_ALERT", "90", float),
        ram_alert=_number("RAM_ALERT", "90", float),
        disk_alert=_number("DISK_ALERT", "90", float),
        temp_alert=_number("TEMP_ALERT", "85", float),
        alert_cooldown=_number("ALERT_COOLDOWN", "900", int),
        alert_samples=max(1, _number("ALERT_SAMPLES", "3", int)),
    )
