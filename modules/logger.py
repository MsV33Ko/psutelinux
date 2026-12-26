import logging
import os
import sys

# confs
# Always log to stderr (journald under systemd); add a file only if LOG_FILE is set.

_handlers = [logging.StreamHandler(sys.stderr)]
if os.environ.get("LOG_FILE"):
    _handlers.append(logging.FileHandler(os.environ["LOG_FILE"]))

logging.basicConfig(level=logging.INFO, handlers=_handlers,
                    format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

#functions

def info(msg: str) -> None:
    """info logs logging function"""
    logger.info(msg)

def error(msg: str) -> None:
    """error logs logging function"""
    logger.error(msg)

def warn(msg: str) -> None:
    """warn logs logging function"""
    logger.warning(msg)

def critical(msg: str) -> None:
    """critical logs logging function"""
    logger.critical(msg)

def debug(msg: str) -> None:
    """debug logs logging function"""
    logger.debug(msg)
