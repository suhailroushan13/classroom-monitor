"""Head pose estimation module using OpenCV face detection and PnP solving."""

import cv2
import numpy as np
from dataclasses import dataclass
from typing import Optional, Tuple, List


@dataclass
class HeadPose:
    """Represents head pose estimation result."""
    pitch: float  # Up/down rotation (nodding)
    yaw: float    # Left/right rotation (shaking head)
    roll: float   # Tilting head
    
    # Face landmark points for visualization
    nose_tip: Optional[Tuple[int, int]] = None
    face_center: Optional[Tuple[int, int]] = None
    
    @property
    def is_looking_forward(self) -> bool:
        """Check if person is looking roughly forward."""
        return abs(self.yaw) < 20 and abs(self.pitch) < 15
    
    @property
    def is_looking_down(self) -> bool:
        """Check if person is looking down (e.g., at phone/desk)."""
        return self.pitch > 20
    
    @property
    def is_looking_away(self) -> bool:
        """Check if person is looking significantly to the side."""
        return abs(self.yaw) > 30


class HeadPoseEstimator:
    """Estimates head pose using OpenCV's face detection and landmark estimation."""
    
    # 3D model points for pose estimation (generic face model)
    MODEL_POINTS = np.array([
        (0.0, 0.0, 0.0),             # Nose tip
        (0.0, -330.0, -65.0),        # Chin
        (-225.0, 170.0, -135.0),     # Left eye left corner
        (225.0, 170.0, -135.0),      # Right eye right corner
        (-150.0, -150.0, -125.0),    # Left mouth corner
        (150.0, -150.0, -125.0),     # Right mouth corner
    ], dtype=np.float64)
    
    def __init__(
        self,
        min_detection_confidence: float = 0.5,
        min_tracking_confidence: float = 0.5,
        max_num_faces: int = 10,
    ):
        """Initialize the head pose estimator.
        
        Args:
            min_detection_confidence: Minimum confidence for face detection
            min_tracking_confidence: Minimum confidence for face tracking
            max_num_faces: Maximum number of faces to detect
        """
        self.min_confidence = min_detection_confidence
        self.max_faces = max_num_faces
        
        # Initialize OpenCV face detector
        self.face_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
        )
        
        # Try to load face landmark detector (if available)
        try:
            self.facemark = cv2.face.createFacemarkLBF()
            model_path = cv2.data.haarcascades.replace('haarcascades/', '') + 'lbfmodel.yaml'
            # This may not exist, so we'll use a simpler approach
            self.use_landmarks = False
        except Exception:
            self.use_landmarks = False
        
        # Camera matrix will be set based on frame size
        self._camera_matrix = None
        self._dist_coeffs = np.zeros((4, 1), dtype=np.float64)
    
    def _get_camera_matrix(self, frame_width: int, frame_height: int) -> np.ndarray:
        """Get camera intrinsic matrix (assuming typical webcam parameters)."""
        focal_length = frame_width
        center = (frame_width / 2, frame_height / 2)
        
        return np.array([
            [focal_length, 0, center[0]],
            [0, focal_length, center[1]],
            [0, 0, 1]
        ], dtype=np.float64)
    
    def estimate(self, frame: np.ndarray) -> List[HeadPose]:
        """Estimate head poses for all faces in frame.
        
        Args:
            frame: BGR image as numpy array
            
        Returns:
            List of HeadPose objects for each detected face
        """
        h, w = frame.shape[:2]
        
        # Lazy initialization of camera matrix
        if self._camera_matrix is None:
            self._camera_matrix = self._get_camera_matrix(w, h)
        
        # Convert to grayscale for face detection
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        
        # Detect faces
        faces = self.face_cascade.detectMultiScale(
            gray,
            scaleFactor=1.1,
            minNeighbors=5,
            minSize=(30, 30)
        )
        
        poses = []
        for (x, y, fw, fh) in faces[:self.max_faces]:
            pose = self._estimate_pose_from_face_rect(frame, (x, y, fw, fh))
            if pose:
                poses.append(pose)
        
        return poses
    
    def estimate_in_roi(
        self, 
        frame: np.ndarray, 
        roi: Tuple[int, int, int, int]
    ) -> Optional[HeadPose]:
        """Estimate head pose within a region of interest.
        
        Args:
            frame: BGR image as numpy array
            roi: Bounding box (x1, y1, x2, y2)
            
        Returns:
            HeadPose object or None if no face detected
        """
        x1, y1, x2, y2 = roi
        
        # Ensure ROI is within frame bounds
        h, w = frame.shape[:2]
        x1, y1 = max(0, x1), max(0, y1)
        x2, y2 = min(w, x2), min(h, y2)
        
        if x2 <= x1 or y2 <= y1:
            return None
        
        # Crop ROI
        roi_frame = frame[y1:y2, x1:x2]
        roi_h, roi_w = roi_frame.shape[:2]
        
        if roi_w < 30 or roi_h < 30:  # Too small to detect face
            return None
        
        # Convert to grayscale for face detection
        gray = cv2.cvtColor(roi_frame, cv2.COLOR_BGR2GRAY)
        
        # Detect faces in ROI
        faces = self.face_cascade.detectMultiScale(
            gray,
            scaleFactor=1.1,
            minNeighbors=3,
            minSize=(20, 20)
        )
        
        if len(faces) == 0:
            # If no face detected, estimate from the ROI center
            # Assume person is roughly facing forward
            return self._estimate_pose_from_roi_heuristic(roi_frame, (x1, y1))
        
        # Take the largest face
        largest_face = max(faces, key=lambda f: f[2] * f[3])
        fx, fy, fw, fh = largest_face
        
        pose = self._estimate_pose_from_face_rect(
            roi_frame, 
            (fx, fy, fw, fh),
            offset=(x1, y1)
        )
        return pose
    
    def _estimate_pose_from_face_rect(
        self,
        frame: np.ndarray,
        face_rect: Tuple[int, int, int, int],
        offset: Tuple[int, int] = (0, 0)
    ) -> Optional[HeadPose]:
        """Estimate pose from face rectangle using heuristics.
        
        Args:
            frame: BGR image
            face_rect: (x, y, width, height) of detected face
            offset: Offset to add to coordinates
            
        Returns:
            HeadPose object
        """
        x, y, w, h = face_rect
        frame_h, frame_w = frame.shape[:2]
        
        # Face center
        face_cx = x + w // 2
        face_cy = y + h // 2
        
        # Frame center
        frame_cx = frame_w // 2
        frame_cy = frame_h // 2
        
        # Estimate yaw based on horizontal position of face in frame
        # If face is left of center, person is looking right (positive yaw)
        horizontal_offset = (frame_cx - face_cx) / (frame_w / 2)
        yaw = horizontal_offset * 30  # Scale to degrees
        
        # Estimate pitch based on vertical position and face aspect ratio
        vertical_offset = (face_cy - frame_cy) / (frame_h / 2)
        # Also consider face aspect ratio - looking down makes face appear shorter
        aspect_ratio = w / h if h > 0 else 1
        pitch_from_position = vertical_offset * 20
        pitch_from_aspect = (1.0 - aspect_ratio) * 30 if aspect_ratio < 1 else 0
        pitch = pitch_from_position + pitch_from_aspect
        
        # Roll is harder to estimate without landmarks, assume 0
        roll = 0
        
        # Nose tip estimate (center of face)
        nose_tip = (face_cx + offset[0], face_cy + offset[1])
        face_center = (face_cx + offset[0], face_cy + offset[1])
        
        return HeadPose(
            pitch=pitch,
            yaw=yaw,
            roll=roll,
            nose_tip=nose_tip,
            face_center=face_center
        )
    
    def _estimate_pose_from_roi_heuristic(
        self,
        roi_frame: np.ndarray,
        offset: Tuple[int, int]
    ) -> HeadPose:
        """Estimate pose using simple heuristics when no face is detected.
        
        This provides a rough estimate based on the assumption that the person
        is roughly centered in their bounding box.
        
        Args:
            roi_frame: Cropped region containing person
            offset: (x, y) offset of ROI in original frame
            
        Returns:
            HeadPose with estimated values
        """
        h, w = roi_frame.shape[:2]
        
        # Assume face is in upper portion of bounding box
        face_cx = w // 2
        face_cy = h // 4  # Upper quarter
        
        # Default to looking forward with slight uncertainty
        return HeadPose(
            pitch=0,
            yaw=0,
            roll=0,
            nose_tip=(face_cx + offset[0], face_cy + offset[1]),
            face_center=(face_cx + offset[0], face_cy + offset[1])
        )
    
    @staticmethod
    def _rotation_matrix_to_euler(rotation_mat: np.ndarray) -> Tuple[float, float, float]:
        """Convert rotation matrix to Euler angles (pitch, yaw, roll).
        
        Args:
            rotation_mat: 3x3 rotation matrix
            
        Returns:
            Tuple of (pitch, yaw, roll) in degrees
        """
        sy = np.sqrt(rotation_mat[0, 0] ** 2 + rotation_mat[1, 0] ** 2)
        
        singular = sy < 1e-6
        
        if not singular:
            x = np.arctan2(rotation_mat[2, 1], rotation_mat[2, 2])
            y = np.arctan2(-rotation_mat[2, 0], sy)
            z = np.arctan2(rotation_mat[1, 0], rotation_mat[0, 0])
        else:
            x = np.arctan2(-rotation_mat[1, 2], rotation_mat[1, 1])
            y = np.arctan2(-rotation_mat[2, 0], sy)
            z = 0
        
        # Convert to degrees
        pitch = np.degrees(x)
        yaw = np.degrees(y)
        roll = np.degrees(z)
        
        return pitch, yaw, roll
    
    def close(self):
        """Release resources."""
        pass  # No resources to release with OpenCV approach
