import logging
from .config import get_settings

def setup_logging():
    s = get_settings()
    logging.basicConfig(
        level=getattr(logging, s.LOG_LEVEL),
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )
    return logging.getLogger(s.APP_NAME)
