"""ByteTrack multi-object tracking implementation."""

import numpy as np
from dataclasses import dataclass, field
from typing import List, Dict, Tuple, Optional
from collections import defaultdict

try:
    import lap
    LAP_AVAILABLE = True
except ImportError:
    LAP_AVAILABLE = False
    from scipy.optimize import linear_sum_assignment

from .detector import Detection


@dataclass
class Track:
    """Represents a tracked object across frames."""
    track_id: int
    bbox: Tuple[int, int, int, int]
    confidence: float
    class_name: str
    hits: int = 1
    age: int = 0
    time_since_update: int = 0
    state: str = "tracked"  # tracked, lost
    
    # Kalman filter state
    mean: np.ndarray = field(default_factory=lambda: np.zeros(8))
    covariance: np.ndarray = field(default_factory=lambda: np.eye(8))
    
    @property
    def center(self) -> Tuple[int, int]:
        """Get center point of bounding box."""
        x1, y1, x2, y2 = self.bbox
        return ((x1 + x2) // 2, (y1 + y2) // 2)
    
    @property
    def is_confirmed(self) -> bool:
        """Track is confirmed if it has enough hits."""
        return self.hits >= 3


class KalmanFilter:
    """Simple Kalman filter for bounding box tracking."""
    
    def __init__(self):
        # State: [cx, cy, w, h, vx, vy, vw, vh]
        self.motion_mat = np.eye(8)
        for i in range(4):
            self.motion_mat[i, i + 4] = 1
        
        self.update_mat = np.eye(4, 8)
        
        # Process noise
        self._std_weight_position = 1. / 20
        self._std_weight_velocity = 1. / 160
    
    def initiate(self, bbox: Tuple[int, int, int, int]) -> Tuple[np.ndarray, np.ndarray]:
        """Initialize track state from bounding box."""
        x1, y1, x2, y2 = bbox
        cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
        w, h = x2 - x1, y2 - y1
        
        mean = np.array([cx, cy, w, h, 0, 0, 0, 0], dtype=np.float64)
        
        std = [
            2 * self._std_weight_position * h,
            2 * self._std_weight_position * h,
            2 * self._std_weight_position * h,
            2 * self._std_weight_position * h,
            10 * self._std_weight_velocity * h,
            10 * self._std_weight_velocity * h,
            10 * self._std_weight_velocity * h,
            10 * self._std_weight_velocity * h,
        ]
        covariance = np.diag(np.square(std))
        
        return mean, covariance
    
    def predict(self, mean: np.ndarray, covariance: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """Predict next state."""
        std = [
            self._std_weight_position * mean[3],
            self._std_weight_position * mean[3],
            self._std_weight_position * mean[3],
            self._std_weight_position * mean[3],
            self._std_weight_velocity * mean[3],
            self._std_weight_velocity * mean[3],
            self._std_weight_velocity * mean[3],
            self._std_weight_velocity * mean[3],
        ]
        motion_cov = np.diag(np.square(std))
        
        mean = self.motion_mat @ mean
        covariance = self.motion_mat @ covariance @ self.motion_mat.T + motion_cov
        
        return mean, covariance
    
    def update(
        self, 
        mean: np.ndarray, 
        covariance: np.ndarray, 
        bbox: Tuple[int, int, int, int]
    ) -> Tuple[np.ndarray, np.ndarray]:
        """Update state with measurement."""
        x1, y1, x2, y2 = bbox
        cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
        w, h = x2 - x1, y2 - y1
        measurement = np.array([cx, cy, w, h])
        
        std = [
            self._std_weight_position * mean[3],
            self._std_weight_position * mean[3],
            self._std_weight_position * mean[3],
            self._std_weight_position * mean[3],
        ]
        innovation_cov = np.diag(np.square(std))
        
        projected_mean = self.update_mat @ mean
        projected_cov = self.update_mat @ covariance @ self.update_mat.T + innovation_cov
        
        # Kalman gain
        chol = np.linalg.cholesky(projected_cov)
        kalman_gain = covariance @ self.update_mat.T @ np.linalg.inv(projected_cov)
        
        innovation = measurement - projected_mean
        new_mean = mean + kalman_gain @ innovation
        new_covariance = covariance - kalman_gain @ projected_cov @ kalman_gain.T
        
        return new_mean, new_covariance
    
    def mean_to_bbox(self, mean: np.ndarray) -> Tuple[int, int, int, int]:
        """Convert state mean to bounding box."""
        cx, cy, w, h = mean[:4]
        x1 = int(cx - w / 2)
        y1 = int(cy - h / 2)
        x2 = int(cx + w / 2)
        y2 = int(cy + h / 2)
        return (x1, y1, x2, y2)


class ByteTracker:
    """ByteTrack multi-object tracker implementation."""
    
    def __init__(
        self,
        track_high_thresh: float = 0.5,
        track_low_thresh: float = 0.1,
        new_track_thresh: float = 0.6,
        match_thresh: float = 0.8,
        max_time_lost: int = 30,
    ):
        """Initialize ByteTracker.
        
        Args:
            track_high_thresh: High confidence threshold for first association
            track_low_thresh: Low confidence threshold for second association
            new_track_thresh: Threshold for creating new tracks
            match_thresh: IOU threshold for matching
            max_time_lost: Maximum frames to keep lost tracks
        """
        self.track_high_thresh = track_high_thresh
        self.track_low_thresh = track_low_thresh
        self.new_track_thresh = new_track_thresh
        self.match_thresh = match_thresh
        self.max_time_lost = max_time_lost
        
        self.kalman = KalmanFilter()
        self.tracks: List[Track] = []
        self.lost_tracks: List[Track] = []
        self.removed_tracks: List[Track] = []
        self.frame_id = 0
        self._next_id = 1
    
    def _get_next_id(self) -> int:
        """Get next unique track ID."""
        track_id = self._next_id
        self._next_id += 1
        return track_id
    
    def reset(self):
        """Reset tracker state."""
        self.tracks = []
        self.lost_tracks = []
        self.removed_tracks = []
        self.frame_id = 0
        self._next_id = 1
    
    def update(self, detections: List[Detection]) -> List[Track]:
        """Update tracks with new detections.
        
        Args:
            detections: List of Detection objects from current frame
            
        Returns:
            List of active Track objects
        """
        self.frame_id += 1
        
        # Separate high and low confidence detections
        high_dets = [d for d in detections if d.confidence >= self.track_high_thresh]
        low_dets = [d for d in detections if self.track_low_thresh <= d.confidence < self.track_high_thresh]
        
        # Predict new positions for existing tracks
        for track in self.tracks + self.lost_tracks:
            track.mean, track.covariance = self.kalman.predict(track.mean, track.covariance)
            track.bbox = self.kalman.mean_to_bbox(track.mean)
            track.age += 1
        
        # First association with high confidence detections
        matched, unmatched_tracks, unmatched_dets = self._associate(
            self.tracks, high_dets, self.match_thresh
        )
        
        # Update matched tracks
        for track_idx, det_idx in matched:
            track = self.tracks[track_idx]
            det = high_dets[det_idx]
            track.mean, track.covariance = self.kalman.update(
                track.mean, track.covariance, det.bbox
            )
            track.bbox = self.kalman.mean_to_bbox(track.mean)
            track.confidence = det.confidence
            track.hits += 1
            track.time_since_update = 0
            track.state = "tracked"
        
        # Get remaining unmatched tracks
        remaining_tracks = [self.tracks[i] for i in unmatched_tracks]
        remaining_high_dets = [high_dets[i] for i in unmatched_dets]
        
        # Second association with low confidence detections
        matched2, unmatched_tracks2, _ = self._associate(
            remaining_tracks, low_dets, self.match_thresh
        )
        
        for track_idx, det_idx in matched2:
            track = remaining_tracks[track_idx]
            det = low_dets[det_idx]
            track.mean, track.covariance = self.kalman.update(
                track.mean, track.covariance, det.bbox
            )
            track.bbox = self.kalman.mean_to_bbox(track.mean)
            track.confidence = det.confidence
            track.hits += 1
            track.time_since_update = 0
            track.state = "tracked"
        
        # Mark unmatched tracks as lost
        for idx in unmatched_tracks2:
            track = remaining_tracks[idx]
            track.time_since_update += 1
            if track.time_since_update > self.max_time_lost:
                track.state = "removed"
                self.removed_tracks.append(track)
            else:
                track.state = "lost"
                self.lost_tracks.append(track)
        
        # Try to recover lost tracks with remaining high confidence detections
        matched3, unmatched_lost, unmatched_high = self._associate(
            self.lost_tracks, remaining_high_dets, self.match_thresh
        )
        
        for track_idx, det_idx in matched3:
            track = self.lost_tracks[track_idx]
            det = remaining_high_dets[det_idx]
            track.mean, track.covariance = self.kalman.update(
                track.mean, track.covariance, det.bbox
            )
            track.bbox = self.kalman.mean_to_bbox(track.mean)
            track.confidence = det.confidence
            track.hits += 1
            track.time_since_update = 0
            track.state = "tracked"
            self.tracks.append(track)
        
        # Remove recovered tracks from lost tracks
        recovered_indices = set(idx for idx, _ in matched3)
        self.lost_tracks = [t for i, t in enumerate(self.lost_tracks) if i not in recovered_indices]
        
        # Create new tracks from unmatched high confidence detections
        for det_idx in unmatched_high:
            det = remaining_high_dets[det_idx]
            if det.confidence >= self.new_track_thresh:
                track = self._init_track(det)
                self.tracks.append(track)
        
        # Clean up removed and lost tracks
        self.tracks = [t for t in self.tracks if t.state != "removed"]
        self.lost_tracks = [t for t in self.lost_tracks if t.time_since_update <= self.max_time_lost]
        
        # Return only confirmed tracks
        return [t for t in self.tracks if t.is_confirmed]
    
    def _init_track(self, detection: Detection) -> Track:
        """Initialize a new track from detection."""
        mean, covariance = self.kalman.initiate(detection.bbox)
        return Track(
            track_id=self._get_next_id(),
            bbox=detection.bbox,
            confidence=detection.confidence,
            class_name=detection.class_name,
            mean=mean,
            covariance=covariance,
        )
    
    def _associate(
        self,
        tracks: List[Track],
        detections: List[Detection],
        thresh: float,
    ) -> Tuple[List[Tuple[int, int]], List[int], List[int]]:
        """Associate tracks with detections using IOU.
        
        Returns:
            matched pairs, unmatched track indices, unmatched detection indices
        """
        if not tracks or not detections:
            return [], list(range(len(tracks))), list(range(len(detections)))
        
        # Compute IOU cost matrix
        cost_matrix = np.zeros((len(tracks), len(detections)))
        for i, track in enumerate(tracks):
            for j, det in enumerate(detections):
                iou = self._compute_iou(track.bbox, det.bbox)
                cost_matrix[i, j] = 1 - iou  # Convert to cost
        
        # Hungarian algorithm for optimal assignment
        if LAP_AVAILABLE:
            _, x, y = lap.lapjv(cost_matrix, extend_cost=True, cost_limit=1 - thresh)
            matched = [(i, x[i]) for i in range(len(tracks)) if x[i] >= 0]
            unmatched_tracks = [i for i in range(len(tracks)) if x[i] < 0]
            unmatched_dets = [j for j in range(len(detections)) if j not in [m[1] for m in matched]]
        else:
            row_indices, col_indices = linear_sum_assignment(cost_matrix)
            matched = []
            unmatched_tracks = list(range(len(tracks)))
            unmatched_dets = list(range(len(detections)))
            
            for i, j in zip(row_indices, col_indices):
                if cost_matrix[i, j] < 1 - thresh:
                    matched.append((i, j))
                    unmatched_tracks.remove(i)
                    unmatched_dets.remove(j)
        
        return matched, unmatched_tracks, unmatched_dets
    
    @staticmethod
    def _compute_iou(bbox1: Tuple[int, int, int, int], bbox2: Tuple[int, int, int, int]) -> float:
        """Compute IOU between two bounding boxes."""
        x1 = max(bbox1[0], bbox2[0])
        y1 = max(bbox1[1], bbox2[1])
        x2 = min(bbox1[2], bbox2[2])
        y2 = min(bbox1[3], bbox2[3])
        
        if x1 >= x2 or y1 >= y2:
            return 0.0
        
        intersection = (x2 - x1) * (y2 - y1)
        area1 = (bbox1[2] - bbox1[0]) * (bbox1[3] - bbox1[1])
        area2 = (bbox2[2] - bbox2[0]) * (bbox2[3] - bbox2[1])
        union = area1 + area2 - intersection
        
        return intersection / union if union > 0 else 0.0
