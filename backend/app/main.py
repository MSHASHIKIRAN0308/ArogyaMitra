from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.chat import router as chat_router
from app.api.documents import router as documents_router
from app.api.health import router as health_router
from app.api.medicines import router as medicines_router
from app.api.memory import router as memory_router
from app.core.config import get_settings

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="ArogyaMitra – AI-Powered Healthcare Companion Backend API",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router)
app.include_router(chat_router)
app.include_router(documents_router)
app.include_router(medicines_router)
app.include_router(memory_router)


@app.get("/", tags=["Root"])
def root() -> dict:
    """Root endpoint providing basic service identity."""
    return {
        "name": "ArogyaMitra",
        "tagline": "Your Intelligent Health Companion.",
        "status": "running",
        "docs": "/docs",
    }
