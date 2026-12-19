import logging.config
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from report_generator import config
from report_generator.context import service as contexts
from report_generator.context.router import router as context_router
from report_generator.report import service as reports
from report_generator.report.router import router as report_router

logging.config.dictConfig(
    {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {"default": {"format": "%(asctime)s %(levelname)s %(name)s: %(message)s"}},
        "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "default"}},
        "loggers": {"report_generator": {"handlers": ["console"], "level": config.LOG_LEVEL, "propagate": False}},
    }
)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    contexts.fail_interrupted()
    reports.fail_interrupted()
    yield


app = FastAPI(title="Research Transfer Analysis", lifespan=lifespan)
app.include_router(context_router)
app.include_router(report_router)
