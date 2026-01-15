"""Configuration settings for the Classroom Engagement Monitoring System."""

from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Application settings with environment variable support."""
    
    # Application
    app_name: str = "Classroom Engagement Monitor"
    debug: bool = True
    
    # Video Processing
    camera_index: int = 0  # Webcam index
    frame_width: int = 1280
    frame_height: int = 720
    processing_fps: int = 10  # Target FPS for processing
    expression_interval: int = 5  # Run expression analysis every N frames
    
    # Model Settings
    yolo_model: str = "yolov8n.pt"  # YOLOv8 nano for speed
    confidence_threshold: float = 0.5
    iou_threshold: float = 0.45
    
    # Engagement Thresholds
    attentive_threshold: float = 0.7
    distracted_threshold: float = 0.4
    head_down_pitch_threshold: float = 30.0  # degrees
    
    # Database
    database_url: str = "sqlite+aiosqlite:///./engagement.db"
    
    # WebSocket
    websocket_broadcast_interval: float = 0.5  # seconds (2 Hz)
    
    # Alerts
    low_engagement_alert_threshold: float = 0.4
    alert_cooldown_seconds: int = 30
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
