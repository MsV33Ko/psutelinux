import logging

# confs

logging.basicConfig(filename='sys.log', level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

#functions

def info(msg: str) -> None: 
    """info logs logging function"""
    logger.info(msg)
    return None

def error(msg: str) ->None: 
    """error logs logging function"""
    logger.error(msg)
    return None

def warn(msg: str) -> None: 
    """warn logs logging function"""
    logger.warning(msg)
    return None

def critical(msg: str) -> None: 
    """critical logs logging function"""
    logger.critical(msg)
    return None

def debug(msg: str) -> None: 
    """debug logs logging function"""
    logger.debug(msg)
    return None
