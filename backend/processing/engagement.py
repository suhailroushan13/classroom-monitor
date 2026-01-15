"""Engagement scoring algorithm and state classification."""

from enum import Enum
from dataclasses import dataclass, field
from typing import Optional, Dict, List
from datetime import datetime

from config import settings
from models.pose_estimator import HeadPose
from models.expression import ExpressionResult


class EngagementState(str, Enum):
    """Possible engagement states for a student."""
    ATTENTIVE = "attentive"
    NEUTRAL = "neutral"
    DISTRACTED = "distracted"
    USING_PHONE = "using_phone"
    HEAD_DOWN = "head_down"
    UNKNOWN = "unknown"


@dataclass
class StudentEngagement:
    """Represents a student's engagement data at a point in time."""
    track_id: int
    timestamp: datetime
    bbox: tuple  # x1, y1, x2, y2
    engagement_score: float
    state: EngagementState
    
    # Component scores
    pose_score: float = 0.0
    expression_score: float = 0.0
    phone_detected: bool = False
    
    # Raw data
    head_pose: Optional[HeadPose] = None
    expression: Optional[str] = None
    expression_confidence: float = 0.0
    
    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "track_id": int(self.track_id),
            "timestamp": self.timestamp.isoformat(),
            "bbox": [int(x) for x in self.bbox],
            "engagement_score": round(float(self.engagement_score), 3),
            "state": self.state.value,
            "pose_score": round(float(self.pose_score), 3),
            "expression_score": round(float(self.expression_score), 3),
            "phone_detected": bool(self.phone_detected),
            "head_pose": {
                "pitch": round(float(self.head_pose.pitch), 1),
                "yaw": round(float(self.head_pose.yaw), 1),
                "roll": round(float(self.head_pose.roll), 1),
            } if self.head_pose else None,
            "expression": self.expression,
            "expression_confidence": round(float(self.expression_confidence), 3),
        }


@dataclass
class ClassroomEngagement:
    """Aggregated classroom engagement metrics."""
    timestamp: datetime
    student_count: int
    average_score: float
    state_distribution: Dict[str, int]
    students: List[StudentEngagement] = field(default_factory=list)
    
    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "timestamp": self.timestamp.isoformat(),
            "student_count": int(self.student_count),
            "average_score": round(float(self.average_score), 3),
            "state_distribution": {k: int(v) for k, v in self.state_distribution.items()},
            "students": [s.to_dict() for s in self.students],
        }


