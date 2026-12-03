"""Centralised logging configuration.

Logs go to stdout (12-factor style). A rotating file handler is added only
when ``LOG_FILE`` is configured. Request IDs are injected by a contextvar
filter so every line from a request can be correlated.
"""

from __future__ import annotations

import json
import logging
import logging.handlers
import sys
from contextvars import ContextVar
from pathlib import Path

from app.config import Settings

request_id_var: ContextVar[str] = ContextVar("request_id", default="-")

_TEXT_FORMAT = "%(asctime)s %(levelname)-8s %(name)s [%(request_id)s] %(message)s"


class RequestIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_var.get()
        return True


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "time": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": getattr(record, "request_id", "-"),
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def _build_handler(settings: Settings, stream: bool) -> logging.Handler:
    if stream:
        handler: logging.Handler = logging.StreamHandler(sys.stdout)
    else:
        assert settings.log_file is not None
        path: Path = settings.log_file
        path.parent.mkdir(parents=True, exist_ok=True)
        handler = logging.handlers.RotatingFileHandler(
            path,
            maxBytes=5 * 1024 * 1024,
            backupCount=3,
            encoding="utf-8",
        )

    handler.setFormatter(
        JsonFormatter() if settings.log_json else logging.Formatter(_TEXT_FORMAT)
    )
    handler.addFilter(RequestIdFilter())
    return handler


def configure_logging(settings: Settings) -> None:
    """Configure the root logger once, replacing any existing handlers."""
    root = logging.getLogger()
    root.handlers.clear()

    handlers = [_build_handler(settings, stream=True)]
    if settings.log_file is not None:
        handlers.append(_build_handler(settings, stream=False))

    for handler in handlers:
        root.addHandler(handler)

    root.setLevel(settings.log_level)

    # Third-party libraries are noisy at INFO.
    for name in ("httpx", "httpcore", "chromadb", "urllib3"):
        logging.getLogger(name).setLevel(logging.WARNING)
