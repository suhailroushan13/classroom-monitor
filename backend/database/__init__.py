"""Database models and operations."""

from .models import Base, Session, Student, EngagementSnapshot, ClassroomMetrics
from .crud import (
    init_db,
    get_db,
    create_session,
    end_session,
    get_session,
    get_all_sessions,
    get_active_session,
    save_engagement_snapshot,
    save_engagement_snapshots_batch,
    save_classroom_metrics,
    get_session_timeline,
    get_session_stats,
)

__all__ = [
    "Base",
    "Session",
    "Student",
    "EngagementSnapshot",
    "ClassroomMetrics",
    "init_db",
    "get_db",
    "create_session",
    "end_session",
    "get_session",
    "get_all_sessions",
    "get_active_session",
    "save_engagement_snapshot",
    "save_engagement_snapshots_batch",
    "save_classroom_metrics",
    "get_session_timeline",
    "get_session_stats",
]
