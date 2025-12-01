"""
Structured Logging Configuration
Provides JSON-formatted logs for better searchability and analysis
"""

import logging
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict
import os


class JSONFormatter(logging.Formatter):
    """Custom JSON formatter for structured logging."""

    def format(self, record: logging.LogRecord) -> str:
        """
        Format log record as JSON.

        Args:
            record: Log record to format

        Returns:
            JSON string
        """
        log_data = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
            "process": record.process,
            "thread": record.thread,
        }

        # Add exception info if present
        if record.exc_info:
            log_data["exception"] = {
                "type": record.exc_info[0].__name__ if record.exc_info[0] else None,
                "message": str(record.exc_info[1]) if record.exc_info[1] else None,
                "traceback": self.formatException(record.exc_info)
            }

        # Add extra fields
        if hasattr(record, "extra_fields"):
            log_data.update(record.extra_fields)

        return json.dumps(log_data)


class StructuredLogger:
    """
    Structured logger with JSON output and multiple handlers.
    """

    def __init__(
        self,
        name: str,
        log_level: str = "INFO",
        log_file: Path = None,
        console_output: bool = True
    ):
        """
        Initialize structured logger.

        Args:
            name: Logger name
            log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
            log_file: Path to log file (optional)
            console_output: Whether to output to console
        """
        self.logger = logging.getLogger(name)
        self.logger.setLevel(getattr(logging, log_level.upper()))
        self.logger.handlers.clear()  # Clear any existing handlers

        # JSON formatter
        json_formatter = JSONFormatter()

        # Console handler (JSON format)
        if console_output:
            console_handler = logging.StreamHandler(sys.stdout)
            console_handler.setFormatter(json_formatter)
            self.logger.addHandler(console_handler)

        # File handler (JSON format)
        if log_file:
            log_file = Path(log_file)
            log_file.parent.mkdir(parents=True, exist_ok=True)

            file_handler = logging.FileHandler(log_file)
            file_handler.setFormatter(json_formatter)
            self.logger.addHandler(file_handler)

    def _log(self, level: str, message: str, **kwargs):
        """
        Internal log method with extra fields.

        Args:
            level: Log level
            message: Log message
            **kwargs: Extra fields to include in log
        """
        extra_dict = {"extra_fields": kwargs} if kwargs else {}
        getattr(self.logger, level)(message, extra=extra_dict)

    def debug(self, message: str, **kwargs):
        """Log debug message."""
        self._log("debug", message, **kwargs)

    def info(self, message: str, **kwargs):
        """Log info message."""
        self._log("info", message, **kwargs)

    def warning(self, message: str, **kwargs):
        """Log warning message."""
        self._log("warning", message, **kwargs)

    def error(self, message: str, **kwargs):
        """Log error message."""
        self._log("error", message, **kwargs)

    def critical(self, message: str, **kwargs):
        """Log critical message."""
        self._log("critical", message, **kwargs)

    def exception(self, message: str, **kwargs):
        """Log exception with traceback."""
        self._log("error", message, **kwargs)
        self.logger.exception(message, extra={"extra_fields": kwargs} if kwargs else {})


# Global logger instances
_loggers: Dict[str, StructuredLogger] = {}


def get_logger(
    name: str = "knowledge_pipeline",
    log_level: str = None,
    log_file: Path = None
) -> StructuredLogger:
    """
    Get or create a structured logger.

    Args:
        name: Logger name
        log_level: Log level (uses env var LOG_LEVEL if not specified)
        log_file: Log file path (uses env var LOG_FILE if not specified)

    Returns:
        StructuredLogger instance
    """
    # Get from cache if exists
    if name in _loggers:
        return _loggers[name]

    # Get from environment if not specified
    if log_level is None:
        log_level = os.getenv("LOG_LEVEL", "INFO")

    if log_file is None:
        log_file_str = os.getenv("LOG_FILE")
        if log_file_str:
            log_file = Path(log_file_str)

    # Create new logger
    logger = StructuredLogger(
        name=name,
        log_level=log_level,
        log_file=log_file,
        console_output=True
    )

    _loggers[name] = logger
    return logger


# Convenience functions for application-specific loggers

def get_api_logger() -> StructuredLogger:
    """Get logger for API module."""
    log_dir = Path("data/logs")
    log_dir.mkdir(parents=True, exist_ok=True)
    return get_logger("api", log_file=log_dir / "api.log")


def get_pipeline_logger() -> StructuredLogger:
    """Get logger for pipeline module."""
    log_dir = Path("data/logs")
    log_dir.mkdir(parents=True, exist_ok=True)
    return get_logger("pipeline", log_file=log_dir / "pipeline.log")


def get_ui_logger() -> StructuredLogger:
    """Get logger for UI module."""
    log_dir = Path("data/logs")
    log_dir.mkdir(parents=True, exist_ok=True)
    return get_logger("ui", log_file=log_dir / "ui.log")


# Example usage and testing
if __name__ == "__main__":
    # Test the logger
    logger = get_logger("test_logger", log_level="DEBUG")

    logger.debug("This is a debug message", user_id=123, action="test")
    logger.info("Application started", version="1.0.0", environment="development")
    logger.warning("Low memory", available_mb=512, threshold_mb=1024)
    logger.error("Failed to connect to database", host="localhost", port=5432, retry_count=3)

    try:
        1 / 0
    except Exception:
        logger.exception("Division by zero error", operation="divide", numerator=1, denominator=0)

    print("\nLog examples above should be in JSON format")
