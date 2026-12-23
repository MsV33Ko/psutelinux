import sqlite3
from pathlib import Path

def init() ->None:
    Currentwd = Path(__file__).resolve().parent.parent
    db_dir = Currentwd / "db"
    db_path = db_dir / "psutelinux.db"
    if db_path.exists():return
    db_dir.mkdir(parents=True, exist_ok=True)
    db_init = sqlite3.connect(db_path)
    try:
        with db_init:
            db_init.execute(
                """CREATE TABLE IF NOT EXISTS events(
                time TEXT, level TEXT, message TEXT
                )"""
            )
    finally:
        db_init.close()

# init()