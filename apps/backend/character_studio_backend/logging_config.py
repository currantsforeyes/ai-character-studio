"""Structured, local-only logging for the backend and isolated worker."""

from __future__ import annotations

import json
import logging
import os
import sys
from datetime import datetime, timezone
from typing import Any


class JsonLogFormatter(logging.Formatter):
    """Emit one JSON object per log line for easy local inspection."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname.lower(),
            "logger": record.name,
            "event": getattr(record, "event_name", record.getMessage()),
        }
        fields = getattr(record, "event_fields", None)
        if isinstance(fields, dict):
            payload.update(fields)
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str, separators=(",", ":"))


def configure_logging() -> logging.Logger:
    """Configure the Character Studio logger once and return its root logger."""

    logger = logging.getLogger("character_studio")
    if getattr(logger, "_character_studio_configured", False):
        return logger

    level_name = os.environ.get("CHARACTER_STUDIO_LOG_LEVEL", "INFO").upper()
    level = getattr(logging, level_name, logging.INFO)
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(JsonLogFormatter())
    logger.addHandler(handler)
    logger.setLevel(level)
    logger.propagate = False
    logger._character_studio_configured = True  # type: ignore[attr-defined]
    return logger


def get_logger(component: str) -> logging.Logger:
    configure_logging()
    return logging.getLogger(f"character_studio.{component}")


def log_event(logger: logging.Logger, level: int, event_name: str, **fields: Any) -> None:
    """Write a structured event without placing prompts or local paths in fields by default."""

    logger.log(level, event_name, extra={"event_name": event_name, "event_fields": fields})