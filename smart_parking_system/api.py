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
