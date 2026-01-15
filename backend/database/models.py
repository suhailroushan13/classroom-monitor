"""SQLAlchemy database models for engagement data storage."""

from datetime import datetime
from typing import Optional
from sqlalchemy import (
    Column, 
    Integer, 
    Float, 
    String, 
    DateTime, 
    Boolean, 
    ForeignKey,
    JSON,
    create_engine,
)
from sqlalchemy.orm import DeclarativeBase, relationship
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession


class Base(DeclarativeBase):
    """Base class for all database models."""
    pass


class Session(Base):
    """Represents a classroom monitoring session."""
    __tablename__ = "sessions"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=True)
    classroom = Column(String(255), nullable=True)
    start_time = Column(DateTime, default=datetime.utcnow, nullable=False)
    end_time = Column(DateTime, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    
    # Relationships
    students = relationship("Student", back_populates="session", cascade="all, delete-orphan")
    snapshots = relationship("EngagementSnapshot", back_populates="session", cascade="all, delete-orphan")
    metrics = relationship("ClassroomMetrics", back_populates="session", cascade="all, delete-orphan")
    
    @property
    def duration_minutes(self) -> Optional[float]:
        """Calculate session duration in minutes."""
        if self.end_time:
            return (self.end_time - self.start_time).total_seconds() / 60
        return (datetime.utcnow() - self.start_time).total_seconds() / 60
    
    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "name": self.name,
            "classroom": self.classroom,
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "is_active": self.is_active,
            "duration_minutes": round(self.duration_minutes, 2) if self.duration_minutes else None,
        }


class Student(Base):
    """Represents a tracked student in a session."""
    __tablename__ = "students"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(Integer, ForeignKey("sessions.id"), nullable=False)
    track_id = Column(Integer, nullable=False)  # From ByteTrack
    first_seen = Column(DateTime, default=datetime.utcnow, nullable=False)
    last_seen = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Relationships
    session = relationship("Session", back_populates="students")
    snapshots = relationship("EngagementSnapshot", back_populates="student", cascade="all, delete-orphan")
    
    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "session_id": self.session_id,
            "track_id": self.track_id,
            "first_seen": self.first_seen.isoformat() if self.first_seen else None,
            "last_seen": self.last_seen.isoformat() if self.last_seen else None,
        }


class EngagementSnapshot(Base):
    """Time-series engagement data for a student."""
    __tablename__ = "engagement_snapshots"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(Integer, ForeignKey("sessions.id"), nullable=False)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=True)
    track_id = Column(Integer, nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Engagement data
    engagement_score = Column(Float, nullable=False)
    state = Column(String(50), nullable=False)
    pose_score = Column(Float, nullable=True)
    expression_score = Column(Float, nullable=True)
    phone_detected = Column(Boolean, default=False)
    
    # Raw data
    bbox = Column(JSON, nullable=True)  # [x1, y1, x2, y2]
    head_pose = Column(JSON, nullable=True)  # {pitch, yaw, roll}
    expression = Column(String(50), nullable=True)
    expression_confidence = Column(Float, nullable=True)
    
    # Relationships
    session = relationship("Session", back_populates="snapshots")
    student = relationship("Student", back_populates="snapshots")
    
    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "session_id": self.session_id,
            "student_id": self.student_id,
            "track_id": self.track_id,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "engagement_score": self.engagement_score,
            "state": self.state,
            "pose_score": self.pose_score,
            "expression_score": self.expression_score,
            "phone_detected": self.phone_detected,
            "bbox": self.bbox,
            "head_pose": self.head_pose,
            "expression": self.expression,
            "expression_confidence": self.expression_confidence,
        }


class ClassroomMetrics(Base):
    """Aggregated classroom-level metrics (stored periodically)."""
    __tablename__ = "classroom_metrics"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(Integer, ForeignKey("sessions.id"), nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Aggregated metrics
    student_count = Column(Integer, nullable=False)
    average_engagement = Column(Float, nullable=False)
    
    # State distribution
    attentive_count = Column(Integer, default=0)
    neutral_count = Column(Integer, default=0)
    distracted_count = Column(Integer, default=0)
    phone_count = Column(Integer, default=0)
    head_down_count = Column(Integer, default=0)
    
    # Relationships
    session = relationship("Session", back_populates="metrics")
    
    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "session_id": self.session_id,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "student_count": self.student_count,
            "average_engagement": self.average_engagement,
            "state_distribution": {
                "attentive": self.attentive_count,
                "neutral": self.neutral_count,
                "distracted": self.distracted_count,
                "using_phone": self.phone_count,
                "head_down": self.head_down_count,
            }
        }
