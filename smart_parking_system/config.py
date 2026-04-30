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
