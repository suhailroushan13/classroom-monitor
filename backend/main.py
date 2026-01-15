"""FastAPI application entry point for Classroom Engagement Monitoring System."""

import asyncio
from contextlib import asynccontextmanager
from typing import Optional
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from database import init_db
from api.routes import router as api_router
from api.websocket import router as ws_router
from processing.video_pipeline import VideoPipeline


# Global video pipeline instance
video_pipeline: Optional[VideoPipeline] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager for startup and shutdown."""
    global video_pipeline
    
    # Startup
    print(f"Starting {settings.app_name}...")
    
    # Initialize database
    await init_db()
    print("Database initialized.")
    
    # Initialize video pipeline
    video_pipeline = VideoPipeline()
    app.state.video_pipeline = video_pipeline
    
    # Start video processing in background
    processing_task = asyncio.create_task(video_pipeline.start())
    print("Video pipeline started.")
    
    yield
    
    # Shutdown
    print("Shutting down...")
    if video_pipeline:
        await video_pipeline.stop()
    processing_task.cancel()
    try:
        await processing_task
    except asyncio.CancelledError:
        pass
    print("Shutdown complete.")


# Create FastAPI application
app = FastAPI(
    title=settings.app_name,
    description="Real-time AI-powered classroom engagement monitoring system",
    version="1.0.0",
    lifespan=lifespan,
)

# Configure CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(api_router, prefix="/api")
app.include_router(ws_router)


@app.get("/")
async def root():
    """Root endpoint for health check."""
    return {
        "status": "running",
        "app": settings.app_name,
        "version": "1.0.0"
    }


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    pipeline_status = "running" if video_pipeline and video_pipeline.is_running else "stopped"
    return {
        "status": "healthy",
        "pipeline": pipeline_status
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.debug
    )
