"""Structured JSON logging for the To-Do API.

Every log line is one JSON object so that Loki (via Grafana Alloy) can
parse it and let us filter by fields such as `level` or `status`.
"""
import json
import logging
import os
import sys
from datetime import datetime, timezone

STUDENT = os.getenv("STUDENT", "Faisal Ghaleb (20222022686) & Abdulrahman Alodaini (20232022002)")
SERVICE_NAME = os.getenv("SERVICE_NAME", "todo-api")

# Extra keys we allow to be passed with `logger.info(..., extra={...})`
_EXTRA_FIELDS = ("method", "path", "status", "duration_ms", "todo_id", "client_ip", "error")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname.lower(),
            "logger": record.name,
            "message": record.getMessage(),
            "service": SERVICE_NAME,
            "student": STUDENT,
        }
        for key in _EXTRA_FIELDS:
            if hasattr(record, key):
                entry[key] = getattr(record, key)
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry)


def setup_logging() -> logging.Logger:
    """Log to stdout always, and also to a file when LOG_FILE is set.

    The file is shared with Grafana Alloy through a Docker volume,
    and Alloy ships every new line to Loki.
    """
    logger = logging.getLogger(SERVICE_NAME)
    if logger.handlers:  # already configured (e.g. in tests)
        return logger

    logger.setLevel(os.getenv("LOG_LEVEL", "INFO").upper())
    formatter = JsonFormatter()

    stdout_handler = logging.StreamHandler(sys.stdout)
    stdout_handler.setFormatter(formatter)
    logger.addHandler(stdout_handler)

    log_file = os.getenv("LOG_FILE")
    if log_file:
        os.makedirs(os.path.dirname(log_file), exist_ok=True)
        file_handler = logging.FileHandler(log_file)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    logger.propagate = False
    return logger
