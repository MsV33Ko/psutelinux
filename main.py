import argparse
import signal
import sys
import threading

from modules import config, db, status
from modules.bot import TelegramBot
from modules.collector import Collector
from modules.logger import logger


def show_status() -> None:
    print(f"cpu: {status.cpu_percentage()}%")
    for name, values in (("ram", status.ram()), ("disk", status.disk("/"))):
        for key, value in values.items():
            print(f"{name}.{key}: {value}")


def run_service() -> None:
    try:
        cfg = config.load()
    except config.ConfigError as e:
        logger.error(f"configuration error: {e}")
        sys.exit(78)  # EX_CONFIG: systemd does not restart on this code
    db.init()
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())

    bot = None
    if cfg.token:
        bot = TelegramBot(cfg.token, cfg.allowed_ids)
        if not cfg.allowed_ids:
            logger.warning("TELEGRAM_ALLOWED_IDS is empty: only /id will work")
        # daemon thread: a pending long poll must not delay shutdown
        threading.Thread(target=bot.run, args=(stop,), daemon=True).start()
    else:
        logger.warning("TELEGRAM_BOT_TOKEN is not set: collecting only")

    logger.info("PsuteLinux started")
    Collector(cfg, notify=bot.broadcast if bot else None).run(stop)
    logger.info("PsuteLinux stopped")


def main() -> None:
    parser = argparse.ArgumentParser(description="PsuteLinux system monitor")
    parser.add_argument("command", nargs="?", default="status", choices=["status", "run"])
    if parser.parse_args().command == "run":
        run_service()
    else:
        show_status()


if __name__ == "__main__":
    main()
