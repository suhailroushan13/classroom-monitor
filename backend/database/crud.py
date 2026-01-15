"""Database CRUD operations for engagement data."""

from datetime import datetime
from typing import List, Optional, AsyncGenerator
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import selectinload

from config import settings
from .models import Base, Session, Student, EngagementSnapshot, ClassroomMetrics
from processing.engagement import StudentEngagement, ClassroomEngagement


# Create async engine and session factory
engine = create_async_engine(
    settings.database_url,
    echo=settings.debug,
)

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def init_db():
    """Initialize database tables."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Get database session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


# Session operations

async def create_session(
    name: Optional[str] = None,
    classroom: Optional[str] = None,
) -> Session:
    """Create a new monitoring session."""
    async with AsyncSessionLocal() as db:
        session = Session(
            name=name or f"Session {datetime.now().strftime('%Y-%m-%d %H:%M')}",
            classroom=classroom,
            start_time=datetime.utcnow(),
            is_active=True,
        )
        db.add(session)
        await db.commit()
        await db.refresh(session)
        return session


async def end_session(session_id: int) -> Optional[Session]:
    """End an active session."""
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Session).where(Session.id == session_id)
        )
        session = result.scalar_one_or_none()
        
        if session:
            session.end_time = datetime.utcnow()
            session.is_active = False
            await db.commit()
            await db.refresh(session)
        
        return session


async def get_session(session_id: int) -> Optional[Session]:
    """Get a session by ID."""
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Session).where(Session.id == session_id)
        )
        return result.scalar_one_or_none()


async def get_all_sessions(
    limit: int = 50,
    active_only: bool = False,
) -> List[Session]:
    """Get all sessions."""
    async with AsyncSessionLocal() as db:
        query = select(Session).order_by(Session.start_time.desc()).limit(limit)
        
        if active_only:
            query = query.where(Session.is_active == True)
        
        result = await db.execute(query)
        return list(result.scalars().all())


async def get_active_session() -> Optional[Session]:
    """Get the currently active session."""
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Session)
            .where(Session.is_active == True)
            .order_by(Session.start_time.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()


# Student operations

async def get_or_create_student(
    session_id: int,
    track_id: int,
) -> Student:
    """Get or create a student record."""
    async with AsyncSessionLocal() as db:
        # Try to find existing student
        result = await db.execute(
            select(Student)
            .where(Student.session_id == session_id)
            .where(Student.track_id == track_id)
        )
        student = result.scalar_one_or_none()
        
        if student:
            # Update last seen
            student.last_seen = datetime.utcnow()
            await db.commit()
            return student
        
        # Create new student
        student = Student(
            session_id=session_id,
            track_id=track_id,
            first_seen=datetime.utcnow(),
            last_seen=datetime.utcnow(),
        )
        db.add(student)
        await db.commit()
        await db.refresh(student)
        return student


# Engagement snapshot operations

async def save_engagement_snapshot(
    session_id: int,
    engagement: StudentEngagement,
) -> EngagementSnapshot:
    """Save an engagement snapshot."""
    async with AsyncSessionLocal() as db:
        # Get or create student
        student = await get_or_create_student(session_id, engagement.track_id)
        
        snapshot = EngagementSnapshot(
            session_id=session_id,
            student_id=student.id,
            track_id=engagement.track_id,
            timestamp=engagement.timestamp,
            engagement_score=engagement.engagement_score,
            state=engagement.state.value,
            pose_score=engagement.pose_score,
            expression_score=engagement.expression_score,
            phone_detected=engagement.phone_detected,
            bbox=list(engagement.bbox) if engagement.bbox else None,
            head_pose={
                "pitch": engagement.head_pose.pitch,
                "yaw": engagement.head_pose.yaw,
                "roll": engagement.head_pose.roll,
            } if engagement.head_pose else None,
            expression=engagement.expression,
            expression_confidence=engagement.expression_confidence,
        )
        
        db.add(snapshot)
        await db.commit()
        return snapshot


async def save_engagement_snapshots_batch(
    session_id: int,
    engagements: List[StudentEngagement],
) -> List[EngagementSnapshot]:
    """Save multiple engagement snapshots in a batch."""
    if not engagements:
        return []
    
    async with AsyncSessionLocal() as db:
        snapshots = []
        
        for engagement in engagements:
            # Get or create student (this is not optimal but simple)
            result = await db.execute(
                select(Student)
                .where(Student.session_id == session_id)
                .where(Student.track_id == engagement.track_id)
            )
            student = result.scalar_one_or_none()
            
            if not student:
                student = Student(
                    session_id=session_id,
                    track_id=engagement.track_id,
                    first_seen=datetime.utcnow(),
                    last_seen=datetime.utcnow(),
                )
                db.add(student)
                await db.flush()
            else:
                student.last_seen = datetime.utcnow()
            
            snapshot = EngagementSnapshot(
                session_id=session_id,
                student_id=student.id,
                track_id=engagement.track_id,
                timestamp=engagement.timestamp,
                engagement_score=engagement.engagement_score,
                state=engagement.state.value,
                pose_score=engagement.pose_score,
                expression_score=engagement.expression_score,
                phone_detected=engagement.phone_detected,
                bbox=list(engagement.bbox) if engagement.bbox else None,
                head_pose={
                    "pitch": engagement.head_pose.pitch,
                    "yaw": engagement.head_pose.yaw,
                    "roll": engagement.head_pose.roll,
                } if engagement.head_pose else None,
                expression=engagement.expression,
                expression_confidence=engagement.expression_confidence,
            )
            snapshots.append(snapshot)
        
        db.add_all(snapshots)
        await db.commit()
        return snapshots


# Classroom metrics operations

async def save_classroom_metrics(
    session_id: int,
    classroom: ClassroomEngagement,
) -> ClassroomMetrics:
    """Save aggregated classroom metrics."""
    async with AsyncSessionLocal() as db:
        metrics = ClassroomMetrics(
            session_id=session_id,
            timestamp=classroom.timestamp,
            student_count=classroom.student_count,
            average_engagement=classroom.average_score,
            attentive_count=classroom.state_distribution.get("attentive", 0),
            neutral_count=classroom.state_distribution.get("neutral", 0),
            distracted_count=classroom.state_distribution.get("distracted", 0),
            phone_count=classroom.state_distribution.get("using_phone", 0),
            head_down_count=classroom.state_distribution.get("head_down", 0),
        )
        
        db.add(metrics)
        await db.commit()
        return metrics


# Analytics queries

async def get_session_timeline(
    session_id: int,
    interval_seconds: int = 10,
) -> List[dict]:
    """Get engagement timeline for a session (aggregated by interval)."""
    async with AsyncSessionLocal() as db:
        # Get all metrics for session
        result = await db.execute(
            select(ClassroomMetrics)
            .where(ClassroomMetrics.session_id == session_id)
            .order_by(ClassroomMetrics.timestamp.asc())
        )
        metrics = result.scalars().all()
        
        return [m.to_dict() for m in metrics]


async def get_session_stats(session_id: int) -> dict:
    """Get summary statistics for a session."""
    async with AsyncSessionLocal() as db:
        # Get session
        session_result = await db.execute(
            select(Session).where(Session.id == session_id)
        )
        session = session_result.scalar_one_or_none()
        
        if not session:
            return {}
        
        # Get metrics aggregates
        metrics_result = await db.execute(
            select(
                func.avg(ClassroomMetrics.average_engagement).label("avg_engagement"),
                func.max(ClassroomMetrics.average_engagement).label("max_engagement"),
                func.min(ClassroomMetrics.average_engagement).label("min_engagement"),
                func.avg(ClassroomMetrics.student_count).label("avg_students"),
                func.max(ClassroomMetrics.student_count).label("max_students"),
            )
            .where(ClassroomMetrics.session_id == session_id)
        )
        metrics_stats = metrics_result.first()
        
        # Get unique student count
        students_result = await db.execute(
            select(func.count(Student.id))
            .where(Student.session_id == session_id)
        )
        unique_students = students_result.scalar()
        
        return {
            "session": session.to_dict(),
            "unique_students": unique_students,
            "average_engagement": float(metrics_stats.avg_engagement or 0),
            "max_engagement": float(metrics_stats.max_engagement or 0),
            "min_engagement": float(metrics_stats.min_engagement or 0),
            "average_student_count": float(metrics_stats.avg_students or 0),
            "max_student_count": int(metrics_stats.max_students or 0),
        }
