
from fastapi import FastAPI

from app.core.config import settings

app = FastAPI(
    title=settings.APP_NAME,
    description="AI-powered dental clinic receptionist and appointment management system",
    version=settings.APP_VERSION,
)


@app.get("/")
async def root():
    return {
        "application": settings.APP_NAME,
        "status": "running",
        "version": settings.APP_VERSION,
    }


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "clinicflow-backend",
        "environment": settings.ENVIRONMENT,
    }
