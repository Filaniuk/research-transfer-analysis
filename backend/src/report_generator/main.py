import logging.config

from fastapi import FastAPI

from report_generator import config
from report_generator.context.router import router as context_router

logging.config.dictConfig(
    {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {"default": {"format": "%(asctime)s %(levelname)s %(name)s: %(message)s"}},
        "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "default"}},
        "loggers": {"report_generator": {"handlers": ["console"], "level": config.LOG_LEVEL, "propagate": False}},
    }
)

app = FastAPI(title="Report Generator")
app.include_router(context_router)
