"""Lunance Financial AI v2 — FastAPI Application Entrypoint."""

from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from typing import Any, Dict

os.environ.setdefault("TORCHINDUCTOR_CACHE_DIR", "D:/tmp/torchinductor")
os.environ.setdefault("HF_HOME", "D:/tmp/hf-cache")

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .core.config import get_settings
from .core.database import db_manager
from .core.timezone import now_wib
from .ml.indobert_engine import get_indobert_engine
from .routers import auth, chat, finance, predictions

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("lunance.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    logger.info("Starting %s v%s...", settings.APP_NAME, settings.APP_VERSION)
    db_manager.connect()

    # Warm up Singleton IndoBERT v2 NLU Engine once at startup
    engine = get_indobert_engine()
    engine.load()
    logger.info("IndoBERT v2 Engine ready on device=%s", engine.device)
    yield
    db_manager.close()
    logger.info("Lunance backend shut down cleanly.")


settings = get_settings()
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "Asisten Manajemen Keuangan Lokal berbasis Fine-Tuned IndoBERT "
        "(indobenchmark/indobert-base-p1), MongoDB, dan statsmodels/scikit-learn — 100% tanpa API eksternal."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(finance.router)
app.include_router(chat.router)
app.include_router(predictions.router)


@app.get("/")
def root() -> Dict[str, Any]:
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "ai_engine": "indobenchmark/indobert-base-p1 (fine-tuned v2, 100% local)",
        "docs": "/docs",
    }


@app.get("/health")
def health() -> Dict[str, Any]:
    engine = get_indobert_engine()
    return {
        "status": "ok",
        "version": settings.APP_VERSION,
        "timestamp": now_wib().isoformat(),
        "mongodb_connected": db_manager.is_connected(),
        "indobert_loaded": engine.is_loaded,
        "indobert_device": str(engine.device),
        "indobert_base_model": settings.INDOBERT_BASE_MODEL,
        "external_api": False,
    }
