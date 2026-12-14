import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.auth.router import router as auth_router
from app.config import get_settings
from app.routers.board import router as board_router
from app.services.embeddings import embedding_service


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if os.getenv("IDEABOARD_SKIP_MODEL_LOAD") != "1":
        await embedding_service.ensure_loaded()
    yield


settings = get_settings()

app = FastAPI(title="Ideaboard API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(board_router)


@app.get("/api/health")
async def health() -> dict:
    return {"status": "ok"}
