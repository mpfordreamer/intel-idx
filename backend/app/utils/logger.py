import logging
import sys
from typing import Any

try:
    import structlog
    HAS_STRUCTLOG = True
except ImportError:
    HAS_STRUCTLOG = False


class _StandardLoggerAdapter:
    """Fallback adapter providing structlog-like API using standard Python logging."""
    def __init__(self, logger: logging.Logger):
        self._logger = logger

    def info(self, msg, *args, **kwargs):
        extra_str = " ".join(f"{k}={v}" for k, v in kwargs.items()) if kwargs else ""
        self._logger.info(f"{msg} {extra_str}".strip())

    def debug(self, msg, *args, **kwargs):
        extra_str = " ".join(f"{k}={v}" for k, v in kwargs.items()) if kwargs else ""
        self._logger.debug(f"{msg} {extra_str}".strip())

    def warning(self, msg, *args, **kwargs):
        extra_str = " ".join(f"{k}={v}" for k, v in kwargs.items()) if kwargs else ""
        self._logger.warning(f"{msg} {extra_str}".strip())

    def error(self, msg, *args, **kwargs):
        extra_str = " ".join(f"{k}={v}" for k, v in kwargs.items()) if kwargs else ""
        self._logger.error(f"{msg} {extra_str}".strip())

    def exception(self, msg, *args, **kwargs):
        extra_str = " ".join(f"{k}={v}" for k, v in kwargs.items()) if kwargs else ""
        self._logger.exception(f"{msg} {extra_str}".strip())


def setup_logger(debug: bool = True) -> None:
    """
    Configures structlog for JSON structured logging in production and colored console in debug mode.
    Ensures timestamp, trace_id, and level appear uniformly across services.
    """
    if HAS_STRUCTLOG:
        shared_processors: list[Any] = [
            structlog.contextvars.merge_contextvars,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
        ]

        if debug:
            processors = shared_processors + [
                structlog.dev.ConsoleRenderer(colors=True)
            ]
        else:
            processors = shared_processors + [
                structlog.processors.JSONRenderer()
            ]

        structlog.configure(
            processors=processors,
            logger_factory=structlog.stdlib.LoggerFactory(),
            wrapper_class=structlog.stdlib.BoundLogger,
            cache_logger_on_first_use=True,
        )

    logging.basicConfig(
        format="%(name)s - %(message)s",
        stream=sys.stdout,
        level=logging.INFO,
        force=True
    )

    if debug:
        # Enable DEBUG explicitly for our internal application loggers
        logging.getLogger("scraper").setLevel(logging.DEBUG)
        logging.getLogger("agents").setLevel(logging.DEBUG)
        logging.getLogger("app").setLevel(logging.DEBUG)
        logging.getLogger("idx_intel").setLevel(logging.DEBUG)

    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)


def get_logger(name: str = "idx_intel"):
    """
    Returns a structlog logger bound with the specified name, or fallback adapter.
    """
    if HAS_STRUCTLOG:
        return structlog.get_logger(name)
    return _StandardLoggerAdapter(logging.getLogger(name))


setup_logging = setup_logger