class EngagementScorer:
    """Calculates engagement scores and classifies student states."""
    
    # Expression weights for engagement scoring
    EXPRESSION_WEIGHTS = {
        'neutral': 0.6,
        'happy': 0.8,
        'surprise': 0.7,
        'sad': 0.3,
        'angry': 0.4,
        'fear': 0.3,
        'disgust': 0.2,
    }
    
    # Weights for final engagement score
    POSE_WEIGHT = 0.5
    EXPRESSION_WEIGHT = 0.3
    PHONE_WEIGHT = 0.2
    
    def __init__(self):
        """Initialize the engagement scorer."""
        self.attentive_threshold = settings.attentive_threshold
        self.distracted_threshold = settings.distracted_threshold
        self.head_down_pitch = settings.head_down_pitch_threshold
    
    def calculate_pose_score(self, head_pose: Optional[HeadPose]) -> float:
        """Calculate engagement score based on head pose.
        
        Args:
            head_pose: HeadPose object or None
            
        Returns:
            Score between 0 and 1
        """
        if head_pose is None:
            return 0.5  # Neutral if no pose detected
        
        # Yaw score: penalize looking sideways
        # 0 degrees = looking straight, score = 1
        # 45+ degrees = looking away, score = 0
        yaw_score = max(0, 1 - abs(head_pose.yaw) / 45)
        
        # Pitch score: penalize looking down or up
        # -15 to +15 degrees = attentive, score = 1
        # 30+ degrees = looking down/up, score = 0
        pitch_score = max(0, 1 - abs(head_pose.pitch) / 30)
        
        # Combine scores
        pose_score = (yaw_score + pitch_score) / 2
        
        return pose_score
    
    def calculate_expression_score(
        self, 
        expression_result: Optional[ExpressionResult]
    ) -> tuple:
        """Calculate engagement score based on facial expression.
        
        Args:
            expression_result: ExpressionResult object or None
            
        Returns:
            Tuple of (score, expression_name, confidence)
        """
        if expression_result is None:
            return 0.5, "unknown", 0.0
        
        expression = expression_result.dominant_emotion.lower()
        score = self.EXPRESSION_WEIGHTS.get(expression, 0.5)
        confidence = expression_result.confidence / 100  # DeepFace returns 0-100
        
        return score, expression, confidence
    
    def calculate_engagement(
        self,
        track_id: int,
        bbox: tuple,
        head_pose: Optional[HeadPose],
        expression_result: Optional[ExpressionResult],
        phone_detected: bool = False,
    ) -> StudentEngagement:
        """Calculate overall engagement score and state for a student.
        
        Args:
            track_id: Student's tracking ID
            bbox: Bounding box (x1, y1, x2, y2)
            head_pose: HeadPose object or None
            expression_result: ExpressionResult object or None
            phone_detected: Whether a phone was detected near the student
            
        Returns:
            StudentEngagement object
        """
        timestamp = datetime.now()
        
        # Calculate component scores
        pose_score = self.calculate_pose_score(head_pose)
        expression_score, expression_name, expression_confidence = \
            self.calculate_expression_score(expression_result)
        
        # Phone penalty
        phone_penalty = 0.5 if phone_detected else 0
        
        # Calculate final weighted score
        engagement_score = (
            pose_score * self.POSE_WEIGHT +
            expression_score * self.EXPRESSION_WEIGHT +
            (1 - phone_penalty) * self.PHONE_WEIGHT
        )
        
        # Clamp to [0, 1]
        engagement_score = max(0, min(1, engagement_score))
        
        # Determine state
        state = self._classify_state(
            engagement_score, head_pose, phone_detected
        )
        
        return StudentEngagement(
            track_id=track_id,
            timestamp=timestamp,
            bbox=bbox,
            engagement_score=engagement_score,
            state=state,
            pose_score=pose_score,
            expression_score=expression_score,
            phone_detected=phone_detected,
            head_pose=head_pose,
            expression=expression_name,
            expression_confidence=expression_confidence,
        )
    
    def _classify_state(
        self,
        engagement_score: float,
        head_pose: Optional[HeadPose],
        phone_detected: bool,
    ) -> EngagementState:
        """Classify engagement state based on score and features.
        
        Args:
            engagement_score: Overall engagement score (0-1)
            head_pose: HeadPose object or None
            phone_detected: Whether a phone was detected
            
        Returns:
            EngagementState enum value
        """
        # Phone takes priority
        if phone_detected:
            return EngagementState.USING_PHONE
        
        # Head down detection
        if head_pose and head_pose.pitch > self.head_down_pitch:
            return EngagementState.HEAD_DOWN
        
        # Score-based classification
        if engagement_score >= self.attentive_threshold:
            return EngagementState.ATTENTIVE
        elif engagement_score >= self.distracted_threshold:
            return EngagementState.NEUTRAL
        else:
            return EngagementState.DISTRACTED
    
    def aggregate_classroom(
        self, 
        student_engagements: List[StudentEngagement]
    ) -> ClassroomEngagement:
        """Aggregate individual engagements into classroom metrics.
        
        Args:
            student_engagements: List of StudentEngagement objects
            
        Returns:
            ClassroomEngagement object
        """
        timestamp = datetime.now()
        student_count = len(student_engagements)
        
        if student_count == 0:
            return ClassroomEngagement(
                timestamp=timestamp,
                student_count=0,
                average_score=0.0,
                state_distribution={state.value: 0 for state in EngagementState},
                students=[],
            )
        
        # Calculate average score
        average_score = sum(s.engagement_score for s in student_engagements) / student_count
        
        # Count state distribution
        state_distribution = {state.value: 0 for state in EngagementState}
        for student in student_engagements:
            state_distribution[student.state.value] += 1
        
        return ClassroomEngagement(
            timestamp=timestamp,
            student_count=student_count,
            average_score=average_score,
            state_distribution=state_distribution,
            students=student_engagements,
        )


def get_state_color(state: EngagementState) -> tuple:
    """Get BGR color for visualizing engagement state.
    
    Args:
        state: EngagementState enum value
        
    Returns:
        BGR color tuple
    """
    colors = {
        EngagementState.ATTENTIVE: (0, 255, 0),      # Green
        EngagementState.NEUTRAL: (0, 255, 255),      # Yellow
        EngagementState.DISTRACTED: (0, 0, 255),     # Red
        EngagementState.USING_PHONE: (255, 0, 255),  # Magenta
        EngagementState.HEAD_DOWN: (255, 165, 0),    # Orange
        EngagementState.UNKNOWN: (128, 128, 128),    # Gray
    }
    return colors.get(state, (128, 128, 128))
