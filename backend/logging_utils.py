"""
Centralized logging configuration for AirLink backend.
"""

import logging
from backend.config import LOGS_DIR


def configure_logging(level: int = logging.INFO) -> logging.Logger:
    """Configure root/application logging without duplicating handlers."""
    log_file = LOGS_DIR / "airlink.log"
    logger = logging.getLogger("wifi_analyzer")
    if not logger.handlers:
        formatter = logging.Formatter(
            "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
        )
        stream_handler = logging.StreamHandler()
        stream_handler.setFormatter(formatter)
        logger.addHandler(stream_handler)

        try:
            file_handler = logging.FileHandler(log_file, encoding="utf-8")
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)
        except OSError:
            pass

    logger.setLevel(level)
    return logger

