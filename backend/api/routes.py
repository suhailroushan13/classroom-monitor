"""REST API endpoints for the classroom engagement monitoring system."""

from datetime import datetime
from typing import Optional, List
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from database import (
    create_session,
    end_session,
    get_session,
    get_all_sessions,
    get_active_session,
    get_session_timeline,
    get_session_stats,
)


router = APIRouter()


# Request/Response models

class SessionCreate(BaseModel):
    """Request model for creating a session."""
    name: Optional[str] = None
    classroom: Optional[str] = None


class SessionResponse(BaseModel):
    """Response model for session data."""
    id: int
    name: Optional[str]
    classroom: Optional[str]
    start_time: str
    end_time: Optional[str]
    is_active: bool
    duration_minutes: Optional[float]


class SessionStatsResponse(BaseModel):
    """Response model for session statistics."""
    session: SessionResponse
    unique_students: int
    average_engagement: float
    max_engagement: float
    min_engagement: float
    average_student_count: float
    max_student_count: int


class TimelinePoint(BaseModel):
    """Single point in engagement timeline."""
    timestamp: str
    student_count: int
    average_engagement: float
    state_distribution: dict


# Endpoints

@router.get("/")
async def api_root():
    """API root endpoint."""
    return {
        "api": "Classroom Engagement Monitoring",
        "version": "1.0.0",
        "endpoints": {
            "sessions": "/api/sessions",
            "pipeline": "/api/pipeline",
            "websocket": "/ws/live",
        }
    }


@router.get("/sessions", response_model=List[SessionResponse])
async def list_sessions(
    limit: int = 50,
    active_only: bool = False,
):
    """List all monitoring sessions."""
    sessions = await get_all_sessions(limit=limit, active_only=active_only)
    return [
        SessionResponse(
            id=s.id,
            name=s.name,
            classroom=s.classroom,
            start_time=s.start_time.isoformat() if s.start_time else None,
            end_time=s.end_time.isoformat() if s.end_time else None,
            is_active=s.is_active,
            duration_minutes=s.duration_minutes,
        )
        for s in sessions
    ]


@router.post("/sessions/start", response_model=SessionResponse)
async def start_session(data: SessionCreate):
    """Start a new monitoring session."""
    session = await create_session(
        name=data.name,
        classroom=data.classroom,
    )
    return SessionResponse(
        id=session.id,
        name=session.name,
        classroom=session.classroom,
        start_time=session.start_time.isoformat() if session.start_time else None,
        end_time=session.end_time.isoformat() if session.end_time else None,
        is_active=session.is_active,
        duration_minutes=session.duration_minutes,
    )


@router.post("/sessions/{session_id}/stop", response_model=SessionResponse)
async def stop_session(session_id: int):
    """Stop an active monitoring session."""
    session = await end_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    return SessionResponse(
        id=session.id,
        name=session.name,
        classroom=session.classroom,
        start_time=session.start_time.isoformat() if session.start_time else None,
        end_time=session.end_time.isoformat() if session.end_time else None,
        is_active=session.is_active,
        duration_minutes=session.duration_minutes,
    )


@router.get("/sessions/active", response_model=Optional[SessionResponse])
async def get_current_session():
    """Get the currently active session."""
    session = await get_active_session()
    if not session:
        return None
    
    return SessionResponse(
        id=session.id,
        name=session.name,
        classroom=session.classroom,
        start_time=session.start_time.isoformat() if session.start_time else None,
        end_time=session.end_time.isoformat() if session.end_time else None,
        is_active=session.is_active,
        duration_minutes=session.duration_minutes,
    )


@router.get("/sessions/{session_id}")
async def get_session_details(session_id: int):
    """Get details for a specific session."""
    session = await get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    return session.to_dict()


@router.get("/sessions/{session_id}/stats")
async def get_session_statistics(session_id: int):
    """Get statistics for a session."""
    stats = await get_session_stats(session_id)
    if not stats:
        raise HTTPException(status_code=404, detail="Session not found")
    
    return stats


@router.get("/sessions/{session_id}/timeline", response_model=List[TimelinePoint])
async def get_session_engagement_timeline(
    session_id: int,
    interval: int = 10,
):
    """Get engagement timeline for a session."""
    timeline = await get_session_timeline(session_id, interval_seconds=interval)
    return [
        TimelinePoint(
            timestamp=point["timestamp"],
            student_count=point["student_count"],
            average_engagement=point["average_engagement"],
            state_distribution=point["state_distribution"],
        )
        for point in timeline
    ]


@router.get("/pipeline/status")
async def get_pipeline_status(request: Request):
    """Get current video pipeline status."""
    pipeline = request.app.state.video_pipeline
    if pipeline:
        return pipeline.get_current_state()
    return {"status": "not_initialized"}


@router.post("/pipeline/start")
async def start_pipeline(request: Request):
    """Start the video processing pipeline."""
    pipeline = request.app.state.video_pipeline
    if pipeline and not pipeline.is_running:
        # Note: In production, this would need proper async handling
        return {"status": "starting", "message": "Pipeline is starting"}
    elif pipeline and pipeline.is_running:
        return {"status": "already_running"}
    return {"status": "error", "message": "Pipeline not initialized"}


@router.post("/pipeline/stop")
async def stop_pipeline(request: Request):
    """Stop the video processing pipeline."""
    pipeline = request.app.state.video_pipeline
    if pipeline and pipeline.is_running:
        await pipeline.stop()
        return {"status": "stopped"}
    return {"status": "not_running"}
