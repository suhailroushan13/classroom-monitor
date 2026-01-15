"""DeepFace-based facial expression analysis module."""

import cv2
import numpy as np
from dataclasses import dataclass
from typing import Optional, Dict, Tuple, List
from deepface import DeepFace


@dataclass
class ExpressionResult:
    """Represents facial expression analysis result."""
    dominant_emotion: str
    emotion_scores: Dict[str, float]
    face_region: Optional[Tuple[int, int, int, int]] = None  # x, y, w, h
    
    @property
    def confidence(self) -> float:
        """Get confidence score for dominant emotion."""
        return self.emotion_scores.get(self.dominant_emotion, 0.0)
    
    @property
    def is_engaged(self) -> bool:
        """Check if expression suggests engagement."""
        engaged_emotions = {'happy', 'surprise', 'neutral'}
        return self.dominant_emotion in engaged_emotions
    
    @property
    def is_disengaged(self) -> bool:
        """Check if expression suggests disengagement."""
        disengaged_emotions = {'sad', 'angry', 'fear', 'disgust'}
        return self.dominant_emotion in disengaged_emotions


class ExpressionAnalyzer:
    """Analyzes facial expressions using DeepFace."""
    
    # Expression weights for engagement scoring
    EXPRESSION_ENGAGEMENT_WEIGHTS = {
        'neutral': 0.6,
        'happy': 0.8,
        'surprise': 0.7,
        'sad': 0.3,
        'angry': 0.4,
        'fear': 0.3,
        'disgust': 0.2,
    }
    
    def __init__(self, detector_backend: str = "opencv"):
        """Initialize the expression analyzer.
        
        Args:
            detector_backend: Face detector backend for DeepFace.
                Options: opencv, ssd, mtcnn, retinaface, mediapipe
                Using opencv for speed in demo.
        """
        self.detector_backend = detector_backend
        self._initialized = False
    
    def _initialize(self):
        """Lazy initialization - download models on first use."""
        if not self._initialized:
            # Run a dummy analysis to download/cache models
            try:
                dummy_img = np.zeros((48, 48, 3), dtype=np.uint8)
                DeepFace.analyze(
                    dummy_img,
                    actions=['emotion'],
                    enforce_detection=False,
                    silent=True
                )
            except Exception:
                pass
            self._initialized = True
    
    def analyze(self, frame: np.ndarray) -> List[ExpressionResult]:
        """Analyze facial expressions in a frame.
        
        Args:
            frame: BGR image as numpy array
            
        Returns:
            List of ExpressionResult objects for each detected face
        """
        self._initialize()
        
        try:
            results = DeepFace.analyze(
                frame,
                actions=['emotion'],
                detector_backend=self.detector_backend,
                enforce_detection=False,
                silent=True
            )
            
            # Ensure results is a list
            if isinstance(results, dict):
                results = [results]
            
            expression_results = []
            for result in results:
                if 'emotion' in result:
                    region = result.get('region', {})
                    face_region = None
                    if region:
                        face_region = (
                            region.get('x', 0),
                            region.get('y', 0),
                            region.get('w', 0),
                            region.get('h', 0)
                        )
                    
                    expression_results.append(ExpressionResult(
                        dominant_emotion=result['dominant_emotion'],
                        emotion_scores=result['emotion'],
                        face_region=face_region
                    ))
            
            return expression_results
            
        except Exception as e:
            # Return empty list if analysis fails
            return []
    
    def analyze_roi(
        self, 
        frame: np.ndarray, 
        roi: Tuple[int, int, int, int]
    ) -> Optional[ExpressionResult]:
        """Analyze facial expression within a region of interest.
        
        Args:
            frame: BGR image as numpy array
            roi: Bounding box (x1, y1, x2, y2)
            
        Returns:
            ExpressionResult object or None if analysis fails
        """
        self._initialize()
        
        x1, y1, x2, y2 = roi
        
        # Ensure ROI is within frame bounds
        h, w = frame.shape[:2]
        x1, y1 = max(0, x1), max(0, y1)
        x2, y2 = min(w, x2), min(h, y2)
        
        if x2 <= x1 or y2 <= y1:
            return None
        
        # Crop ROI
        roi_frame = frame[y1:y2, x1:x2]
        
        # Check minimum size
        if roi_frame.shape[0] < 48 or roi_frame.shape[1] < 48:
            return None
        
        try:
            results = DeepFace.analyze(
                roi_frame,
                actions=['emotion'],
                detector_backend=self.detector_backend,
                enforce_detection=False,
                silent=True
            )
            
            # Handle single result or list
            if isinstance(results, list):
                result = results[0] if results else None
            else:
                result = results
            
            if result and 'emotion' in result:
                return ExpressionResult(
                    dominant_emotion=result['dominant_emotion'],
                    emotion_scores=result['emotion'],
                    face_region=(x1, y1, x2 - x1, y2 - y1)
                )
            
        except Exception:
            pass
        
        return None
    
    def get_engagement_score(self, expression: str) -> float:
        """Get engagement score for a given expression.
        
        Args:
            expression: Emotion name
            
        Returns:
            Engagement score (0-1)
        """
        return self.EXPRESSION_ENGAGEMENT_WEIGHTS.get(expression.lower(), 0.5)
    
    def analyze_batch(
        self, 
        frame: np.ndarray, 
        rois: List[Tuple[int, int, int, int]]
    ) -> List[Optional[ExpressionResult]]:
        """Analyze expressions for multiple ROIs efficiently.
        
        Args:
            frame: BGR image as numpy array
            rois: List of bounding boxes (x1, y1, x2, y2)
            
        Returns:
            List of ExpressionResult objects (or None for failed analyses)
        """
        results = []
        for roi in rois:
            result = self.analyze_roi(frame, roi)
            results.append(result)
        return results
