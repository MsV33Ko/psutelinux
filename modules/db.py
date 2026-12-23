import sqlite3
from pathlib import Path
from .logger import logger

def init() ->None:
    try:
        Currentwd = Path(__file__).resolve().parent.parent
    except Exception as e:
        logger.error(f"Error getting current working directory: {e}")
        raise e
    db_dir = Currentwd / "db"
    db_path = db_dir / "psutelinux.db"
    if db_path.exists():logger.info(f"Database already exists at {db_path}")
    db_dir.mkdir(parents=True, exist_ok=True)
    logger.info(f"Database directory created at {db_dir}")
    try:
        db_init = sqlite3.connect(db_path)
        logger.info(f"Database created at {db_path}")
        with db_init:
            db_init.execute(
                """CREATE TABLE IF NOT EXISTS events(
                CPU TEXT, RAM TEXT, DISK TEXT, temperatures TEXT, NETWORK TEXT
                )"""
            )
    except sqlite3.Error as e:
        logger.error(f"Error creating table: {e}")
    finally:
        db_init.close()
        logger.info("Database initial connection closed")


