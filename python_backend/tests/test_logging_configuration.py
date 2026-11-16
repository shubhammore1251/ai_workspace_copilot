import logging

from app.core.logging_config import configure_logging


def test_configure_logging_enables_info_for_app_loggers():
    configure_logging()
    logger = logging.getLogger("app.test.logging")
    assert logger.isEnabledFor(logging.INFO)
    assert logging.getLogger().level <= logging.INFO


def test_configure_logging_is_safe_to_call_more_than_once():
    configure_logging()
    first_handlers = tuple(logging.getLogger().handlers)
    configure_logging()
    second_handlers = tuple(logging.getLogger().handlers)
    assert len(second_handlers) == len(first_handlers)
    assert logging.getLogger("app.test.logging").isEnabledFor(logging.INFO)
