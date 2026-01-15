"""Main video processing pipeline integrating all AI models."""

import asyncio
import base64
import cv2
import numpy as np
import time
from datetime import datetime
from typing import List, Optional, Callable, Dict
from dataclasses import dataclass

from config import settings
from models.detector import PersonDetector, Detection
from models.tracker import ByteTracker, Track
from models.pose_estimator import HeadPoseEstimator, HeadPose
from models.expression import ExpressionAnalyzer, ExpressionResult
from processing.engagement import (
    EngagementScorer, 
    StudentEngagement, 
    ClassroomEngagement,
    EngagementState,
    get_state_color,
)


@dataclass
class ProcessedFrame:
    """Contains processed frame data and engagement results."""
    frame: np.ndarray
    frame_base64: str
    timestamp: datetime
    frame_number: int
    classroom_engagement: ClassroomEngagement
    processing_time_ms: float


class VideoPipeline:
    """Real-time video processing pipeline for classroom engagement monitoring."""
    
    def __init__(self):
        """Initialize the video pipeline and all AI models."""
        self.camera_index = settings.camera_index
        self.target_fps = settings.processing_fps
        self.expression_interval = settings.expression_interval
        
        # Initialize models
        self.detector = PersonDetector()
        self.tracker = ByteTracker()
        self.pose_estimator = HeadPoseEstimator()
        self.expression_analyzer = ExpressionAnalyzer()
        self.engagement_scorer = EngagementScorer()
        
        # State
        self.is_running = False
        self.cap: Optional[cv2.VideoCapture] = None
        self.frame_count = 0
        self.subscribers: List[Callable] = []
        
        # Cache for expression results (expensive to compute every frame)
        self._expression_cache: Dict[int, ExpressionResult] = {}
        
        # Frame dimensions
        self.frame_width = settings.frame_width
        self.frame_height = settings.frame_height
        
    def subscribe(self, callback: Callable):
        """Subscribe to processed frame updates.
        
        Args:
            callback: Async function to call with ProcessedFrame
        """
        self.subscribers.append(callback)
    
    def unsubscribe(self, callback: Callable):
        """Unsubscribe from updates.
        
        Args:
            callback: Previously subscribed callback
        """
        if callback in self.subscribers:
            self.subscribers.remove(callback)
    
    async def _notify_subscribers(self, processed_frame: ProcessedFrame):
        """Notify all subscribers of new processed frame."""
        for callback in self.subscribers:
            try:
                await callback(processed_frame)
            except Exception as e:
                print(f"Error notifying subscriber: {e}")
    
    def _open_camera(self) -> bool:
        """Open video capture device."""
        self.cap = cv2.VideoCapture(self.camera_index)
        
        if not self.cap.isOpened():
            print(f"Failed to open camera at index {self.camera_index}")
            return False
        
        # Set camera properties
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.frame_width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.frame_height)
        self.cap.set(cv2.CAP_PROP_FPS, 30)
        
        # Get actual dimensions
        self.frame_width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        self.frame_height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        
        print(f"Camera opened: {self.frame_width}x{self.frame_height}")
        return True
    
    def _close_camera(self):
        """Release video capture device."""
        if self.cap:
            self.cap.release()
            self.cap = None
    
    async def start(self):
        """Start the video processing pipeline."""
        if self.is_running:
            return
        
        if not self._open_camera():
            return
        
        self.is_running = True
        self.frame_count = 0
        
        target_frame_time = 1.0 / self.target_fps
        
        print(f"Starting video pipeline at {self.target_fps} FPS")
        
        try:
            while self.is_running:
                start_time = time.time()
                
                # Capture frame
                ret, frame = self.cap.read()
                if not ret:
                    print("Failed to capture frame")
                    await asyncio.sleep(0.1)
                    continue
                
                # Process frame
                processed = await self._process_frame(frame)
                
                # Notify subscribers
                await self._notify_subscribers(processed)
                
                # Calculate sleep time to maintain target FPS
                processing_time = time.time() - start_time
                sleep_time = max(0, target_frame_time - processing_time)
                
                if sleep_time > 0:
                    await asyncio.sleep(sleep_time)
                
        except asyncio.CancelledError:
            print("Video pipeline cancelled")
        except Exception as e:
            print(f"Video pipeline error: {e}")
        finally:
            self._close_camera()
            self.is_running = False
    
    async def stop(self):
        """Stop the video processing pipeline."""
        self.is_running = False
    
    async def _process_frame(self, frame: np.ndarray) -> ProcessedFrame:
        """Process a single frame through the entire pipeline.
        
        Args:
            frame: BGR image from camera
            
        Returns:
            ProcessedFrame with engagement data
        """
        start_time = time.time()
        self.frame_count += 1
        
        # 1. Detect persons and objects
        persons, objects = self.detector.detect(frame)
        
        # Separate phones from other objects
        phones = [o for o in objects if o.class_name == "cell phone"]
        
        # 2. Track persons
        tracks = self.tracker.update(persons)
        
        # 3. Process each tracked person
        student_engagements: List[StudentEngagement] = []
        
        for track in tracks:
            # Check if phone is near this person
            phone_detected = any(
                PersonDetector.is_phone_near_person(
                    Detection(
                        bbox=track.bbox,
                        confidence=track.confidence,
                        class_id=0,
                        class_name="person"
                    ),
                    phone
                )
                for phone in phones
            )
            
            # 4. Estimate head pose
            head_pose = self.pose_estimator.estimate_in_roi(frame, track.bbox)
            
            # 5. Analyze expression (only every N frames for performance)
            expression_result = None
            if self.frame_count % self.expression_interval == 0:
                expression_result = self.expression_analyzer.analyze_roi(
                    frame, track.bbox
                )
                if expression_result:
                    self._expression_cache[track.track_id] = expression_result
            else:
                # Use cached expression
                expression_result = self._expression_cache.get(track.track_id)
            
            # 6. Calculate engagement
            engagement = self.engagement_scorer.calculate_engagement(
                track_id=track.track_id,
                bbox=track.bbox,
                head_pose=head_pose,
                expression_result=expression_result,
                phone_detected=phone_detected,
            )
            
            student_engagements.append(engagement)
        
        # 7. Aggregate classroom engagement
        classroom_engagement = self.engagement_scorer.aggregate_classroom(
            student_engagements
        )
        
        # 8. Draw visualizations on frame
        annotated_frame = self._draw_annotations(
            frame.copy(), 
            tracks, 
            student_engagements,
            phones
        )
        
        # 9. Encode frame for WebSocket
        frame_base64 = self._encode_frame(annotated_frame)
        
        processing_time_ms = (time.time() - start_time) * 1000
        
        return ProcessedFrame(
            frame=annotated_frame,
            frame_base64=frame_base64,
            timestamp=datetime.now(),
            frame_number=self.frame_count,
            classroom_engagement=classroom_engagement,
            processing_time_ms=processing_time_ms,
        )
    
    def _draw_annotations(
        self,
        frame: np.ndarray,
        tracks: List[Track],
        engagements: List[StudentEngagement],
        phones: List[Detection],
    ) -> np.ndarray:
        """Draw bounding boxes and engagement info on frame.
        
        Args:
            frame: Frame to annotate
            tracks: List of tracked persons
            engagements: List of engagement data
            phones: List of detected phones
            
        Returns:
            Annotated frame
        """
        # Create engagement lookup
        engagement_lookup = {e.track_id: e for e in engagements}
        
        # Draw person bounding boxes
        for track in tracks:
            engagement = engagement_lookup.get(track.track_id)
            if engagement:
                color = get_state_color(engagement.state)
                
                # Draw bounding box
                x1, y1, x2, y2 = track.bbox
                cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
                
                # Draw label background
                label = f"ID:{track.track_id} {engagement.state.value} {engagement.engagement_score:.0%}"
                label_size, _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 2)
                cv2.rectangle(
                    frame,
                    (x1, y1 - label_size[1] - 10),
                    (x1 + label_size[0] + 10, y1),
                    color,
                    -1
                )
                
                # Draw label text
                cv2.putText(
                    frame,
                    label,
                    (x1 + 5, y1 - 5),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    (255, 255, 255),
                    2
                )
                
                # Draw head pose indicator if available
                if engagement.head_pose and engagement.head_pose.nose_tip:
                    nose = engagement.head_pose.nose_tip
                    # Draw direction indicator
                    yaw_offset = int(engagement.head_pose.yaw * 2)
                    pitch_offset = int(engagement.head_pose.pitch * 2)
                    cv2.arrowedLine(
                        frame,
                        nose,
                        (nose[0] + yaw_offset, nose[1] + pitch_offset),
                        (0, 255, 255),
                        2,
                        tipLength=0.3
                    )
        
        # Draw phone detections
        for phone in phones:
            x1, y1, x2, y2 = phone.bbox
            cv2.rectangle(frame, (x1, y1), (x2, y2), (255, 0, 255), 2)
            cv2.putText(
                frame,
                "PHONE",
                (x1, y1 - 5),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (255, 0, 255),
                2
            )
        
        # Draw overall stats in corner
        stats_text = [
            f"Students: {len(engagements)}",
            f"Avg Engagement: {sum(e.engagement_score for e in engagements) / len(engagements):.0%}" if engagements else "Avg Engagement: N/A",
            f"Frame: {self.frame_count}",
        ]
        
        y_offset = 30
        for text in stats_text:
            cv2.putText(
                frame,
                text,
                (10, y_offset),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (0, 255, 0),
                2
            )
            y_offset += 30
        
        return frame
    
    def _encode_frame(self, frame: np.ndarray) -> str:
        """Encode frame to base64 JPEG for WebSocket transmission.
        
        Args:
            frame: BGR image
            
        Returns:
            Base64 encoded JPEG string
        """
        # Resize for transmission if needed
        max_width = 1280
        if frame.shape[1] > max_width:
            scale = max_width / frame.shape[1]
            frame = cv2.resize(frame, None, fx=scale, fy=scale)
        
        # Encode to JPEG
        _, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
        
        # Convert to base64
        return base64.b64encode(buffer).decode('utf-8')
    
    def get_current_state(self) -> dict:
        """Get current pipeline state."""
        return {
            "is_running": self.is_running,
            "frame_count": self.frame_count,
            "camera_index": self.camera_index,
            "frame_dimensions": f"{self.frame_width}x{self.frame_height}",
            "target_fps": self.target_fps,
        }
