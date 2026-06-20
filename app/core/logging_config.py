import logging
import logging.config

from core.config import settings


def setup_logging() -> None:
    """
    Инициализирует логирование приложения.
    Вызывается один раз при старте в lifespan.
    """
    config = {
        "version": 1,
        "disable_existing_loggers": False,  # uvicorn/sqlalchemy логгеры не отключены
        "formatters": {
            "default": {
                "format": settings.logging.format,
                "datefmt": settings.logging.datefmt,
            },
        },
        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "formatter": "default",
                "stream": "ext://sys.stdout",
            },
        },
        "loggers": {
            # Приложение - уровень настроек
            "": {  # root logger
                "handlers": ["console"],
                "level": settings.logging.level,
                "propagate": False,
            },
            # Снижение шума от сторонних библиотек
            # "uvicorn": {
            #     "handlers": ["console"],
            #     "level": "INFO",
            #     "propagate": False,
            # },
            "uvicorn.access": {
                "handlers": ["console"],
                "level": "WARNING",  # access-логи uvicorn — только ошибки
                "propagate": False,
            },
            "sqlalchemy.engine": {
                "handlers": ["console"],
                "level": "WARNING",  # SQL-запросы только если db.echo=True
                "propagate": False,
            },
            "aiogram": {
                "handlers": ["console"],
                "level": "WARNING",
                "propagate": False,
            },
        },
    }
    logging.config.dictConfig(config)
