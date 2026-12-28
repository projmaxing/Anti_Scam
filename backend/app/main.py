from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.orm import Session

from .config import settings
from .database import Base, SessionLocal, engine, get_db
from .routers import auth, datasets, listings, models
from .seed import ensure_admin, seed_sample_dataset

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("trustlens")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        admin = ensure_admin(db)
        if settings.seed_sample_data:
            seed_sample_dataset(db, admin)
    yield


app = FastAPI(
    title="TrustLens API",
    description="E-commerce content authenticity and fraud-risk detection. Every score comes from a local model or a documented rule.",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url=None,
    openapi_url="/api/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(datasets.router)
app.include_router(listings.router)
app.include_router(models.router)


@app.get("/api/health", tags=["system"])
def health(db: Session = Depends(get_db)) -> dict:
    db.execute(text("SELECT 1"))
    return {"status": "ok", "service": "trustlens-api", "version": "1.0.0", "database": "ok"}


settings.storage_dir.mkdir(parents=True, exist_ok=True)
app.mount("/media", StaticFiles(directory=str(settings.storage_dir)), name="media")

FRONTEND_DIST: Path = settings.frontend_dist
if (FRONTEND_DIST / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST / "assets")), name="frontend-assets")


@app.get("/{full_path:path}", include_in_schema=False)
def serve_frontend(full_path: str):
    if full_path.startswith("api/") or full_path == "api" or full_path.startswith("media/"):
        raise HTTPException(status_code=404, detail="Not found.")
    index = FRONTEND_DIST / "index.html"
    if index.is_file():
        candidate = (FRONTEND_DIST / full_path).resolve()
        try:
            candidate.relative_to(FRONTEND_DIST.resolve())
            if full_path and candidate.is_file():
                return FileResponse(candidate)
        except ValueError:
            pass
        return FileResponse(index)
    return JSONResponse(
        {
            "name": "TrustLens API",
            "message": "The frontend has not been built yet. Run `npm install && npm run build` in frontend/, or use the Vite dev server on port 5173.",
            "docs": "/api/docs",
            "health": "/api/health",
        }
    )
