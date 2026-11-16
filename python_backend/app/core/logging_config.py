"""Central logging configuration for FastAPI and Celery processes."""

from __future__ import annotations

import logging.config


def configure_logging() -> None:
    """Configure consistent console logging for all application modules."""
    logging.config.dictConfig(
        {
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": {
                "standard": {
                    "format": "%(asctime)s %(levelname)s %(name)s %(message)s",
                    "datefmt": "%Y-%m-%d %H:%M:%S",
                }
            },
            "handlers": {
                "console": {
                    "class": "logging.StreamHandler",
                    "level": "INFO",
                    "formatter": "standard",
                    "stream": "ext://sys.stderr",
                }
            },
            "root": {
                "level": "INFO",
                "handlers": ["console"],
            },
            "loggers": {
                "app": {
                    "level": "INFO",
                    "handlers": [],
                    "propagate": True,
                },
                "uvicorn": {
                    "level": "INFO",
                    "handlers": [],
                    "propagate": True,
                },
                "uvicorn.error": {
                    "level": "INFO",
                    "handlers": [],
                    "propagate": True,
                },
                # HTTP request details are emitted once by app.http_timing.
                # Disable Uvicorn's duplicate access line to keep the console readable.
                "uvicorn.access": {
                    "level": "WARNING",
                    "handlers": [],
                    "propagate": False,
                    "disabled": True,
                },
                "celery": {
                    "level": "INFO",
                    "handlers": [],
                    "propagate": True,
                },
            },
        }
    )