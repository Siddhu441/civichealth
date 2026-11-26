"""FastAPI application entry point:  uvicorn app.main:app --reload"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.api import api_router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import SessionLocal
from app.scheduler.jobs import start_scheduler, stop_scheduler
from app.services.ingestion_service import recover_interrupted_jobs

settings = get_settings()
configure_logging(settings.log_level, secrets=[settings.data_gov_in_api_key, settings.secret_key])
logger = logging.getLogger("civichealth")


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Startup never creates, drops or truncates tables - schema changes go through Alembic migrations.
    try:
        with SessionLocal() as db:
            n = recover_interrupted_jobs(db, settings)
            if n:
                logger.warning("Marked %s interrupted ingestion job(s)", n)
    except Exception:
        logger.exception("Could not check for interrupted jobs (is the database migrated?)")
    if settings.environment != "test":
        start_scheduler()
    yield
    stop_scheduler()


app = FastAPI(
    title="CivicHealth API",
    version="1.0.0",
    description="Tracking government healthcare funds to public health impact, using official data from "
                "data.gov.in. Alerts are data signals for verification, not findings of wrongdoing.",
    lifespan=lifespan,
    openapi_url=f"{settings.api_v1_prefix}/openapi.json",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,  # bearer tokens, no cookies
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
    expose_headers=["Content-Disposition"],
)


@app.exception_handler(RequestValidationError)
async def validation_handler(_: Request, exc: RequestValidationError):
    errors = [{"field": ".".join(str(p) for p in e.get("loc", [])[1:]), "message": e.get("msg")} for e in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": "Invalid request", "errors": errors})


@app.exception_handler(Exception)
async def unhandled_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


app.include_router(api_router, prefix=settings.api_v1_prefix)


@app.get("/", include_in_schema=False)
def root():
    return {"name": "CivicHealth API", "docs": "/docs", "api": settings.api_v1_prefix}
