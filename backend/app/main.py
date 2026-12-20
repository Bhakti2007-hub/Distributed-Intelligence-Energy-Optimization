"""ORBIT FastAPI application entrypoint."""

from __future__ import annotations

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import router as api_router
from app.config import settings
from app.core.exceptions import OrbitError
from app.core.logging_config import logger
from app.database.seed import seed_initial_data
from app.database.session import SessionLocal, init_db
from app.schemas.domain import MLTrainRequest
from app.services.machine_learning.pipeline import get_active_model_status, train_and_persist_model


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize schema, seed demo cluster/workloads, and train baseline ML model if absent."""
    logger.info("Initializing ORBIT database and initial state...")
    init_db()
    with SessionLocal() as db:
        seed_initial_data(db)
        if not get_active_model_status(db).trained:
            logger.info("No active ML scheduler model found; training initial Random Forest model...")
            try:
                train_and_persist_model(
                    db,
                    MLTrainRequest(
                        num_samples=1600,
                        test_size=0.2,
                        random_seed=settings.default_seed,
                        algorithm="random_forest",
                        regenerate_dataset=True,
                    ),
                )
            except Exception as exc:
                logger.warning("Initial ML training skipped due to error: %s", exc)
    logger.info("ORBIT backend ready.")
    yield
    logger.info("ORBIT backend shutting down.")


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Backend API for ORBIT — a research-oriented distributed workload scheduling, "
        "simulation, ML execution-time prediction, and transparent energy estimation platform."
    ),
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(OrbitError)
async def orbit_exception_handler(_request: Request, exc: OrbitError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": exc.code, "message": exc.message}},
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled server exception: %s", exc)
    return JSONResponse(
        status_code=500,
        content={"error": {"code": "internal_error", "message": "An unexpected internal server error occurred."}},
    )


app.include_router(api_router)


@app.get("/", tags=["System"])
def root() -> dict[str, str]:
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
        "health": "/api/health",
    }
