import sqlite3
import pathlib
from logger import debug, critical, info, warn, error

#confs
try:
    db_path = pathlib.Path('psutelinux.db')
    db_path.touch(exist_ok=True)
except Exception as e:
    debug(e)

def load():