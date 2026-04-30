"""
Configuration settings for the Smart Parking System.
Environment variables can be used to override defaults.
"""

from pydantic_settings import BaseSettings
from typing import Optional
import os


class Settings(BaseSettings):
    """Application settings with environment variable support."""
    
    # Application
    APP_NAME: str = "Smart Parking System"
    DEBUG: bool = True
    LOG_LEVEL: str = "INFO"
    
    # Database
    DATABASE_URL: str = "sqlite:///./data/parking.db"
    DB_ECHO: bool = False
    
    # Camera Settings
    CAMERA_IDS: list = [0, 1, 2, 3]  # Default camera IDs
    CAMERA_RESOLUTION: tuple = (1920, 1080)
    FPS: int = 30
    
    # LPR Settings
    LPR_CONFIDENCE_THRESHOLD: float = 0.7
    OCR_LANGUAGES: list = ["en"]  # Add more as needed
    PLATE_MIN_AREA: int = 1000  # Minimum plate area in pixels
    PLATE_MAX_AREA: int = 10000  # Maximum plate area in pixels
    
    # Security Settings
    FAKE_PLATE_CONFIDENCE_THRESHOLD: float = 0.5
    DUPLICATE_TIME_WINDOW_SECONDS: int = 60  # Time window for duplicate detection
    VEHICLE_SIMILARITY_THRESHOLD: float = 0.85  # For re-identification
    
    # Face Recognition (Optional)
    FACE_RECOGNITION_ENABLED: bool = False
    FACE_DETECTION_THRESHOLD: float = 0.6
    
    # Parking Settings
    TOTAL_PARKING_SPOTS: int = 100
    RESERVED_SPOTS: list = [1, 2, 3, 4, 5]  # Spot numbers
    HANDICAPPED_SPOTS: list = [6, 7, 8]
    
    # Payment Settings
    HOURLY_RATE: float = 5.0  # Currency per hour
    MINIMUM_FEE: float = 2.0
    MAX_DAILY_FEE: float = 50.0
    CURRENCY: str = "USD"
    
    # API Settings
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    API_WORKERS: int = 4
    
    # Model Paths
    YOLO_MODEL_PATH: str = "models/yolov8n.pt"  # YOLOv8 nano for speed
    LPR_MODEL_PATH: Optional[str] = None  # Custom LPR model if available
    FACE_MODEL_PATH: Optional[str] = None
    
    # Alert Settings
    ALERT_WEBHOOK_URL: Optional[str] = None  # For sending alerts
    EMAIL_NOTIFICATIONS: bool = False
    
    class Config:
        env_file = ".env"
        case_sensitive = True


# Global settings instance
settings = Settings()


def get_settings() -> Settings:
    """Get the global settings instance."""
    return settings
"""
Database Module for Smart Parking System.
Handles all database operations with SQLAlchemy ORM.
Supports both SQLite and PostgreSQL.
"""

from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Boolean, ForeignKey, Text, Enum
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship, Session
from sqlalchemy.pool import StaticPool
from datetime import datetime
from typing import Optional, List, Dict, Any
import enum
import os

from config import settings


# Database Base
Base = declarative_base()


# Enums for better data integrity
class EntryStatus(enum.Enum):
    ACTIVE = "active"
    EXITED = "exited"
    OVERSTAY = "overstay"


class AlertType(enum.Enum):
    FAKE_PLATE = "fake_plate"
    DUPLICATE_PLATE = "duplicate_plate"
    SUSPICIOUS_DRIVER = "suspicious_driver"
    UNAUTHORIZED_ACCESS = "unauthorized_access"
    PARKING_VIOLATION = "parking_violation"


class PaymentStatus(enum.Enum):
    PENDING = "pending"
    PAID = "paid"
    FAILED = "failed"


# ==================== Database Models ====================

class Vehicle(Base):
    """Vehicle information table."""
    __tablename__ = "vehicles"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    license_plate = Column(String(20), unique=True, nullable=False, index=True)
    vehicle_type = Column(String(50))  # sedan, SUV, truck, etc.
    color = Column(String(50))
    owner_name = Column(String(100))
    contact_info = Column(String(100))
    registered_date = Column(DateTime, default=datetime.utcnow)
    is_whitelisted = Column(Boolean, default=False)
    is_blacklisted = Column(Boolean, default=False)
    
    # Relationships
    entries = relationship("ParkingEntry", back_populates="vehicle", cascade="all, delete-orphan")
    alerts = relationship("Alert", back_populates="vehicle", cascade="all, delete-orphan")
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "license_plate": self.license_plate,
            "vehicle_type": self.vehicle_type,
            "color": self.color,
            "is_whitelisted": self.is_whitelisted,
            "is_blacklisted": self.is_blacklisted,
            "registered_date": self.registered_date.isoformat() if self.registered_date else None
        }


class ParkingEntry(Base):
    """Parking entry/exit records."""
    __tablename__ = "parking_entries"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    vehicle_id = Column(Integer, ForeignKey("vehicles.id"), nullable=False)
    license_plate = Column(String(20), nullable=False, index=True)
    camera_id = Column(Integer)
    entry_time = Column(DateTime, default=datetime.utcnow, nullable=False)
    exit_time = Column(DateTime)
    parking_spot = Column(Integer)
    status = Column(Enum(EntryStatus), default=EntryStatus.ACTIVE)
    lpr_confidence = Column(Float)
    vehicle_image_path = Column(String(255))
    plate_image_path = Column(String(255))
    
    # Relationships
    vehicle = relationship("Vehicle", back_populates="entries")
    payment = relationship("Payment", back_populates="parking_entry", uselist=False)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "vehicle_id": self.vehicle_id,
            "license_plate": self.license_plate,
            "camera_id": self.camera_id,
            "entry_time": self.entry_time.isoformat() if self.entry_time else None,
            "exit_time": self.exit_time.isoformat() if self.exit_time else None,
            "parking_spot": self.parking_spot,
            "status": self.status.value,
            "lpr_confidence": self.lpr_confidence
        }


class ParkingSpot(Base):
    """Parking spot information."""
    __tablename__ = "parking_spots"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    spot_number = Column(Integer, unique=True, nullable=False)
    is_occupied = Column(Boolean, default=False)
    is_reserved = Column(Boolean, default=False)
    is_handicapped = Column(Boolean, default=False)
    floor_level = Column(Integer, default=1)
    zone = Column(String(10))  # A, B, C, etc.
    current_vehicle_id = Column(Integer, ForeignKey("vehicles.id"))
    occupied_since = Column(DateTime)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "spot_number": self.spot_number,
            "is_occupied": self.is_occupied,
            "is_reserved": self.is_reserved,
            "is_handicapped": self.is_handicapped,
            "floor_level": self.floor_level,
            "zone": self.zone
        }


class Alert(Base):
    """Security alerts log."""
    __tablename__ = "alerts"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    vehicle_id = Column(Integer, ForeignKey("vehicles.id"), nullable=True)
    license_plate = Column(String(20))
    alert_type = Column(Enum(AlertType), nullable=False)
    description = Column(Text)
    severity = Column(String(20))  # low, medium, high, critical
    camera_id = Column(Integer)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    is_resolved = Column(Boolean, default=False)
    resolved_at = Column(DateTime)
    resolved_by = Column(String(100))
    
    # Relationships
    vehicle = relationship("Vehicle", back_populates="alerts")
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "vehicle_id": self.vehicle_id,
            "license_plate": self.license_plate,
            "alert_type": self.alert_type.value,
            "description": self.description,
            "severity": self.severity,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "is_resolved": self.is_resolved
        }


class Payment(Base):
    """Payment records."""
    __tablename__ = "payments"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    parking_entry_id = Column(Integer, ForeignKey("parking_entries.id"), unique=True, nullable=False)
    amount = Column(Float, nullable=False)
    currency = Column(String(3), default="USD")
    payment_method = Column(String(50))  # cash, card, app, etc.
    status = Column(Enum(PaymentStatus), default=PaymentStatus.PENDING)
    transaction_id = Column(String(100))
    created_at = Column(DateTime, default=datetime.utcnow)
    paid_at = Column(DateTime)
    
    # Relationships
    parking_entry = relationship("ParkingEntry", back_populates="payment")
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "parking_entry_id": self.parking_entry_id,
            "amount": self.amount,
            "currency": self.currency,
            "status": self.status.value,
            "paid_at": self.paid_at.isoformat() if self.paid_at else None
        }


class VehicleAppearance(Base):
    """Vehicle appearance features for re-identification."""
    __tablename__ = "vehicle_appearances"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    vehicle_id = Column(Integer, ForeignKey("vehicles.id"), nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow)
    camera_id = Column(Integer)
    color_histogram = Column(Text)  # JSON string of histogram data
    vehicle_features = Column(Text)  # JSON string of detected features
    embedding = Column(Text)  # JSON string of neural network embedding
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "vehicle_id": self.vehicle_id,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "camera_id": self.camera_id
        }


# ==================== Database Manager ====================

