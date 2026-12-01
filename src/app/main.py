import mimetypes
import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Ensure 'src' is in sys.path
project_dir = Path(__file__).resolve().parents[2]
src_dir = str(project_dir / "src")
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

# Load Render's secret file or the local environment before importing settings.
load_dotenv("/etc/secrets/sanchari.env")
load_dotenv(project_dir / ".env")

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from app.api.routes import local_router, router as api_router
from app.config import settings
import uvicorn

app = FastAPI(
    title="Sanchari – AI Travel Booking Assistant API",
    description="Sanchari backend for n8n chat replies, travel search catalogs, and payments.",
    version="1.0.0"
)

app.include_router(api_router, prefix="/api")
if not os.getenv("RENDER"):
    app.include_router(local_router, prefix="/api")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

@app.get("/health")
def health_check():
    return {"status": "healthy", "conversation": "n8n" if settings.N8N_WEBHOOK_URL else "unconfigured"}

frontend_dir = os.getenv("FRONTEND_DIST_DIR")
if frontend_dir:
    mimetypes.add_type("image/webp", ".webp")
    mimetypes.add_type("font/woff2", ".woff2")
    app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")

if __name__ == "__main__":
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True, app_dir=src_dir)
