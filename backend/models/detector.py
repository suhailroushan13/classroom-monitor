"""YOLOv8 person and object detection module."""

import numpy as np
from dataclasses import dataclass
from typing import List, Tuple
from ultralytics import YOLO

from config import settings


@dataclass
class Detection:
    """Represents a single detection result."""
    bbox: Tuple[int, int, int, int]  # x1, y1, x2, y2
    confidence: float
    class_id: int
    class_name: str
    
    @property
    def center(self) -> Tuple[int, int]:
        """Get center point of bounding box."""
        x1, y1, x2, y2 = self.bbox
        return ((x1 + x2) // 2, (y1 + y2) // 2)
    
    @property
    def width(self) -> int:
        """Get width of bounding box."""
        return self.bbox[2] - self.bbox[0]
    
    @property
    def height(self) -> int:
        """Get height of bounding box."""
        return self.bbox[3] - self.bbox[1]
    
    @property
    def area(self) -> int:
        """Get area of bounding box."""
        return self.width * self.height


class PersonDetector:
    """YOLOv8-based person and object detector."""
    
    # COCO class IDs we care about
    PERSON_CLASS_ID = 0
    CELL_PHONE_CLASS_ID = 67
    LAPTOP_CLASS_ID = 63
    BOOK_CLASS_ID = 73
    
    RELEVANT_CLASSES = {
        PERSON_CLASS_ID: "person",
        CELL_PHONE_CLASS_ID: "cell phone",
        LAPTOP_CLASS_ID: "laptop",
        BOOK_CLASS_ID: "book",
    }
    
    def __init__(self, model_path: str = None):
        """Initialize the detector with YOLOv8 model.
        
        Args:
            model_path: Path to YOLO model weights. Defaults to yolov8n.pt
        """
        model_path = model_path or settings.yolo_model
        self.model = YOLO(model_path)
        self.confidence_threshold = settings.confidence_threshold
        self.iou_threshold = settings.iou_threshold
        
    def detect(self, frame: np.ndarray) -> Tuple[List[Detection], List[Detection]]:
        """Detect persons and objects in a frame.
        
        Args:
            frame: BGR image as numpy array
            
        Returns:
            Tuple of (person_detections, object_detections)
        """
        # Run inference
        results = self.model(
            frame,
            conf=self.confidence_threshold,
            iou=self.iou_threshold,
            classes=list(self.RELEVANT_CLASSES.keys()),
            verbose=False
        )
        
        persons = []
        objects = []
        
        for result in results:
            boxes = result.boxes
            if boxes is None:
                continue
                
            for i in range(len(boxes)):
                # Get bounding box coordinates
                xyxy = boxes.xyxy[i].cpu().numpy().astype(int)
                conf = float(boxes.conf[i].cpu().numpy())
                cls_id = int(boxes.cls[i].cpu().numpy())
                
                detection = Detection(
                    bbox=tuple(xyxy),
                    confidence=conf,
                    class_id=cls_id,
                    class_name=self.RELEVANT_CLASSES.get(cls_id, "unknown")
                )
                
                if cls_id == self.PERSON_CLASS_ID:
                    persons.append(detection)
                else:
                    objects.append(detection)
        
        return persons, objects
    
    def detect_persons_only(self, frame: np.ndarray) -> List[Detection]:
        """Detect only persons in a frame.
        
        Args:
            frame: BGR image as numpy array
            
        Returns:
            List of person detections
        """
        results = self.model(
            frame,
            conf=self.confidence_threshold,
            iou=self.iou_threshold,
            classes=[self.PERSON_CLASS_ID],
            verbose=False
        )
        
        persons = []
        for result in results:
            boxes = result.boxes
            if boxes is None:
                continue
                
            for i in range(len(boxes)):
                xyxy = boxes.xyxy[i].cpu().numpy().astype(int)
                conf = float(boxes.conf[i].cpu().numpy())
                
                detection = Detection(
                    bbox=tuple(xyxy),
                    confidence=conf,
                    class_id=self.PERSON_CLASS_ID,
                    class_name="person"
                )
                persons.append(detection)
        
        return persons
    
    @staticmethod
    def is_phone_near_person(
        person: Detection, 
        phone: Detection, 
        threshold: float = 0.5
    ) -> bool:
        """Check if a phone detection is near/within a person's bounding box.
        
        Args:
            person: Person detection
            phone: Phone detection
            threshold: Overlap threshold (0-1)
            
        Returns:
            True if phone is near person
        """
        px1, py1, px2, py2 = person.bbox
        ox1, oy1, ox2, oy2 = phone.bbox
        
        # Calculate intersection
        ix1 = max(px1, ox1)
        iy1 = max(py1, oy1)
        ix2 = min(px2, ox2)
        iy2 = min(py2, oy2)
        
        if ix1 >= ix2 or iy1 >= iy2:
            return False
            
        intersection = (ix2 - ix1) * (iy2 - iy1)
        phone_area = phone.area
        
        # Check if significant portion of phone is within person bbox
        return (intersection / phone_area) > threshold if phone_area > 0 else False
