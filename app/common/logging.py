import logging
import sys

import structlog


LOGGER_NAME = "reservation_middleware"


def _configure_stdlib_logging() -> None:
    """Basic configuration of standard logging."""
    logging.basicConfig(
        format="%(message)s",   # only message is logged to output exactly what structlog passes to it
        stream=sys.stdout,
        level=logging.INFO,
    )


def _configure_structlog() -> structlog.stdlib.BoundLogger:
    """Configures structlog and returns a singleton logger."""
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.add_log_level, # Can be called "stack_info=True" to add call stack info
            structlog.processors.StackInfoRenderer(),   # If exception is raised, it will be added to the log
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),    # JSON output
        ],
        # creates loggers based on the standard logging.Logger with our configuration of stdlib-logging
        logger_factory=structlog.stdlib.LoggerFactory(),
        # filters debug and lower logs - only info and higher logs will be logged
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
        # caches the logger instance, but we anyway use get_logger() only once, so can be omitted
        cache_logger_on_first_use=True,
    )

    return structlog.get_logger(LOGGER_NAME)


def _build_logger() -> structlog.stdlib.BoundLogger:
    _configure_stdlib_logging()
    return _configure_structlog()


logger = _build_logger()
