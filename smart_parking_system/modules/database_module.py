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