class DatabaseManager:
    """
    Manages database connections and operations.
    Thread-safe session management.
    """
    
    def __init__(self, database_url: str = None):
        """Initialize database connection."""
        self.database_url = database_url or settings.DATABASE_URL
        
        # Create engine with appropriate settings
        if self.database_url.startswith("sqlite"):
            self.engine = create_engine(
                self.database_url,
                connect_args={"check_same_thread": False},
                poolclass=StaticPool,
                echo=settings.DB_ECHO
            )
        else:
            self.engine = create_engine(
                self.database_url,
                pool_pre_ping=True,
                echo=settings.DB_ECHO
            )
        
        # Create session factory
        SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)
        self.SessionLocal = SessionLocal
        
        # Create tables
        Base.metadata.create_all(bind=self.engine)
    
    def get_session(self) -> Session:
        """Get a new database session."""
        return self.SessionLocal()
    
    def close_session(self, session: Session):
        """Close a database session."""
        session.close()
    
    def initialize_db(self):
        """Initialize database with default data."""
        session = self.get_session()
        try:
            # Create default parking spots if none exist
            existing_spots = session.query(ParkingSpot).count()
            if existing_spots == 0:
                spots = []
                for i in range(1, settings.TOTAL_PARKING_SPOTS + 1):
                    spot = ParkingSpot(
                        spot_number=i,
                        is_reserved=i in settings.RESERVED_SPOTS,
                        is_handicapped=i in settings.HANDICAPPED_SPOTS,
                        zone=chr(65 + (i // 10) % 26),  # A, B, C...
                        floor_level=(i // 20) + 1
                    )
                    spots.append(spot)
                session.bulk_save_objects(spots)
                session.commit()
                print(f"Created {len(spots)} parking spots")
        except Exception as e:
            session.rollback()
            print(f"Error initializing database: {e}")
        finally:
            self.close_session(session)


# Global database instance
_db_manager: Optional[DatabaseManager] = None


def get_db_manager() -> DatabaseManager:
    """Get or create the global database manager."""
    global _db_manager
    if _db_manager is None:
        _db_manager = DatabaseManager()
        _db_manager.initialize_db()
    return _db_manager


def get_db() -> Session:
    """
    Dependency for FastAPI to get database session.
    Usage: db: Session = Depends(get_db)
    """
    db = get_db_manager().get_session()
    try:
        yield db
    finally:
        db.close()


# Convenience functions for common operations
def create_vehicle(db: Session, license_plate: str, **kwargs) -> Vehicle:
    """Create a new vehicle record."""
    vehicle = Vehicle(license_plate=license_plate, **kwargs)
    db.add(vehicle)
    db.commit()
    db.refresh(vehicle)
    return vehicle


def create_parking_entry(
    db: Session, 
    vehicle_id: int, 
    license_plate: str, 
    camera_id: int = 0,
    parking_spot: int = None,
    lpr_confidence: float = None,
    vehicle_image_path: str = None,
    plate_image_path: str = None
) -> ParkingEntry:
    """Create a new parking entry."""
    entry = ParkingEntry(
        vehicle_id=vehicle_id,
        license_plate=license_plate,
        camera_id=camera_id,
        parking_spot=parking_spot,
        lpr_confidence=lpr_confidence,
        vehicle_image_path=vehicle_image_path,
        plate_image_path=plate_image_path
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


def create_alert(
    db: Session,
    alert_type: AlertType,
    license_plate: str = None,
    vehicle_id: int = None,
    description: str = None,
    severity: str = "medium",
    camera_id: int = None
) -> Alert:
    """Create a security alert."""
    alert = Alert(
        vehicle_id=vehicle_id,
        license_plate=license_plate,
        alert_type=alert_type,
        description=description,
        severity=severity,
        camera_id=camera_id
    )
    db.add(alert)
    db.commit()
    db.refresh(alert)
    return alert


def get_active_entries(db: Session) -> List[ParkingEntry]:
    """Get all active parking entries."""
    return db.query(ParkingEntry).filter(
        ParkingEntry.status == EntryStatus.ACTIVE
    ).all()


def get_vehicle_by_plate(db: Session, license_plate: str) -> Optional[Vehicle]:
    """Get vehicle by license plate."""
    return db.query(Vehicle).filter(
        Vehicle.license_plate == license_plate
    ).first()


def get_available_spots(db: Session) -> List[ParkingSpot]:
    """Get all available parking spots."""
    return db.query(ParkingSpot).filter(
        ParkingSpot.is_occupied == False
    ).all()
"""
License Plate Recognition (LPR) Module.
Detects and reads vehicle license plates using camera input.
Uses YOLO for vehicle/plate detection and EasyOCR for text recognition.
"""

import cv2
import numpy as np
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime
import os
from loguru import logger

from config import settings


class LPRModule:
    """
    License Plate Recognition module.
    Handles plate detection, OCR, and result processing.
    """
    
    def __init__(self, use_yolo: bool = True, use_easyocr: bool = True):
        """
        Initialize LPR module.
        
        Args:
            use_yolo: Use YOLO for plate detection
            use_easyocr: Use EasyOCR for text recognition
        """
        self.use_yolo = use_yolo
        self.use_easyocr = use_easyocr
        self.confidence_threshold = settings.LPR_CONFIDENCE_THRESHOLD
        
        # Initialize YOLO model for vehicle/plate detection
        self.yolo_model = None
        if use_yolo:
            try:
                from ultralytics import YOLO
                # Use YOLOv8 nano for speed (can be changed to larger model)
                model_path = settings.YOLO_MODEL_PATH
                if os.path.exists(model_path):
                    self.yolo_model = YOLO(model_path)
                else:
                    # Download default model
                    self.yolo_model = YOLO('yolov8n.pt')
                    logger.info("YOLO model loaded successfully")
            except Exception as e:
                logger.warning(f"Failed to load YOLO model: {e}. Will use fallback detection.")
                self.use_yolo = False
        
        # Initialize EasyOCR for text recognition
        self.ocr_reader = None
        if use_easyocr:
            try:
                import easyocr
                self.ocr_reader = easyocr.Reader(
                    settings.OCR_LANGUAGES,
                    gpu=False,  # Set to True if GPU available
                    verbose=False
                )
                logger.info("EasyOCR initialized successfully")
            except Exception as e:
                logger.warning(f"Failed to initialize EasyOCR: {e}")
                self.use_easyocr = False
        
        logger.info(f"LPR Module initialized - YOLO: {use_yolo}, EasyOCR: {use_easyocr}")
    
    def detect_plates(self, image: np.ndarray) -> List[Dict[str, Any]]:
        """
        Detect license plates in an image.
        
        Args:
            image: Input image (BGR format from OpenCV)
            
        Returns:
            List of detected plates with bounding boxes and confidence
        """
        plates = []
        
        if self.use_yolo and self.yolo_model is not None:
            # Use YOLO for plate detection
            results = self.yolo_model(image, verbose=False)
            
            for result in results:
                boxes = result.boxes
                if boxes is not None:
                    for i, box in enumerate(boxes):
                        # Get class and confidence
                        cls = int(box.cls[0])
                        conf = float(box.conf[0])
                        
                        # Check if this is a vehicle or plate (adjust class IDs as needed)
                        # For now, we'll detect vehicles and extract plate regions
                        if conf >= self.confidence_threshold:
                            # Get bounding box
                            x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
                            
                            plates.append({
                                'bbox': (x1, y1, x2, y2),
                                'confidence': conf,
                                'class_id': cls,
                                'type': 'vehicle'  # Will refine this
                            })
        else:
            # Fallback: Simple contour-based plate detection
            plates = self._detect_plates_contours(image)
        
        return plates
    
    def _detect_plates_contours(self, image: np.ndarray) -> List[Dict[str, Any]]:
        """
        Fallback plate detection using contours.
        Less accurate but doesn't require deep learning models.
        """
        plates = []
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        
        # Apply Gaussian blur
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        
        # Edge detection
        edges = cv2.Canny(blurred, 50, 150)
        
        # Morphological operations to connect edges
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (17, 5))
        closed = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel)
        
        # Find contours
        contours, _ = cv2.findContours(closed.copy(), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        for contour in contours:
            # Approximate the contour
            perimeter = cv2.arcLength(contour, True)
            approx = cv2.approxPolyDP(contour, 0.02 * perimeter, True)
            
            # Filter by area and shape
            area = cv2.contourArea(contour)
            if settings.PLATE_MIN_AREA <= area <= settings.PLATE_MAX_AREA:
                if len(approx) == 4:  # Rectangular shape
                    x, y, w, h = cv2.boundingRect(approx)
                    
                    # Aspect ratio check (plates are typically wider than tall)
                    aspect_ratio = w / float(h)
                    if 2.0 <= aspect_ratio <= 6.0:
                        plates.append({
                            'bbox': (x, y, x + w, y + h),
                            'confidence': 0.7,  # Default confidence for contour detection
                            'class_id': 0,
                            'type': 'plate'
                        })
        
        return plates
    
    def recognize_plate(self, image: np.ndarray, bbox: Tuple[int, int, int, int]) -> Dict[str, Any]:
        """
        Recognize text on a license plate.
        
        Args:
            image: Full image
            bbox: Bounding box (x1, y1, x2, y2)
            
        Returns:
            Dictionary with plate text and confidence
        """
        x1, y1, x2, y2 = bbox
        
        # Extract plate region
        plate_roi = image[y1:y2, x1:x2]
        
        if plate_roi.size == 0:
            return {'text': '', 'confidence': 0.0, 'bbox': bbox}
        
        # Preprocess plate image for better OCR
        plate_processed = self._preprocess_plate(plate_roi)
        
        # Perform OCR
        plate_text = ""
        ocr_confidence = 0.0
        
        if self.use_easyocr and self.ocr_reader is not None:
            try:
                results = self.ocr_reader.readtext(plate_processed, detail=1)
                
                if results:
                    # Get the best result
                    best_result = max(results, key=lambda x: x[2])
                    plate_text = best_result[1]
                    ocr_confidence = best_result[2]
            except Exception as e:
                logger.error(f"OCR failed: {e}")
        else:
            # Fallback: Use Tesseract if available
            try:
                import pytesseract
                plate_text = pytesseract.image_to_string(
                    plate_processed,
                    config='--psm 8 --oem 3 -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
                ).strip()
                ocr_confidence = 0.5  # Default confidence
            except Exception as e:
                logger.warning(f"Tesseract OCR failed: {e}")
        
        # Clean plate text
        plate_text = self._clean_plate_text(plate_text)
        
        return {
            'text': plate_text,
            'confidence': ocr_confidence,
            'bbox': bbox,
            'plate_image': plate_processed
        }
    
    def _preprocess_plate(self, plate_image: np.ndarray) -> np.ndarray:
        """
        Preprocess plate image for better OCR accuracy.
        """
        # Convert to grayscale if needed
        if len(plate_image.shape) == 3:
            gray = cv2.cvtColor(plate_image, cv2.COLOR_BGR2GRAY)
        else:
            gray = plate_image
        
        # Apply adaptive thresholding
        thresh = cv2.adaptiveThreshold(
            gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2
        )
        
        # Denoise
        denoised = cv2.fastNlMeansDenoising(thresh, None, 10, 7, 21)
        
        # Resize for better OCR (optional)
        height, width = denoised.shape
        new_size = (width * 2, height * 2)
        resized = cv2.resize(denoised, new_size, interpolation=cv2.INTER_CUBIC)
        
        return resized
    
    def _clean_plate_text(self, text: str) -> str:
        """
        Clean and validate plate text.
        Removes special characters and normalizes format.
        """
        # Remove special characters and spaces
        cleaned = ''.join(c for c in text.upper() if c.isalnum())
        
        # Limit length (typical plates are 6-8 characters)
        if len(cleaned) > 10:
            cleaned = cleaned[:10]
        
        return cleaned
    
    def process_frame(self, frame: np.ndarray, camera_id: int = 0) -> List[Dict[str, Any]]:
        """
        Process a single video frame for license plate recognition.
        
        Args:
            frame: Video frame (BGR format)
            camera_id: ID of the camera
            
        Returns:
            List of recognized plates with all information
        """
        results = []
        
        # Detect plates/vehicles
        detections = self.detect_plates(frame)
        
        for detection in detections:
            bbox = detection['bbox']
            
            # Recognize plate text
            ocr_result = self.recognize_plate(frame, bbox)
            
            if ocr_result['text'] and ocr_result['confidence'] >= self.confidence_threshold:
                result = {
                    'license_plate': ocr_result['text'],
                    'confidence': ocr_result['confidence'],
                    'bbox': bbox,
                    'camera_id': camera_id,
                    'timestamp': datetime.utcnow().isoformat(),
                    'vehicle_type': detection.get('type', 'unknown'),
                    'detection_confidence': detection['confidence']
                }
                results.append(result)
        
        return results
    
    def process_image_file(self, image_path: str, camera_id: int = 0) -> List[Dict[str, Any]]:
        """
        Process an image file for license plate recognition.
        
        Args:
            image_path: Path to the image file
            camera_id: ID of the camera
            
        Returns:
            List of recognized plates
        """
        frame = cv2.imread(image_path)
        if frame is None:
            logger.error(f"Failed to load image: {image_path}")
            return []
        
        return self.process_frame(frame, camera_id)
    
    def draw_results(self, frame: np.ndarray, results: List[Dict[str, Any]]) -> np.ndarray:
        """
        Draw detection results on the frame for visualization.
        
        Args:
            frame: Input frame
            results: List of recognition results
            
        Returns:
            Frame with drawn results
        """
        output = frame.copy()
        
        for result in results:
            bbox = result['bbox']
            plate_text = result['license_plate']
            confidence = result['confidence']
            
            # Draw bounding box
            x1, y1, x2, y2 = bbox
            color = (0, 255, 0) if confidence >= 0.8 else (0, 255, 255)
            cv2.rectangle(output, (x1, y1), (x2, y2), color, 2)
            
            # Draw label
            label = f"{plate_text}: {confidence:.2f}"
            cv2.putText(output, label, (x1, y1 - 10),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
        
        return output


# Global LPR instance
_lpr_instance: Optional[LPRModule] = None


def get_lpr_module() -> LPRModule:
    """Get or create the global LPR module instance."""
    global _lpr_instance
    if _lpr_instance is None:
        _lpr_instance = LPRModule()
    return _lpr_instance
"""
Security Module for Smart Parking System.
Implements advanced security features:
- Fake plate detection
- Duplicate plate detection
- Vehicle re-identification
- Facial recognition (optional)
"""

import cv2
import numpy as np
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime, timedelta
from loguru import logger
import json

from config import settings
from modules.database_module import (
    DatabaseManager, get_db_manager, Alert, AlertType, 
    Vehicle, ParkingEntry, VehicleAppearance, EntryStatus
)


class SecurityModule:
    """
    Security module for detecting suspicious activities.
    """
    
    def __init__(self, db_manager: DatabaseManager = None):
        """
        Initialize security module.
        
        Args:
            db_manager: Database manager instance
        """
        self.db_manager = db_manager or get_db_manager()
        self.fake_plate_threshold = settings.FAKE_PLATE_CONFIDENCE_THRESHOLD
        self.duplicate_time_window = settings.DUPLICATE_TIME_WINDOW_SECONDS
        self.vehicle_similarity_threshold = settings.VEHICLE_SIMILARITY_THRESHOLD
        self.face_recognition_enabled = settings.FACE_RECOGNITION_ENABLED
        
        # Initialize face recognition if enabled
        self.face_recognizer = None
        if self.face_recognition_enabled:
            try:
                import face_recognition
                self.face_recognizer = face_recognition
                logger.info("Face recognition initialized")
            except Exception as e:
                logger.warning(f"Face recognition not available: {e}")
                self.face_recognition_enabled = False
        
        logger.info("Security Module initialized")
    
    def detect_fake_plate(
        self, 
        plate_text: str, 
        ocr_confidence: float,
        detection_confidence: float,
        plate_image: np.ndarray = None
    ) -> Dict[str, Any]:
        """
        Detect potentially fake or manipulated license plates.
        
        Args:
            plate_text: Recognized plate text
            ocr_confidence: OCR confidence score
            detection_confidence: Plate detection confidence
            plate_image: Plate region image (optional)
            
        Returns:
            Dictionary with fake plate analysis results
        """
        result = {
            'is_suspicious': False,
            'risk_score': 0.0,
            'reasons': [],
            'details': {}
        }
        
        # Check 1: Low OCR confidence
        if ocr_confidence < self.fake_plate_threshold:
            result['risk_score'] += 0.3
            result['reasons'].append('Low OCR confidence')
        
        # Check 2: Low detection confidence
        if detection_confidence < self.fake_plate_threshold:
            result['risk_score'] += 0.2
            result['reasons'].append('Low detection confidence')
        
        # Check 3: Invalid plate format
        if not self._validate_plate_format(plate_text):
            result['risk_score'] += 0.3
            result['reasons'].append('Invalid plate format')
        
        # Check 4: Suspicious characters or patterns
        if self._has_suspicious_pattern(plate_text):
            result['risk_score'] += 0.2
            result['reasons'].append('Suspicious pattern detected')
        
        # Check 5: Image quality analysis (if plate image provided)
        if plate_image is not None:
            quality_score = self._analyze_plate_quality(plate_image)
            if quality_score < 0.5:
                result['risk_score'] += 0.2
                result['reasons'].append('Poor plate image quality')
            result['details']['quality_score'] = quality_score
        
        # Normalize risk score
        result['risk_score'] = min(result['risk_score'], 1.0)
        
        # Determine if suspicious
        if result['risk_score'] >= 0.5:
            result['is_suspicious'] = True
        
        result['details']['ocr_confidence'] = ocr_confidence
        result['details']['detection_confidence'] = detection_confidence
        
        return result
    
    def _validate_plate_format(self, plate_text: str) -> bool:
        """
        Validate plate text format.
        Basic validation - can be customized per region.
        """
        if not plate_text or len(plate_text) < 4:
            return False
        
        # Check if plate contains mostly alphanumeric characters
        alnum_count = sum(c.isalnum() for c in plate_text)
        if alnum_count / len(plate_text) < 0.8:
            return False
        
        return True
    
    def _has_suspicious_pattern(self, plate_text: str) -> bool:
        """
        Check for suspicious patterns in plate text.
        """
        # Check for repeated characters (e.g., AAAA, 0000)
        if len(set(plate_text)) < len(plate_text) // 2:
            return True
        
        # Check for sequential patterns (e.g., 1234, ABCD)
        if plate_text.isalpha() or plate_text.isdigit():
            if len(plate_text) >= 4:
                is_sequential = True
                for i in range(len(plate_text) - 1):
                    if ord(plate_text[i+1]) - ord(plate_text[i]) != 1:
                        is_sequential = False
                        break
                if is_sequential:
                    return True
        
        return False
    
    def _analyze_plate_quality(self, plate_image: np.ndarray) -> float:
        """
        Analyze plate image quality.
        Returns a score between 0 and 1.
        """
        if plate_image is None or plate_image.size == 0:
            return 0.0
        
        # Convert to grayscale
        if len(plate_image.shape) == 3:
            gray = cv2.cvtColor(plate_image, cv2.COLOR_BGR2GRAY)
        else:
            gray = plate_image
        
        # Calculate sharpness (variance of Laplacian)
        laplacian_var = cv2.Laplacian(gray, cv2.CV_64F).var()
        sharpness_score = min(laplacian_var / 500.0, 1.0)
        
        # Calculate contrast
        mean, std = cv2.meanStdDev(gray)
        contrast_score = min(std[0][0] / 50.0, 1.0)
        
        # Combined quality score
        quality_score = (sharpness_score + contrast_score) / 2.0
        
        return quality_score
    
    def detect_duplicate_plate(
        self,
        license_plate: str,
        camera_id: int,
        timestamp: datetime = None,
        vehicle_features: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """
        Detect if the same plate is being used by different vehicles.
        
        Args:
            license_plate: License plate number
            camera_id: Camera ID where plate was detected
            timestamp: Detection timestamp
            vehicle_features: Detected vehicle features (color, type, etc.)
            
        Returns:
            Dictionary with duplicate detection results
        """
        result = {
            'is_duplicate': False,
            'confidence': 0.0,
            'conflicting_entries': [],
            'reasons': []
        }
        
        if timestamp is None:
            timestamp = datetime.utcnow()
        
        session = self.db_manager.get_session()
        try:
            # Find recent active entries with the same plate
            time_threshold = timestamp - timedelta(seconds=self.duplicate_time_window)
            
            recent_entries = session.query(ParkingEntry).filter(
                ParkingEntry.license_plate == license_plate,
                ParkingEntry.status == EntryStatus.ACTIVE,
                ParkingEntry.entry_time >= time_threshold
            ).all()
            
            if not recent_entries:
                return result
            
            # Check for conflicts
            for entry in recent_entries:
                conflict = {
                    'entry_id': entry.id,
                    'camera_id': entry.camera_id,
                    'entry_time': entry.entry_time.isoformat(),
                    'conflict_reasons': []
                }
                
                # Check 1: Different camera at similar time
                if entry.camera_id != camera_id:
                    time_diff = abs((timestamp - entry.entry_time).total_seconds())
                    if time_diff < 30:  # Less than 30 seconds apart
                        conflict['conflict_reasons'].append(
                            f'Different camera ({entry.camera_id}) within {time_diff}s'
                        )
                
                # Check 2: Vehicle appearance mismatch
                if vehicle_features and entry.vehicle_id:
                    vehicle = session.query(Vehicle).get(entry.vehicle_id)
                    if vehicle:
                        # Compare vehicle color
                        if vehicle_features.get('color') and vehicle.color:
                            if vehicle_features['color'].lower() != vehicle.color.lower():
                                conflict['conflict_reasons'].append(
                                    f'Color mismatch: {vehicle.color} vs {vehicle_features["color"]}'
                                )
                        
                        # Compare vehicle type
                        if vehicle_features.get('type') and vehicle.vehicle_type:
                            if vehicle_features['type'].lower() != vehicle.vehicle_type.lower():
                                conflict['conflict_reasons'].append(
                                    f'Type mismatch: {vehicle.vehicle_type} vs {vehicle_features["type"]}'
                                )
                
                if conflict['conflict_reasons']:
                    result['conflicting_entries'].append(conflict)
            
            # Determine if duplicate
            if result['conflicting_entries']:
                result['is_duplicate'] = True
                result['confidence'] = min(
                    len(result['conflicting_entries']) * 0.5,
                    1.0
                )
                for conflict in result['conflicting_entries']:
                    result['reasons'].extend(conflict['conflict_reasons'])
        
        except Exception as e:
            logger.error(f"Duplicate detection error: {e}")
        finally:
            self.db_manager.close_session(session)
        
        return result
    
    def extract_vehicle_features(
        self, 
        vehicle_image: np.ndarray
    ) -> Dict[str, Any]:
        """
        Extract vehicle features for re-identification.
        
        Args:
            vehicle_image: Image of the vehicle
            
        Returns:
            Dictionary with vehicle features
        """
        features = {
            'color': None,
            'color_histogram': None,
            'type': None,
            'embedding': None
        }
        
        if vehicle_image is None or vehicle_image.size == 0:
            return features
        
        # Extract dominant color
        features['color'] = self._extract_dominant_color(vehicle_image)
        
        # Extract color histogram
        features['color_histogram'] = self._extract_color_histogram(vehicle_image)
        
        # Extract deep learning embedding (if model available)
        # This would use a ReID model in production
        features['embedding'] = self._extract_vehicle_embedding(vehicle_image)
        
        return features
    
    def _extract_dominant_color(self, image: np.ndarray) -> str:
        """Extract dominant color from vehicle image."""
        # Convert to HSV
        hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
        
        # Define range of colors
        color_ranges = {
            'red': ([0, 70, 50], [10, 255, 255]),
            'blue': ([100, 70, 50], [130, 255, 255]),
            'green': ([40, 70, 50], [80, 255, 255]),
            'yellow': ([20, 70, 50], [35, 255, 255]),
            'white': ([0, 0, 200], [180, 20, 255]),
            'black': ([0, 0, 0], [180, 255, 50]),
            'silver': ([0, 0, 150], [180, 50, 200])
        }
        
        # Count pixels in each color range
        max_count = 0
        dominant_color = 'unknown'
        
        for color, (lower, upper) in color_ranges.items():
            mask = cv2.inRange(hsv, np.array(lower), np.array(upper))
            count = cv2.countNonZero(mask)
            if count > max_count:
                max_count = count
                dominant_color = color
        
        return dominant_color
    
    def _extract_color_histogram(self, image: np.ndarray) -> List[float]:
        """Extract color histogram from vehicle image."""
        # Convert to HSV
        hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
        
        # Calculate histogram
        hist = cv2.calcHist([hsv], [0, 1], None, [50, 60], [0, 180, 0, 256])
        hist = cv2.normalize(hist, hist).flatten()
        
        return hist.tolist()
    
    def _extract_vehicle_embedding(self, image: np.ndarray) -> Optional[List[float]]:
        """
        Extract vehicle embedding for re-identification.
        In production, this would use a trained ReID model.
        """
        # Simplified version using image statistics
        # Replace with actual ReID model in production
        try:
            # Resize to fixed size
            resized = cv2.resize(image, (64, 64))
            
            # Flatten and normalize
            embedding = resized.flatten().astype(float)
            embedding = embedding / np.max(embedding)
            
            return embedding.tolist()[:100]  # Limit size
        except Exception as e:
            logger.error(f"Embedding extraction error: {e}")
            return None
    
    def compare_vehicles(
        self,
        features1: Dict[str, Any],
        features2: Dict[str, Any]
    ) -> float:
        """
        Compare two vehicle feature sets.
        
        Args:
            features1: First vehicle features
            features2: Second vehicle features
            
        Returns:
            Similarity score (0-1)
        """
        similarity_scores = []
        
        # Compare color
        if features1.get('color') and features2.get('color'):
            color_match = 1.0 if features1['color'] == features2['color'] else 0.0
            similarity_scores.append(color_match * 0.4)  # 40% weight
        
        # Compare histograms
        if features1.get('color_histogram') and features2.get('color_histogram'):
            hist1 = np.array(features1['color_histogram'])
            hist2 = np.array(features2['color_histogram'])
            hist_similarity = np.corrcoef(hist1, hist2)[0, 1]
            if not np.isnan(hist_similarity):
                hist_similarity = (hist_similarity + 1) / 2  # Normalize to 0-1
                similarity_scores.append(max(0, hist_similarity) * 0.3)  # 30% weight
        
        # Compare embeddings
        if features1.get('embedding') and features2.get('embedding'):
            emb1 = np.array(features1['embedding'])
            emb2 = np.array(features2['embedding'])
            if len(emb1) == len(emb2):
                cos_sim = np.dot(emb1, emb2) / (np.linalg.norm(emb1) * np.linalg.norm(emb2))
                cos_sim = (cos_sim + 1) / 2  # Normalize to 0-1
                similarity_scores.append(max(0, cos_sim) * 0.3)  # 30% weight
        
        return sum(similarity_scores) if similarity_scores else 0.0
    
    def detect_driver_face(
        self,
        vehicle_image: np.ndarray,
        driver_region: Tuple[int, int, int, int] = None
    ) -> Dict[str, Any]:
        """
        Detect and recognize driver's face.
        
        Args:
            vehicle_image: Image containing vehicle
            driver_region: Approximate region where driver would be
            
        Returns:
            Dictionary with face detection results
        """
        result = {
            'face_detected': False,
            'face_encoding': None,
            'recognized': False,
            'identity': None,
            'confidence': 0.0
        }
        
        if not self.face_recognition_enabled:
            return result
        
        try:
            # Convert BGR to RGB
            rgb_image = cv2.cvtColor(vehicle_image, cv2.COLOR_BGR2RGB)
            
            # Detect faces
            face_locations = self.face_recognizer.face_locations(rgb_image)
            
            if face_locations:
                result['face_detected'] = True
                
                # Get face encoding
                face_encodings = self.face_recognizer.face_encodings(rgb_image, face_locations)
                
                if face_encodings:
                    result['face_encoding'] = face_encodings[0].tolist()
                    
                    # TODO: Compare with database of known drivers
                    # This would require a database of registered driver faces
                    
        except Exception as e:
            logger.error(f"Face detection error: {e}")
        
        return result
    
    def create_security_alert(
        self,
        alert_type: AlertType,
        license_plate: str,
        description: str,
        severity: str = "medium",
        camera_id: int = None,
        vehicle_id: int = None
    ) -> Alert:
        """
        Create a security alert in the database.
        
        Args:
            alert_type: Type of alert
            license_plate: Related license plate
            description: Alert description
            severity: Alert severity
            camera_id: Camera ID
            vehicle_id: Vehicle ID
            
        Returns:
            Created Alert object
        """
        session = self.db_manager.get_session()
        try:
            alert = Alert(
                vehicle_id=vehicle_id,
                license_plate=license_plate,
                alert_type=alert_type,
                description=description,
                severity=severity,
                camera_id=camera_id
            )
            session.add(alert)
            session.commit()
            session.refresh(alert)
            
            logger.warning(f"Security alert created: {alert_type.value} - {description}")
            
            return alert
        except Exception as e:
            session.rollback()
            logger.error(f"Failed to create alert: {e}")
            raise
        finally:
            self.db_manager.close_session(session)
    
    def process_entry_security(
        self,
        license_plate: str,
        camera_id: int,
        lpr_result: Dict[str, Any],
        vehicle_image: np.ndarray = None
    ) -> Dict[str, Any]:
        """
        Perform comprehensive security check on vehicle entry.
        
        Args:
            license_plate: Detected license plate
            camera_id: Camera ID
            lpr_result: LPR module result
            vehicle_image: Vehicle image
            
        Returns:
            Security check results
        """
        result = {
            'approved': True,
            'alerts': [],
            'risk_level': 'low',
            'details': {}
        }
        
        # Check 1: Fake plate detection
        fake_plate_result = self.detect_fake_plate(
            plate_text=license_plate,
            ocr_confidence=lpr_result.get('confidence', 0),
            detection_confidence=lpr_result.get('detection_confidence', 0),
            plate_image=lpr_result.get('plate_image')
        )
        
        result['details']['fake_plate_check'] = fake_plate_result
        
        if fake_plate_result['is_suspicious']:
            result['approved'] = False
            result['risk_level'] = 'high'
            
            alert = self.create_security_alert(
                alert_type=AlertType.FAKE_PLATE,
                license_plate=license_plate,
                description=f"Suspicious plate detected: {', '.join(fake_plate_result['reasons'])}",
                severity='high',
                camera_id=camera_id
            )
            result['alerts'].append(alert.to_dict())
        
        # Check 2: Duplicate plate detection
        vehicle_features = self.extract_vehicle_features(vehicle_image) if vehicle_image is not None else {}
        
        duplicate_result = self.detect_duplicate_plate(
            license_plate=license_plate,
            camera_id=camera_id,
            vehicle_features=vehicle_features
        )
        
        result['details']['duplicate_check'] = duplicate_result
        
        if duplicate_result['is_duplicate']:
            result['approved'] = False
            result['risk_level'] = 'high'
            
            alert = self.create_security_alert(
                alert_type=AlertType.DUPLICATE_PLATE,
                license_plate=license_plate,
                description=f"Duplicate plate detected: {', '.join(duplicate_result['reasons'])}",
                severity='critical',
                camera_id=camera_id
            )
            result['alerts'].append(alert.to_dict())
        
        # Check 3: Blacklist check
        session = self.db_manager.get_session()
        try:
            vehicle = session.query(Vehicle).filter(
                Vehicle.license_plate == license_plate
            ).first()
            
            if vehicle and vehicle.is_blacklisted:
                result['approved'] = False
                result['risk_level'] = 'critical'
                
                alert = self.create_security_alert(
                    alert_type=AlertType.UNAUTHORIZED_ACCESS,
                    license_plate=license_plate,
                    description="Blacklisted vehicle attempting entry",
                    severity='critical',
                    camera_id=camera_id,
                    vehicle_id=vehicle.id
                )
                result['alerts'].append(alert.to_dict())
        finally:
            self.db_manager.close_session(session)
        
        return result


# Global security instance
_security_instance: Optional[SecurityModule] = None


def get_security_module(db_manager: DatabaseManager = None) -> SecurityModule:
    """Get or create the global security module instance."""
    global _security_instance
    if _security_instance is None:
        _security_instance = SecurityModule(db_manager)
    return _security_instance
"""
Analytics Module for Smart Parking System.
Provides intelligent parking analysis and statistics.
"""

from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
from loguru import logger
import json

from config import settings
from modules.database_module import (
    DatabaseManager, get_db_manager, ParkingSpot, ParkingEntry,
    Vehicle, Alert, EntryStatus
)


class AnalyticsModule:
    """
    Analytics module for parking statistics and insights.
    """
    
    def __init__(self, db_manager: DatabaseManager = None):
        """
        Initialize analytics module.
        
        Args:
            db_manager: Database manager instance
        """
        self.db_manager = db_manager or get_db_manager()
        logger.info("Analytics Module initialized")
    
    def get_occupancy_stats(self) -> Dict[str, Any]:
        """
        Get real-time parking occupancy statistics.
        
        Returns:
            Dictionary with occupancy statistics
        """
        session = self.db_manager.get_session()
        try:
            total_spots = session.query(ParkingSpot).count()
            occupied_spots = session.query(ParkingSpot).filter(
                ParkingSpot.is_occupied == True
            ).count()
            
            available_spots = total_spots - occupied_spots
            occupancy_rate = (occupied_spots / total_spots * 100) if total_spots > 0 else 0
            
            # Get breakdown by zone
            zone_stats = session.query(
                ParkingSpot.zone,
                ParkingSpot.is_occupied,
                func.count(ParkingSpot.id)
            ).group_by(ParkingSpot.zone, ParkingSpot.is_occupied).all()
            
            # Get breakdown by floor
            floor_stats = session.query(
                ParkingSpot.floor_level,
                ParkingSpot.is_occupied,
                func.count(ParkingSpot.id)
            ).group_by(ParkingSpot.floor_level, ParkingSpot.is_occupied).all()
            
            return {
                'total_spots': total_spots,
                'occupied_spots': occupied_spots,
                'available_spots': available_spots,
                'occupancy_rate': round(occupancy_rate, 2),
                'timestamp': datetime.utcnow().isoformat(),
                'zone_breakdown': self._process_zone_stats(zone_stats),
                'floor_breakdown': self._process_floor_stats(floor_stats)
            }
        except Exception as e:
            logger.error(f"Error getting occupancy stats: {e}")
            return {'error': str(e)}
        finally:
            self.db_manager.close_session(session)
    
    def _process_zone_stats(self, zone_stats) -> Dict[str, Dict[str, int]]:
        """Process zone statistics."""
        zones = {}
        for zone, is_occupied, count in zone_stats:
            if zone not in zones:
                zones[zone] = {'total': 0, 'occupied': 0, 'available': 0}
            zones[zone]['total'] += count
            if is_occupied:
                zones[zone]['occupied'] += count
            else:
                zones[zone]['available'] += count
        return zones
    
    def _process_floor_stats(self, floor_stats) -> Dict[int, Dict[str, int]]:
        """Process floor statistics."""
        floors = {}
        for floor, is_occupied, count in floor_stats:
            if floor not in floors:
                floors[floor] = {'total': 0, 'occupied': 0, 'available': 0}
            floors[floor]['total'] += count
            if is_occupied:
                floors[floor]['occupied'] += count
            else:
                floors[floor]['available'] += count
        return floors
    
    def get_entry_exit_counts(
        self,
        start_date: datetime = None,
        end_date: datetime = None
    ) -> Dict[str, Any]:
        """
        Get entry and exit counts for a time period.
        
        Args:
            start_date: Start date (default: today)
            end_date: End date (default: now)
            
        Returns:
            Dictionary with entry/exit counts
        """
        if start_date is None:
            start_date = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        if end_date is None:
            end_date = datetime.utcnow()
        
        session = self.db_manager.get_session()
        try:
            # Count entries
            entries_count = session.query(ParkingEntry).filter(
                ParkingEntry.entry_time >= start_date,
                ParkingEntry.entry_time <= end_date
            ).count()
            
            # Count exits
            exits_count = session.query(ParkingEntry).filter(
                ParkingEntry.exit_time >= start_date,
                ParkingEntry.exit_time <= end_date
            ).count()
            
            # Count active entries
            active_count = session.query(ParkingEntry).filter(
                ParkingEntry.status == EntryStatus.ACTIVE
            ).count()
            
            return {
                'entries': entries_count,
                'exits': exits_count,
                'currently_parked': active_count,
                'period_start': start_date.isoformat(),
                'period_end': end_date.isoformat()
            }
        except Exception as e:
            logger.error(f"Error getting entry/exit counts: {e}")
            return {'error': str(e)}
        finally:
            self.db_manager.close_session(session)
    
    def get_spot_status(self, spot_number: int = None) -> Dict[str, Any]:
        """
        Get status of parking spots.
        
        Args:
            spot_number: Specific spot number (optional)
            
        Returns:
            Dictionary with spot status information
        """
        session = self.db_manager.get_session()
        try:
            query = session.query(ParkingSpot)
            
            if spot_number is not None:
                query = query.filter(ParkingSpot.spot_number == spot_number)
            
            spots = query.all()
            
            spot_list = []
            for spot in spots:
                spot_info = spot.to_dict()
                
                # Add current vehicle info if occupied
                if spot.is_occupied and spot.current_vehicle_id:
                    vehicle = session.query(Vehicle).get(spot.current_vehicle_id)
                    if vehicle:
                        spot_info['current_vehicle'] = {
                            'license_plate': vehicle.license_plate,
                            'vehicle_type': vehicle.vehicle_type,
                            'color': vehicle.color
                        }
                
                spot_list.append(spot_info)
            
            return {
                'spots': spot_list,
                'total': len(spot_list),
                'occupied': sum(1 for s in spot_list if s['is_occupied']),
                'available': sum(1 for s in spot_list if not s['is_occupied'])
            }
        except Exception as e:
            logger.error(f"Error getting spot status: {e}")
            return {'error': str(e)}
        finally:
            self.db_manager.close_session(session)
    
    def get_available_spots(self, include_reserved: bool = False) -> List[ParkingSpot]:
        """
        Get list of available parking spots.
        
        Args:
            include_reserved: Include reserved spots in results
            
        Returns:
            List of available ParkingSpot objects
        """
        session = self.db_manager.get_session()
        try:
            query = session.query(ParkingSpot).filter(
                ParkingSpot.is_occupied == False
            )
            
            if not include_reserved:
                query = query.filter(ParkingSpot.is_reserved == False)
            
            return query.order_by(ParkingSpot.spot_number).all()
        except Exception as e:
            logger.error(f"Error getting available spots: {e}")
            return []
        finally:
            self.db_manager.close_session(session)
    
    def get_recent_alerts(self, limit: int = 50, unresolved_only: bool = True) -> List[Dict[str, Any]]:
        """
        Get recent security alerts.
        
        Args:
            limit: Maximum number of alerts to return
            unresolved_only: Only return unresolved alerts
            
        Returns:
            List of alert dictionaries
        """
        session = self.db_manager.get_session()
        try:
            query = session.query(Alert)
            
            if unresolved_only:
                query = query.filter(Alert.is_resolved == False)
            
            query = query.order_by(Alert.timestamp.desc()).limit(limit)
            
            alerts = query.all()
            return [alert.to_dict() for alert in alerts]
        except Exception as e:
            logger.error(f"Error getting alerts: {e}")
            return []
        finally:
            self.db_manager.close_session(session)
    
    def get_peak_hours_analysis(self, days: int = 7) -> Dict[str, Any]:
        """
        Analyze peak parking hours.
        
        Args:
            days: Number of days to analyze
            
        Returns:
            Dictionary with peak hour analysis
        """
        session = self.db_manager.get_session()
        try:
            start_date = datetime.utcnow() - timedelta(days=days)
            
            # Get all entries in the period
            entries = session.query(ParkingEntry).filter(
                ParkingEntry.entry_time >= start_date
            ).all()
            
            # Count entries by hour
            hour_counts = {hour: 0 for hour in range(24)}
            for entry in entries:
                hour = entry.entry_time.hour
                hour_counts[hour] += 1
            
            # Find peak hours
            sorted_hours = sorted(hour_counts.items(), key=lambda x: x[1], reverse=True)
            peak_hours = [hour for hour, count in sorted_hours[:3] if count > 0]
            
            return {
                'analysis_period_days': days,
                'total_entries': len(entries),
                'hourly_distribution': hour_counts,
                'peak_hours': peak_hours,
                'peak_hour_details': sorted_hours[:5]
            }
        except Exception as e:
            logger.error(f"Error analyzing peak hours: {e}")
            return {'error': str(e)}
        finally:
            self.db_manager.close_session(session)
    
    def get_revenue_summary(self, start_date: datetime = None, end_date: datetime = None) -> Dict[str, Any]:
        """
        Get revenue summary from payments.
        
        Args:
            start_date: Start date
            end_date: End date
            
        Returns:
            Dictionary with revenue information
        """
        from modules.database_module import Payment, PaymentStatus
        
        if start_date is None:
            start_date = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        if end_date is None:
            end_date = datetime.utcnow()
        
        session = self.db_manager.get_session()
        try:
            # Get paid payments
            payments = session.query(Payment).filter(
                Payment.status == PaymentStatus.PAID,
                Payment.paid_at >= start_date,
                Payment.paid_at <= end_date
            ).all()
            
            total_revenue = sum(p.amount for p in payments)
            avg_payment = total_revenue / len(payments) if payments else 0
            
            # Group by payment method
            method_counts = {}
            for payment in payments:
                method = payment.payment_method or 'unknown'
                if method not in method_counts:
                    method_counts[method] = {'count': 0, 'amount': 0}
                method_counts[method]['count'] += 1
                method_counts[method]['amount'] += payment.amount
            
            return {
                'total_revenue': round(total_revenue, 2),
                'total_transactions': len(payments),
                'average_payment': round(avg_payment, 2),
                'payment_methods': method_counts,
                'period_start': start_date.isoformat(),
                'period_end': end_date.isoformat()
            }
        except Exception as e:
            logger.error(f"Error getting revenue summary: {e}")
            return {'error': str(e)}
        finally:
            self.db_manager.close_session(session)
    
    def update_spot_occupancy(
        self,
        spot_number: int,
        is_occupied: bool,
        vehicle_id: int = None
    ) -> bool:
        """
        Update parking spot occupancy status.
        
        Args:
            spot_number: Spot number to update
            is_occupied: New occupancy status
            vehicle_id: Vehicle ID if occupied
            
        Returns:
            True if successful
        """
        session = self.db_manager.get_session()
        try:
            spot = session.query(ParkingSpot).filter(
                ParkingSpot.spot_number == spot_number
            ).first()
            
            if not spot:
                logger.error(f"Spot {spot_number} not found")
                return False
            
            spot.is_occupied = is_occupied
            spot.current_vehicle_id = vehicle_id if is_occupied else None
            spot.occupied_since = datetime.utcnow() if is_occupied else None
            
            session.commit()
            logger.info(f"Updated spot {spot_number}: occupied={is_occupied}")
            return True
        except Exception as e:
            session.rollback()
            logger.error(f"Error updating spot occupancy: {e}")
            return False
        finally:
            self.db_manager.close_session(session)


# Import func for SQLAlchemy
from sqlalchemy import func

# Global analytics instance
_analytics_instance: Optional[AnalyticsModule] = None


def get_analytics_module(db_manager: DatabaseManager = None) -> AnalyticsModule:
    """Get or create the global analytics module instance."""
    global _analytics_instance
    if _analytics_instance is None:
        _analytics_instance = AnalyticsModule(db_manager)
    return _analytics_instance
"""
Payment Module for Smart Parking System.
Handles automatic payment calculation and processing.
"""

from typing import Dict, Optional, Any
from datetime import datetime, timedelta
from loguru import logger

from config import settings
from modules.database_module import (
    DatabaseManager, get_db_manager, ParkingEntry, Payment,
    PaymentStatus, EntryStatus, Vehicle
)


class PaymentModule:
    """
    Payment module for calculating and processing parking fees.
    """
    
    def __init__(self, db_manager: DatabaseManager = None):
        """
        Initialize payment module.
        
        Args:
            db_manager: Database manager instance
        """
        self.db_manager = db_manager or get_db_manager()
        self.hourly_rate = settings.HOURLY_RATE
        self.minimum_fee = settings.MINIMUM_FEE
        self.max_daily_fee = settings.MAX_DAILY_FEE
        self.currency = settings.CURRENCY
        
        logger.info("Payment Module initialized")
    
    def calculate_parking_fee(
        self,
        entry_time: datetime,
        exit_time: datetime = None,
        vehicle_type: str = None
    ) -> Dict[str, Any]:
        """
        Calculate parking fee based on duration.
        
        Args:
            entry_time: Vehicle entry time
            exit_time: Vehicle exit time (default: now)
            vehicle_type: Type of vehicle (for potential discounts)
            
        Returns:
            Dictionary with fee breakdown
        """
        if exit_time is None:
            exit_time = datetime.utcnow()
        
        # Calculate duration
        duration = exit_time - entry_time
        duration_seconds = duration.total_seconds()
        duration_hours = duration_seconds / 3600
        
        # Calculate base fee
        base_fee = duration_hours * self.hourly_rate
        
        # Apply minimum fee
        fee = max(base_fee, self.minimum_fee)
        
        # Cap at daily maximum
        days = duration.days + (duration_seconds % 86400) / 86400
        max_fee = days * self.max_daily_fee
        fee = min(fee, max_fee)
        
        # Apply vehicle type discounts (optional)
        discount = 0.0
        discount_reason = None
        
        if vehicle_type:
            # Example discounts - can be customized
            if vehicle_type.lower() in ['electric', 'hybrid']:
                discount = 0.1  # 10% discount for eco-friendly vehicles
                discount_reason = "Eco-friendly vehicle discount"
            elif vehicle_type.lower() in ['motorcycle']:
                discount = 0.5  # 50% discount for motorcycles
                discount_reason = "Motorcycle discount"
        
        if discount > 0:
            fee = fee * (1 - discount)
        
        # Round to 2 decimal places
        fee = round(fee, 2)
        
        return {
            'entry_time': entry_time.isoformat(),
            'exit_time': exit_time.isoformat(),
            'duration_seconds': int(duration_seconds),
            'duration_hours': round(duration_hours, 2),
            'hourly_rate': self.hourly_rate,
            'base_fee': round(base_fee, 2),
            'discount_percent': discount * 100,
            'discount_reason': discount_reason,
            'final_fee': fee,
            'currency': self.currency,
            'calculated_at': datetime.utcnow().isoformat()
        }
    
    def process_exit_payment(
        self,
        entry_id: int,
        payment_method: str = 'cash',
        transaction_id: str = None
    ) -> Dict[str, Any]:
        """
        Process payment when vehicle exits.
        
        Args:
            entry_id: Parking entry ID
            payment_method: Payment method (cash, card, app, etc.)
            transaction_id: External transaction ID
            
        Returns:
            Dictionary with payment result
        """
        session = self.db_manager.get_session()
        try:
            # Get parking entry
            entry = session.query(ParkingEntry).get(entry_id)
            
            if not entry:
                return {'success': False, 'error': 'Entry not found'}
            
            if entry.status != EntryStatus.ACTIVE:
                return {'success': False, 'error': 'Entry already processed'}
            
            # Get vehicle info
            vehicle = session.query(Vehicle).get(entry.vehicle_id)
            vehicle_type = vehicle.vehicle_type if vehicle else None
            
            # Calculate fee
            fee_info = self.calculate_parking_fee(
                entry_time=entry.entry_time,
                vehicle_type=vehicle_type
            )
            
            # Create payment record
            payment = Payment(
                parking_entry_id=entry_id,
                amount=fee_info['final_fee'],
                currency=self.currency,
                payment_method=payment_method,
                status=PaymentStatus.PENDING,
                transaction_id=transaction_id
            )
            
            session.add(payment)
            
            # Update entry
            entry.exit_time = datetime.utcnow()
            entry.status = EntryStatus.EXITED
            
            # Mark payment as paid (assuming immediate payment)
            payment.status = PaymentStatus.PAID
            payment.paid_at = datetime.utcnow()
            
            session.commit()
            
            logger.info(f"Payment processed for entry {entry_id}: {fee_info['final_fee']} {self.currency}")
            
            return {
                'success': True,
                'payment_id': payment.id,
                'amount': fee_info['final_fee'],
                'currency': self.currency,
                'fee_breakdown': fee_info,
                'payment_method': payment_method
            }
            
        except Exception as e:
            session.rollback()
            logger.error(f"Payment processing error: {e}")
            return {'success': False, 'error': str(e)}
        finally:
            self.db_manager.close_session(session)
    
    def get_pending_payments(self) -> list:
        """
        Get all pending payments.
        
        Returns:
            List of pending payment records
        """
        session = self.db_manager.get_session()
        try:
            payments = session.query(Payment).filter(
                Payment.status == PaymentStatus.PENDING
            ).all()
            
            return [p.to_dict() for p in payments]
        except Exception as e:
            logger.error(f"Error getting pending payments: {e}")
            return []
        finally:
            self.db_manager.close_session(session)
    
    def mark_payment_paid(
        self,
        payment_id: int,
        transaction_id: str = None
    ) -> bool:
        """
        Mark a payment as paid.
        
        Args:
            payment_id: Payment ID
            transaction_id: Transaction ID
            
        Returns:
            True if successful
        """
        session = self.db_manager.get_session()
        try:
            payment = session.query(Payment).get(payment_id)
            
            if not payment:
                logger.error(f"Payment {payment_id} not found")
                return False
            
            payment.status = PaymentStatus.PAID
            payment.paid_at = datetime.utcnow()
            
            if transaction_id:
                payment.transaction_id = transaction_id
            
            session.commit()
            logger.info(f"Payment {payment_id} marked as paid")
            return True
        except Exception as e:
            session.rollback()
            logger.error(f"Error marking payment paid: {e}")
            return False
        finally:
            self.db_manager.close_session(session)
    
    def generate_invoice(
        self,
        entry_id: int,
        include_qr_code: bool = False
    ) -> Dict[str, Any]:
        """
        Generate invoice for a parking session.
        
        Args:
            entry_id: Parking entry ID
            include_qr_code: Include QR code for payment
            
        Returns:
            Dictionary with invoice data
        """
        session = self.db_manager.get_session()
        try:
            # Get entry and payment
            entry = session.query(ParkingEntry).get(entry_id)
            payment = session.query(Payment).filter(
                Payment.parking_entry_id == entry_id
            ).first()
            
            if not entry or not payment:
                return {'error': 'Entry or payment not found'}
            
            # Get vehicle info
            vehicle = session.query(Vehicle).get(entry.vehicle_id)
            
            invoice = {
                'invoice_id': f"INV-{entry_id}-{payment.id}",
                'generated_at': datetime.utcnow().isoformat(),
                'vehicle': {
                    'license_plate': entry.license_plate,
                    'type': vehicle.vehicle_type if vehicle else 'Unknown',
                    'color': vehicle.color if vehicle else 'Unknown'
                },
                'parking_session': {
                    'entry_id': entry.id,
                    'entry_time': entry.entry_time.isoformat(),
                    'exit_time': entry.exit_time.isoformat() if entry.exit_time else None,
                    'spot_number': entry.parking_spot,
                    'camera_id': entry.camera_id
                },
                'payment': {
                    'payment_id': payment.id,
                    'amount': payment.amount,
                    'currency': payment.currency,
                    'method': payment.payment_method,
                    'status': payment.status.value,
                    'paid_at': payment.paid_at.isoformat() if payment.paid_at else None
                }
            }
            
            if include_qr_code:
                # Generate QR code data (actual QR generation would happen client-side)
                invoice['qr_data'] = {
                    'payment_id': payment.id,
                    'amount': payment.amount,
                    'currency': payment.currency
                }
            
            return invoice
            
        except Exception as e:
            logger.error(f"Error generating invoice: {e}")
            return {'error': str(e)}
        finally:
            self.db_manager.close_session(session)
    
    def integrate_payment_gateway(
        self,
        payment_id: int,
        gateway: str = 'stripe',
        **gateway_kwargs
    ) -> Dict[str, Any]:
        """
        Integrate with external payment gateway.
        This is a template - implement actual gateway integration as needed.
        
        Args:
            payment_id: Payment ID
            gateway: Payment gateway name (stripe, paypal, etc.)
            **gateway_kwargs: Gateway-specific parameters
            
        Returns:
            Dictionary with gateway response
        """
        session = self.db_manager.get_session()
        try:
            payment = session.query(Payment).get(payment_id)
            
            if not payment:
                return {'success': False, 'error': 'Payment not found'}
            
            # Template for gateway integration
            # In production, implement actual API calls to payment providers
            
            if gateway.lower() == 'stripe':
                # Example Stripe integration (pseudo-code)
                # import stripe
                # stripe.api_key = STRIPE_SECRET_KEY
                # intent = stripe.PaymentIntent.create(
                #     amount=int(payment.amount * 100),  # Convert to cents
                #     currency=payment.currency.lower(),
                #     payment_method_types=['card'],
                # )
                
                gateway_response = {
                    'gateway': 'stripe',
                    'status': 'pending',
                    'message': 'Stripe integration template - implement actual API call'
                }
                
            elif gateway.lower() == 'paypal':
                # Example PayPal integration (pseudo-code)
                gateway_response = {
                    'gateway': 'paypal',
                    'status': 'pending',
                    'message': 'PayPal integration template - implement actual API call'
                }
            else:
                gateway_response = {
                    'gateway': gateway,
                    'status': 'error',
                    'message': f'Unsupported gateway: {gateway}'
                }
            
            return {
                'success': True,
                'payment_id': payment_id,
                'amount': payment.amount,
                'gateway_response': gateway_response
            }
            
        except Exception as e:
            logger.error(f"Gateway integration error: {e}")
            return {'success': False, 'error': str(e)}
        finally:
            self.db_manager.close_session(session)


# Global payment instance
_payment_instance: Optional[PaymentModule] = None


def get_payment_module(db_manager: DatabaseManager = None) -> PaymentModule:
    """Get or create the global payment module instance."""
    global _payment_instance
    if _payment_instance is None:
        _payment_instance = PaymentModule(db_manager)
    return _payment_instance
"""
Parking Guidance Module for Smart Parking System.
Guides drivers to nearest available parking spots.
"""

from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime
from loguru import logger
import math

from config import settings
from modules.database_module import (
    DatabaseManager, get_db_manager, ParkingSpot
)


class GuidanceModule:
    """
    Parking guidance module for directing drivers to available spots.
    """
    
    def __init__(self, db_manager: DatabaseManager = None):
        """
        Initialize guidance module.
        
        Args:
            db_manager: Database manager instance
        """
        self.db_manager = db_manager or get_db_manager()
        logger.info("Guidance Module initialized")
    
    def find_nearest_available_spot(
        self,
        entry_point: Tuple[int, int] = None,
        include_reserved: bool = False,
        vehicle_type: str = None,
        needs_handicapped: bool = False
    ) -> Optional[ParkingSpot]:
        """
        Find the nearest available parking spot.
        
        Args:
            entry_point: Entry point coordinates (x, y) - optional
            include_reserved: Include reserved spots
            vehicle_type: Type of vehicle (for spot matching)
            needs_handicapped: Whether handicapped spot is needed
            
        Returns:
            Nearest available ParkingSpot or None
        """
        session = self.db_manager.get_session()
        try:
            # Build query
            query = session.query(ParkingSpot).filter(
                ParkingSpot.is_occupied == False
            )
            
            if not include_reserved:
                query = query.filter(ParkingSpot.is_reserved == False)
            
            if needs_handicapped:
                query = query.filter(ParkingSpot.is_handicapped == True)
            
            # Get all available spots
            available_spots = query.all()
            
            if not available_spots:
                logger.warning("No available parking spots")
                return None
            
            # If no entry point provided, return first available spot
            if entry_point is None:
                return available_spots[0]
            
            # Calculate distance from entry point for each spot
            spot_distances = []
            for spot in available_spots:
                # Simulated spot coordinates based on spot number
                spot_coords = self._get_spot_coordinates(spot)
                distance = self._calculate_distance(entry_point, spot_coords)
                spot_distances.append((spot, distance))
            
            # Sort by distance
            spot_distances.sort(key=lambda x: x[1])
            
            # Return nearest spot
            nearest_spot = spot_distances[0][0]
            logger.info(f"Found nearest spot: {nearest_spot.spot_number}")
            
            return nearest_spot
            
        except Exception as e:
            logger.error(f"Error finding nearest spot: {e}")
            return None
        finally:
            self.db_manager.close_session(session)
    
    def find_available_spots_by_zone(
        self,
        zone: str,
        floor_level: int = None
    ) -> List[ParkingSpot]:
        """
        Find available spots in a specific zone.
        
        Args:
            zone: Zone identifier (A, B, C, etc.)
            floor_level: Floor level (optional)
            
        Returns:
            List of available spots in the zone
        """
        session = self.db_manager.get_session()
        try:
            query = session.query(ParkingSpot).filter(
                ParkingSpot.is_occupied == False,
                ParkingSpot.zone == zone.upper()
            )
            
            if floor_level is not None:
                query = query.filter(ParkingSpot.floor_level == floor_level)
            
            spots = query.order_by(ParkingSpot.spot_number).all()
            
            logger.info(f"Found {len(spots)} available spots in zone {zone}")
            return spots
            
        except Exception as e:
            logger.error(f"Error finding spots by zone: {e}")
            return []
        finally:
            self.db_manager.close_session(session)
    
    def get_guidance_instructions(
        self,
        current_location: Tuple[int, int],
        target_spot: ParkingSpot
    ) -> Dict[str, Any]:
        """
        Generate guidance instructions to reach a parking spot.
        
        Args:
            current_location: Current location coordinates
            target_spot: Target parking spot
            
        Returns:
            Dictionary with guidance instructions
        """
        try:
            # Get spot coordinates
            spot_coords = self._get_spot_coordinates(target_spot)
            
            # Calculate distance and direction
            distance = self._calculate_distance(current_location, spot_coords)
            direction = self._calculate_direction(current_location, spot_coords)
            
            # Generate step-by-step instructions
            instructions = self._generate_steps(
                current_location,
                spot_coords,
                target_spot
            )
            
            return {
                'target_spot': target_spot.spot_number,
                'zone': target_spot.zone,
                'floor_level': target_spot.floor_level,
                'distance_meters': round(distance, 2),
                'direction': direction,
                'estimated_time_seconds': int(distance * 0.5),  # Assume 0.5 sec per meter
                'instructions': instructions,
                'timestamp': datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error generating guidance: {e}")
            return {'error': str(e)}
    
    def _get_spot_coordinates(self, spot: ParkingSpot) -> Tuple[float, float]:
        """
        Get simulated coordinates for a parking spot.
        In production, this would use actual mapping data.
        """
        # Simple grid layout simulation
        # Adjust based on actual parking lot layout
        spots_per_row = 10
        row = spot.spot_number // spots_per_row
        col = spot.spot_number % spots_per_row
        
        # Each spot is approximately 3m wide and 6m long
        x = col * 3.0
        y = row * 6.0
        
        return (x, y)
    
    def _calculate_distance(
        self,
        point1: Tuple[float, float],
        point2: Tuple[float, float]
    ) -> float:
        """Calculate Euclidean distance between two points."""
        dx = point2[0] - point1[0]
        dy = point2[1] - point1[1]
        return math.sqrt(dx * dx + dy * dy)
    
    def _calculate_direction(
        self,
        from_point: Tuple[float, float],
        to_point: Tuple[float, float]
    ) -> str:
        """Calculate cardinal direction from one point to another."""
        dx = to_point[0] - from_point[0]
        dy = to_point[1] - from_point[1]
        
        if abs(dx) > abs(dy):
            return "East" if dx > 0 else "West"
        else:
            return "South" if dy > 0 else "North"
    
    def _generate_steps(
        self,
        start: Tuple[float, float],
        end: Tuple[float, float],
        spot: ParkingSpot
    ) -> List[str]:
        """Generate step-by-step navigation instructions."""
        steps = []
        
        dx = end[0] - start[0]
        dy = end[1] - start[1]
        
        # Initial instruction
        if spot.floor_level > 1:
            steps.append(f"Proceed to floor level {spot.floor_level}")
        
        # Direction instructions
        if abs(dx) > 10:
            direction = "right" if dx > 0 else "left"
            steps.append(f"Turn {direction} and continue straight")
        
        if abs(dy) > 10:
            direction = "forward" if dy > 0 else "backward"
            steps.append(f"Continue {direction}")
        
        # Final instructions
        steps.append(f"Enter Zone {spot.zone}")
        steps.append(f"Look for spot number {spot.spot_number}")
        
        if spot.is_handicapped:
            steps.append("Note: This is a handicapped-accessible spot")
        elif spot.is_reserved:
            steps.append("Note: This is a reserved spot")
        
        return steps
    
    def get_parking_lot_map(self) -> Dict[str, Any]:
        """
        Get a representation of the parking lot layout.
        
        Returns:
            Dictionary with parking lot map data
        """
        session = self.db_manager.get_session()
        try:
            spots = session.query(ParkingSpot).all()
            
            # Group by zone and floor
            layout = {}
            for spot in spots:
                key = f"floor_{spot.floor_level}_zone_{spot.zone}"
                if key not in layout:
                    layout[key] = {
                        'floor_level': spot.floor_level,
                        'zone': spot.zone,
                        'spots': []
                    }
                
                layout[key]['spots'].append({
                    'spot_number': spot.spot_number,
                    'is_occupied': spot.is_occupied,
                    'is_reserved': spot.is_reserved,
                    'is_handicapped': spot.is_handicapped
                })
            
            return {
                'total_spots': len(spots),
                'layout': list(layout.values()),
                'timestamp': datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error getting parking lot map: {e}")
            return {'error': str(e)}
        finally:
            self.db_manager.close_session(session)
    
    def suggest_alternative_spots(
        self,
        preferred_spot: ParkingSpot,
        count: int = 3
    ) -> List[ParkingSpot]:
        """
        Suggest alternative spots if preferred spot is taken.
        
        Args:
            preferred_spot: Preferred parking spot
            count: Number of alternatives to return
            
        Returns:
            List of alternative spots
        """
        session = self.db_manager.get_session()
        try:
            # Get available spots in same zone
            alternatives = session.query(ParkingSpot).filter(
                ParkingSpot.is_occupied == False,
                ParkingSpot.zone == preferred_spot.zone,
                ParkingSpot.spot_number != preferred_spot.spot_number
            ).order_by(ParkingSpot.spot_number).limit(count).all()
            
            # If not enough in same zone, get from adjacent zones
            if len(alternatives) < count:
                remaining = count - len(alternatives)
                others = session.query(ParkingSpot).filter(
                    ParkingSpot.is_occupied == False,
                    ParkingSpot.zone != preferred_spot.zone,
                    ParkingSpot.floor_level == preferred_spot.floor_level
                ).order_by(ParkingSpot.spot_number).limit(remaining).all()
                
                alternatives.extend(others)
            
            logger.info(f"Suggested {len(alternatives)} alternative spots")
            return alternatives
            
        except Exception as e:
            logger.error(f"Error suggesting alternatives: {e}")
            return []
        finally:
            self.db_manager.close_session(session)


# Global guidance instance
_guidance_instance: Optional[GuidanceModule] = None


def get_guidance_module(db_manager: DatabaseManager = None) -> GuidanceModule:
    """Get or create the global guidance module instance."""
    global _guidance_instance
    if _guidance_instance is None:
        _guidance_instance = GuidanceModule(db_manager)
    return _guidance_instance
"""
FastAPI Backend for Smart Parking System.
Provides REST API endpoints for all modules.
"""

from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from datetime import datetime
import json
import base64
import numpy as np
import cv2

from config import settings
from modules.database_module import (
    DatabaseManager, get_db_manager, get_db, Session,
    Vehicle, ParkingEntry, ParkingSpot, Alert, Payment
)
from modules.lpr_module import get_lpr_module, LPRModule
from modules.security_module import get_security_module, SecurityModule
from modules.analytics_module import get_analytics_module, AnalyticsModule
from modules.payment_module import get_payment_module, PaymentModule
from modules.guidance_module import get_guidance_module, GuidanceModule


# Initialize FastAPI app
app = FastAPI(
    title=settings.APP_NAME,
    description="Intelligent parking system with LPR and AI security",
    version="1.0.0"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files and templates
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")


# ==================== Pydantic Models ====================

class VehicleCreate(BaseModel):
    license_plate: str
    vehicle_type: Optional[str] = None
    color: Optional[str] = None
    owner_name: Optional[str] = None
    contact_info: Optional[str] = None
    is_whitelisted: bool = False


class VehicleResponse(BaseModel):
    id: int
    license_plate: str
    vehicle_type: Optional[str]
    color: Optional[str]
    is_whitelisted: bool
    is_blacklisted: bool


class LPRResult(BaseModel):
    license_plate: str
    confidence: float
    camera_id: int
    timestamp: str


class SecurityCheckResult(BaseModel):
    approved: bool
    risk_level: str
    alerts: List[Dict]


class PaymentRequest(BaseModel):
    entry_id: int
    payment_method: str = "cash"


# ==================== Helper Functions ====================

def get_modules():
    """Get all module instances."""
    db_manager = get_db_manager()
    return {
        'db_manager': db_manager,
        'lpr': get_lpr_module(),
        'security': get_security_module(db_manager),
        'analytics': get_analytics_module(db_manager),
        'payment': get_payment_module(db_manager),
        'guidance': get_guidance_module(db_manager)
    }


# ==================== API Endpoints ====================

@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "name": settings.APP_NAME,
        "version": "1.0.0",
        "description": "Smart Parking System API",
        "endpoints": {
            "docs": "/docs",
            "dashboard": "/dashboard",
            "vehicles": "/api/vehicles",
            "entries": "/api/entries",
            "analytics": "/api/analytics",
            "payments": "/api/payments",
            "guidance": "/api/guidance",
            "lpr": "/api/lpr"
        }
    }


# ------------------- Vehicle Endpoints -------------------

@app.get("/api/vehicles", response_model=List[VehicleResponse])
async def get_vehicles(db: Session = Depends(get_db)):
    """Get all registered vehicles."""
    vehicles = db.query(Vehicle).all()
    return vehicles


@app.post("/api/vehicles")
async def create_vehicle(vehicle: VehicleCreate, db: Session = Depends(get_db)):
    """Register a new vehicle."""
    # Check if plate already exists
    existing = db.query(Vehicle).filter(
        Vehicle.license_plate == vehicle.license_plate
    ).first()
    
    if existing:
        raise HTTPException(status_code=400, detail="Vehicle already registered")
    
    db_vehicle = Vehicle(
        license_plate=vehicle.license_plate,
        vehicle_type=vehicle.vehicle_type,
        color=vehicle.color,
        owner_name=vehicle.owner_name,
        contact_info=vehicle.contact_info,
        is_whitelisted=vehicle.is_whitelisted
    )
    
    db.add(db_vehicle)
    db.commit()
    db.refresh(db_vehicle)
    
    return {"success": True, "vehicle": db_vehicle.to_dict()}


@app.get("/api/vehicles/{plate}")
async def get_vehicle(plate: str, db: Session = Depends(get_db)):
    """Get vehicle by license plate."""
    vehicle = db.query(Vehicle).filter(Vehicle.license_plate == plate).first()
    
    if not vehicle:
        raise HTTPException(status_code=404, detail="Vehicle not found")
    
    return vehicle.to_dict()


# ------------------- Parking Entry Endpoints -------------------

@app.get("/api/entries")
async def get_entries(
    status: Optional[str] = None,
    limit: int = 50,
    db: Session = Depends(get_db)
):
    """Get parking entries."""
    query = db.query(ParkingEntry).order_by(ParkingEntry.entry_time.desc())
    
    if status:
        query = query.filter(ParkingEntry.status == status)
    
    entries = query.limit(limit).all()
    return [e.to_dict() for e in entries]


@app.post("/api/entries/entry")
async def vehicle_entry(
    license_plate: str,
    camera_id: int = 0,
    parking_spot: int = None,
    db: Session = Depends(get_db)
):
    """Record vehicle entry."""
    modules = get_modules()
    
    # Get or create vehicle
    vehicle = db.query(Vehicle).filter(
        Vehicle.license_plate == license_plate
    ).first()
    
    if not vehicle:
        vehicle = Vehicle(license_plate=license_plate)
        db.add(vehicle)
        db.commit()
        db.refresh(vehicle)
    
    # Find available spot if not specified
    if parking_spot is None:
        available_spot = modules['guidance'].find_nearest_available_spot()
        if available_spot:
            parking_spot = available_spot.spot_number
    
    # Create parking entry
    entry = ParkingEntry(
        vehicle_id=vehicle.id,
        license_plate=license_plate,
        camera_id=camera_id,
        parking_spot=parking_spot,
        status='active'
    )
    
    db.add(entry)
    
    # Update spot occupancy
    if parking_spot:
        spot = db.query(ParkingSpot).filter(
            ParkingSpot.spot_number == parking_spot
        ).first()
        if spot:
            spot.is_occupied = True
            spot.current_vehicle_id = vehicle.id
    
    db.commit()
    db.refresh(entry)
    
    return {
        "success": True,
        "entry": entry.to_dict(),
        "parking_spot": parking_spot
    }


@app.post("/api/entries/{entry_id}/exit")
async def vehicle_exit(entry_id: int, db: Session = Depends(get_db)):
    """Process vehicle exit and payment."""
    modules = get_modules()
    
    entry = db.query(ParkingEntry).get(entry_id)
    
    if not entry:
        raise HTTPException(status_code=404, detail="Entry not found")
    
    if entry.status != 'active':
        raise HTTPException(status_code=400, detail="Entry already processed")
    
    # Process payment
    payment_result = modules['payment'].process_exit_payment(entry_id)
    
    # Update spot occupancy
    if entry.parking_spot:
        spot = db.query(ParkingSpot).filter(
            ParkingSpot.spot_number == entry.parking_spot
        ).first()
        if spot:
            spot.is_occupied = False
            spot.current_vehicle_id = None
    
    db.commit()
    
    return {
        "success": True,
        "entry": entry.to_dict(),
        "payment": payment_result
    }


# ------------------- LPR Endpoints -------------------

@app.post("/api/lpr/process-image")
async def process_lpr_image(
    image: UploadFile = File(...),
    camera_id: int = 0
):
    """Process image for license plate recognition."""
    modules = get_modules()
    
    # Read image
    contents = await image.read()
    nparr = np.frombuffer(contents, np.uint8)
    frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    
    if frame is None:
        raise HTTPException(status_code=400, detail="Invalid image")
    
    # Process frame
    results = modules['lpr'].process_frame(frame, camera_id)
    
    return {
        "success": True,
        "results": results,
        "count": len(results)
    }


@app.post("/api/lpr/security-check")
async def security_check(
    license_plate: str,
    camera_id: int = 0,
    confidence: float = 0.8,
    db: Session = Depends(get_db)
):
    """Perform security check on detected plate."""
    modules = get_modules()
    
    lpr_result = {
        'confidence': confidence,
        'detection_confidence': confidence
    }
    
    security_result = modules['security'].process_entry_security(
        license_plate=license_plate,
        camera_id=camera_id,
        lpr_result=lpr_result
    )
    
    return security_result


# ------------------- Analytics Endpoints -------------------

@app.get("/api/analytics/occupancy")
async def get_occupancy(db: Session = Depends(get_db)):
    """Get real-time occupancy statistics."""
    modules = get_modules()
    return modules['analytics'].get_occupancy_stats()


@app.get("/api/analytics/entry-exit")
async def get_entry_exit_counts(
    days: int = 1,
    db: Session = Depends(get_db)
):
    """Get entry/exit counts."""
    modules = get_modules()
    from datetime import timedelta
    end_date = datetime.utcnow()
    start_date = end_date - timedelta(days=days)
    
    return modules['analytics'].get_entry_exit_counts(start_date, end_date)


@app.get("/api/analytics/alerts")
async def get_alerts(
    limit: int = 50,
    unresolved_only: bool = True,
    db: Session = Depends(get_db)
):
    """Get recent security alerts."""
    modules = get_modules()
    return modules['analytics'].get_recent_alerts(limit, unresolved_only)


@app.get("/api/analytics/peak-hours")
async def get_peak_hours(days: int = 7, db: Session = Depends(get_db)):
    """Get peak hours analysis."""
    modules = get_modules()
    return modules['analytics'].get_peak_hours_analysis(days)


# ------------------- Payment Endpoints -------------------

@app.get("/api/payments/pending")
async def get_pending_payments(db: Session = Depends(get_db)):
    """Get pending payments."""
    modules = get_modules()
    return modules['payment'].get_pending_payments()


@app.post("/api/payments/{payment_id}/pay")
async def mark_payment_paid(payment_id: int, db: Session = Depends(get_db)):
    """Mark payment as paid."""
    modules = get_modules()
    success = modules['payment'].mark_payment_paid(payment_id)
    
    if not success:
        raise HTTPException(status_code=400, detail="Failed to process payment")
    
    return {"success": True}


@app.get("/api/payments/invoice/{entry_id}")
async def generate_invoice(entry_id: int, db: Session = Depends(get_db)):
    """Generate invoice for parking session."""
    modules = get_modules()
    return modules['payment'].generate_invoice(entry_id)


# ------------------- Guidance Endpoints -------------------

@app.get("/api/guidance/nearest-spot")
async def find_nearest_spot(
    include_reserved: bool = False,
    needs_handicapped: bool = False,
    db: Session = Depends(get_db)
):
    """Find nearest available parking spot."""
    modules = get_modules()
    spot = modules['guidance'].find_nearest_available_spot(
        include_reserved=include_reserved,
        needs_handicapped=needs_handicapped
    )
    
    if not spot:
        return {"success": False, "message": "No spots available"}
    
    return {"success": True, "spot": spot.to_dict()}


@app.get("/api/guidance/map")
async def get_parking_map(db: Session = Depends(get_db)):
    """Get parking lot map."""
    modules = get_modules()
    return modules['guidance'].get_parking_lot_map()


@app.get("/api/spots")
async def get_spots(db: Session = Depends(get_db)):
    """Get all parking spots status."""
    modules = get_modules()
    return modules['analytics'].get_spot_status()


# ------------------- Dashboard -------------------

@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard(request):
    """Render dashboard page."""
    return templates.TemplateResponse("dashboard.html", {"request": request})


# ------------------- WebSocket for Real-time Updates -------------------

class ConnectionManager:
    """Manage WebSocket connections."""
    
    def __init__(self):
        self.active_connections: List[WebSocket] = []
    
    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
    
    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)
    
    async def broadcast(self, message: dict):
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except:
                pass


manager = ConnectionManager()


@app.websocket("/ws/updates")
async def websocket_updates(websocket: WebSocket):
    """WebSocket endpoint for real-time updates."""
    await manager.connect(websocket)
    try:
        while True:
            # Keep connection alive
            data = await websocket.receive_text()
            
            # Optionally handle incoming messages
            if data == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        manager.disconnect(websocket)


# ==================== Main Entry Point ====================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app,
        host=settings.API_HOST,
        port=settings.API_PORT,
        workers=1  # Set to settings.API_WORKERS in production
    )
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Smart Parking System Dashboard</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }
        
        .container {
            max-width: 1400px;
            margin: 0 auto;
        }
        
        header {
            background: white;
            padding: 20px 30px;
            border-radius: 15px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.2);
            margin-bottom: 20px;
        }
        
        header h1 {
            color: #667eea;
            font-size: 2em;
            margin-bottom: 5px;
        }
        
        header p {
            color: #666;
        }
        
        .dashboard-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
            gap: 20px;
            margin-bottom: 20px;
        }
        
        .card {
            background: white;
            border-radius: 15px;
            padding: 25px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.2);
            transition: transform 0.3s ease;
        }
        
        .card:hover {
            transform: translateY(-5px);
        }
        
        .card h2 {
            color: #333;
            font-size: 1.2em;
            margin-bottom: 15px;
            display: flex;
            align-items: center;
            gap: 10px;
        }
        
        .card h2 .icon {
            font-size: 1.5em;
        }
        
        .stat-value {
            font-size: 2.5em;
            font-weight: bold;
            color: #667eea;
        }
        
        .stat-label {
            color: #666;
            margin-top: 5px;
        }
        
        .occupancy-bar {
            width: 100%;
            height: 30px;
            background: #e0e0e0;
            border-radius: 15px;
            overflow: hidden;
            margin: 15px 0;
        }
        
        .occupancy-fill {
            height: 100%;
            background: linear-gradient(90deg, #667eea, #764ba2);
            transition: width 0.5s ease;
            display: flex;
            align-items: center;
            justify-content: center;
            color: white;
            font-weight: bold;
        }
        
        .alert-item {
            background: #fff3f3;
            border-left: 4px solid #ff4444;
            padding: 12px;
            margin: 10px 0;
            border-radius: 5px;
        }
        
        .alert-item.warning {
            background: #fff8e1;
            border-left-color: #ffa726;
        }
        
        .alert-item.success {
            background: #e8f5e9;
            border-left-color: #66bb6a;
        }
        
        .alert-title {
            font-weight: bold;
            color: #333;
        }
        
        .alert-time {
            font-size: 0.85em;
            color: #666;
            margin-top: 5px;
        }
        
        .spot-grid {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(40px, 1fr));
            gap: 8px;
            margin-top: 15px;
        }
        
        .spot {
            aspect-ratio: 1;
            border-radius: 8px;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 0.75em;
            font-weight: bold;
            transition: all 0.3s ease;
        }
        
        .spot.available {
            background: #e8f5e9;
            color: #66bb6a;
            border: 2px solid #66bb6a;
        }
        
        .spot.occupied {
            background: #ffebee;
            color: #ef5350;
            border: 2px solid #ef5350;
        }
        
        .spot.reserved {
            background: #fff3e0;
            color: #ffa726;
            border: 2px solid #ffa726;
        }
        
        .btn {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            border: none;
            padding: 12px 25px;
            border-radius: 8px;
            cursor: pointer;
            font-size: 1em;
            transition: transform 0.2s ease;
        }
        
        .btn:hover {
            transform: scale(1.05);
        }
        
        .live-feed {
            background: #000;
            border-radius: 10px;
            overflow: hidden;
            aspect-ratio: 16/9;
            display: flex;
            align-items: center;
            justify-content: center;
            color: white;
        }
        
        table {
            width: 100%;
            border-collapse: collapse;
            margin-top: 15px;
        }
        
        th, td {
            padding: 12px;
            text-align: left;
            border-bottom: 1px solid #e0e0e0;
        }
        
        th {
            background: #f5f5f5;
            font-weight: 600;
            color: #333;
        }
        
        tr:hover {
            background: #f9f9f9;
        }
        
        .status-badge {
            padding: 5px 12px;
            border-radius: 20px;
            font-size: 0.85em;
            font-weight: bold;
        }
        
        .status-badge.active {
            background: #e8f5e9;
            color: #66bb6a;
        }
        
        .status-badge.exited {
            background: #e0e0e0;
            color: #666;
        }
        
        @keyframes pulse {
            0%, 100% { opacity: 1; }
            50% { opacity: 0.5; }
        }
        
        .live-indicator {
            display: inline-block;
            width: 10px;
            height: 10px;
            background: #ef5350;
            border-radius: 50%;
            animation: pulse 2s infinite;
            margin-right: 8px;
        }
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>🅿️ Smart Parking System</h1>
            <p>Real-time monitoring and analytics dashboard</p>
        </header>
        
        <!-- Key Statistics -->
        <div class="dashboard-grid">
            <div class="card">
                <h2><span class="icon">📊</span> Occupancy Rate</h2>
                <div class="stat-value" id="occupancy-rate">--%</div>
                <div class="stat-label">Current occupancy</div>
                <div class="occupancy-bar">
                    <div class="occupancy-fill" id="occupancy-fill" style="width: 0%">--</div>
                </div>
            </div>
            
            <div class="card">
                <h2><span class="icon">🚗</span> Available Spots</h2>
                <div class="stat-value" id="available-spots">--</div>
                <div class="stat-label">out of <span id="total-spots">--</span> total</div>
            </div>
            
            <div class="card">
                <h2><span class="icon">📈</span> Today's Entries</h2>
                <div class="stat-value" id="today-entries">--</div>
                <div class="stat-label">Vehicles entered today</div>
            </div>
            
            <div class="card">
                <h2><span class="icon">⚠️</span> Active Alerts</h2>
                <div class="stat-value" id="active-alerts">--</div>
                <div class="stat-label">Requires attention</div>
            </div>
        </div>
        
        <!-- Second Row -->
        <div class="dashboard-grid">
            <div class="card">
                <h2><span class="icon">🎥</span> Live Feed <span class="live-indicator"></span></h2>
                <div class="live-feed" id="live-feed">
                    <div>
                        <p style="text-align: center;">Camera feed will appear here</p>
                        <p style="text-align: center; font-size: 0.9em; color: #999;">Connect camera to enable</p>
                    </div>
                </div>
                <button class="btn" style="margin-top: 15px;" onclick="startCamera()">Start Camera</button>
            </div>
            
            <div class="card">
                <h2><span class="icon">🚨</span> Recent Alerts</h2>
                <div id="alerts-container">
                    <p style="color: #666; text-align: center;">Loading alerts...</p>
                </div>
            </div>
        </div>
        
        <!-- Parking Spots Visualization -->
        <div class="card" style="margin-bottom: 20px;">
            <h2><span class="icon">🅿️</span> Parking Spots Overview</h2>
            <div class="spot-grid" id="spot-grid">
                <!-- Spots will be populated dynamically -->
            </div>
        </div>
        
        <!-- Recent Activity Table -->
        <div class="card">
            <h2><span class="icon">📋</span> Recent Activity</h2>
            <table>
                <thead>
                    <tr>
                        <th>License Plate</th>
                        <th>Entry Time</th>
                        <th>Spot</th>
                        <th>Status</th>
                        <th>Camera</th>
                    </tr>
                </thead>
                <tbody id="activity-table">
                    <tr>
                        <td colspan="5" style="text-align: center; color: #666;">Loading activity...</td>
                    </tr>
                </tbody>
            </table>
        </div>
    </div>
    
    <script>
        // API base URL
        const API_BASE = '';
        
        // Update dashboard data
        async function updateDashboard() {
            try {
                // Get occupancy stats
                const occupancyRes = await fetch(`${API_BASE}/api/analytics/occupancy`);
                const occupancy = await occupancyRes.json();
                
                if (occupancy.occupancy_rate !== undefined) {
                    document.getElementById('occupancy-rate').textContent = `${occupancy.occupancy_rate}%`;
                    document.getElementById('occupancy-fill').style.width = `${occupancy.occupancy_rate}%`;
                    document.getElementById('occupancy-fill').textContent = `${occupancy.occupancy_rate}%`;
                    document.getElementById('available-spots').textContent = occupancy.available_spots;
                    document.getElementById('total-spots').textContent = occupancy.total_spots;
                }
                
                // Get entry/exit counts
                const entriesRes = await fetch(`${API_BASE}/api/analytics/entry-exit?days=1`);
                const entries = await entriesRes.json();
                
                if (entries.entries !== undefined) {
                    document.getElementById('today-entries').textContent = entries.entries;
                }
                
                // Get alerts
                const alertsRes = await fetch(`${API_BASE}/api/analytics/alerts?limit=5`);
                const alerts = await alertsRes.json();
                
                if (Array.isArray(alerts)) {
                    document.getElementById('active-alerts').textContent = alerts.length;
                    renderAlerts(alerts);
                }
                
                // Get spots
                const spotsRes = await fetch(`${API_BASE}/api/spots`);
                const spots = await spotsRes.json();
                
                if (spots.spots) {
                    renderSpots(spots.spots);
                }
                
                // Get recent entries
                const entriesListRes = await fetch(`${API_BASE}/api/entries?limit=10`);
                const entriesList = await entriesListRes.json();
                
                if (Array.isArray(entriesList)) {
                    renderActivity(entriesList);
                }
                
            } catch (error) {
                console.error('Error updating dashboard:', error);
            }
        }
        
        // Render alerts
        function renderAlerts(alerts) {
            const container = document.getElementById('alerts-container');
            
            if (alerts.length === 0) {
                container.innerHTML = '<p style="color: #66bb6a; text-align: center;">✓ No active alerts</p>';
                return;
            }
            
            container.innerHTML = alerts.map(alert => `
                <div class="alert-item ${alert.severity === 'high' || alert.severity === 'critical' ? '' : 'warning'}">
                    <div class="alert-title">${alert.alert_type.replace('_', ' ').toUpperCase()}</div>
                    <div>${alert.description}</div>
                    <div class="alert-time">${new Date(alert.timestamp).toLocaleString()}</div>
                </div>
            `).join('');
        }
        
        // Render parking spots
        function renderSpots(spots) {
            const container = document.getElementById('spot-grid');
            
            // Show first 50 spots
            const displaySpots = spots.slice(0, 50);
            
            container.innerHTML = displaySpots.map(spot => `
                <div class="spot ${spot.is_occupied ? 'occupied' : spot.is_reserved ? 'reserved' : 'available'}">
                    ${spot.spot_number}
                </div>
            `).join('');
        }
        
        // Render activity table
        function renderActivity(entries) {
            const tbody = document.getElementById('activity-table');
            
            if (entries.length === 0) {
                tbody.innerHTML = '<tr><td colspan="5" style="text-align: center; color: #666;">No recent activity</td></tr>';
                return;
            }
            
            tbody.innerHTML = entries.map(entry => `
                <tr>
                    <td><strong>${entry.license_plate}</strong></td>
                    <td>${new Date(entry.entry_time).toLocaleString()}</td>
                    <td>${entry.parking_spot || '-'}</td>
                    <td><span class="status-badge ${entry.status}">${entry.status}</span></td>
                    <td>Camera ${entry.camera_id}</td>
                </tr>
            `).join('');
        }
        
        // Start camera (placeholder)
        function startCamera() {
            const feed = document.getElementById('live-feed');
            feed.innerHTML = `
                <div style="text-align: center;">
                    <p>Camera starting...</p>
                    <p style="font-size: 0.9em; color: #999;">In production, this would show live LPR feed</p>
                </div>
            `;
            
            // In production, this would connect to WebSocket for real-time video
            setTimeout(() => {
                feed.innerHTML = `
                    <div style="text-align: center; color: #66bb6a;">
                        <p>✓ Camera connected</p>
                        <p style="font-size: 0.9em;">Waiting for vehicles...</p>
                    </div>
                `;
            }, 2000);
        }
        
        // Initial update
        updateDashboard();
        
        // Auto-refresh every 5 seconds
        setInterval(updateDashboard, 5000);
        
        // WebSocket connection for real-time updates
        function connectWebSocket() {
            const ws = new WebSocket(`ws://${window.location.host}/ws/updates`);
            
            ws.onopen = () => {
                console.log('WebSocket connected');
            };
            
            ws.onmessage = (event) => {
                const data = JSON.parse(event.data);
                console.log('Real-time update:', data);
                updateDashboard();
            };
            
            ws.onclose = () => {
                console.log('WebSocket disconnected');
                // Reconnect after 5 seconds
                setTimeout(connectWebSocket, 5000);
            };
        }
        
        // Connect WebSocket
        connectWebSocket();
    </script>
</body>
</html>
