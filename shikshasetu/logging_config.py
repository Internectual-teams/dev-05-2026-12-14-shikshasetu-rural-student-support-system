"""Structured logging configuration for ShikshaSetu Data Pipeline & CLI Tool.

Ticket: PY-0002-W4-03
"""

import logging
import sys
from pathlib import Path
from typing import Optional

from shikshasetu.exceptions import FileOperationError

LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
DATE_FORMAT = "%Y-%m-%dT%H:%M:%S%z"


class StructuredFormatter(logging.Formatter):
    """Formatter that outputs ISO-like timestamps, log levels, logger name, and message."""

    def __init__(self) -> None:
        super().__init__(fmt=LOG_FORMAT, datefmt=DATE_FORMAT)


def configure_logging(
    level: str = "INFO",
    log_file: Optional[str] = None,
    logger_name: str = "shikshasetu",
) -> logging.Logger:
    """Configure structured logging for console and optional file output.

    Args:
        level: Logging level name (DEBUG, INFO, WARNING, ERROR, CRITICAL).
        log_file: Optional path to write structured logs to disk.
        logger_name: Root logger name for the application.

    Returns:
        Configured logging.Logger instance.

    Raises:
        ValueError: If an invalid log level is provided.
        FileOperationError: If the log file or its parent directory cannot be opened.
    """
    numeric_level = getattr(logging, level.upper(), None)
    if not isinstance(numeric_level, int):
        raise ValueError(f"Invalid log level: {level!r}")

    logger = logging.getLogger(logger_name)
    logger.setLevel(numeric_level)
    logger.propagate = False

    # Clear existing handlers so repeated calls (e.g., in tests) stay idempotent.
    for existing in list(logger.handlers):
        logger.removeHandler(existing)
        existing.close()

    formatter = StructuredFormatter()

    stream_handler = logging.StreamHandler(sys.stderr)
    stream_handler.setLevel(numeric_level)
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)

    if log_file:
        log_path = Path(log_file)
        try:
            log_path.parent.mkdir(parents=True, exist_ok=True)
            file_handler = logging.FileHandler(log_path, encoding="utf-8")
        except OSError as exc:
            raise FileOperationError(
                f"Failed to initialize log file: {exc}",
                file_path=str(log_path),
                operation="open_log",
            ) from exc

        file_handler.setLevel(numeric_level)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    return logger
