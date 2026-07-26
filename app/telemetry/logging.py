"""
Structured logging configuration.

JSON output in production (so log aggregators can parse fields directly)
and a human-readable console renderer in local/debug mode — same
structured event data either way, just different rendering. Every log
line gets the request's correlation ID attached automatically via a custom
processor, so grep'ing logs by correlation_id ties every line from one
request together without callers having to pass it explicitly.
"""

import logging
import sys

import structlog
from structlog.types import EventDict, Processor

from app.config.settings import Settings
from app.middleware.correlation_id import get_correlation_id


def _add_correlation_id(logger: object, method_name: str, event_dict: EventDict) -> EventDict:
    correlation_id = get_correlation_id()
    if correlation_id is not None:
        event_dict["correlation_id"] = correlation_id
    return event_dict


def configure_logging(settings: Settings) -> None:
    shared_processors: list[Processor] = [
        structlog.contextvars.merge_contextvars,
        _add_correlation_id,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
    ]

    renderer: Processor = (
        structlog.dev.ConsoleRenderer() if settings.debug else structlog.processors.JSONRenderer()
    )

    structlog.configure(
        processors=[*shared_processors, structlog.processors.format_exc_info, renderer],
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
        logger_factory=structlog.PrintLoggerFactory(file=sys.stdout),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str) -> structlog.typing.FilteringBoundLogger:
    return structlog.get_logger(name)
