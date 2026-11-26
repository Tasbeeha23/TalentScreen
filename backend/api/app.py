"""FastAPI application factory and process-level app."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend import config
from backend.api.routes import router


def create_app() -> FastAPI:
    """Build the API without requiring live Gemini credentials at startup."""
    application = FastAPI(title="AI Resume Screener API", version="1.0.0")
    application.add_middleware(
        CORSMiddleware,
        allow_origins=config.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type"],
    )
    application.include_router(router)
    return application


app = create_app()
