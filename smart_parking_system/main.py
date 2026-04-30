"""
Main entry point for the Smart Parking System.
Demonstrates usage of all modules and provides CLI interface.
"""

import sys
import time
import cv2
from datetime import datetime
from loguru import logger

from config import settings
from modules.database_module import get_db_manager, Vehicle, create_vehicle
from modules.lpr_module import get_lpr_module
from modules.security_module import get_security_module
from modules.analytics_module import get_analytics_module
from modules.payment_module import get_payment_module
from modules.guidance_module import get_guidance_module


# Configure logging
logger.remove()
logger.add(
    sys.stdout,
    format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
    level=settings.LOG_LEVEL
)
logger.add(
    "data/logs/{time:YYYY-MM-DD}.log",
    rotation="00:00",
    retention="7 days",
    level=settings.LOG_LEVEL
)


class SmartParkingSystem:
    """
    Main class orchestrating all parking system modules.
    """
    
    def __init__(self):
        """Initialize the smart parking system."""
        logger.info("Initializing Smart Parking System...")
        
        # Initialize database
        self.db_manager = get_db_manager()
        
        # Initialize modules
        self.lpr = get_lpr_module()
        self.security = get_security_module(self.db_manager)
        self.analytics = get_analytics_module(self.db_manager)
        self.payment = get_payment_module(self.db_manager)
        self.guidance = get_guidance_module(self.db_manager)
        
        logger.info("Smart Parking System initialized successfully")
    
    def process_vehicle_entry(self, license_plate: str, camera_id: int = 0):
        """
        Process a vehicle entry.
        
        Args:
            license_plate: Detected license plate
            camera_id: Camera ID
        """
        logger.info(f"Processing vehicle entry: {license_plate}")
        
        session = self.db_manager.get_session()
        try:
            # Security check
            lpr_result = {
                'confidence': 0.9,
                'detection_confidence': 0.9
            }
            
            security_result = self.security.process_entry_security(
                license_plate=license_plate,
                camera_id=camera_id,
                lpr_result=lpr_result
            )
            
            if not security_result['approved']:
                logger.warning(f"Vehicle {license_plate} denied entry: {security_result['risk_level']}")
                return {
                    'success': False,
                    'reason': f"Security check failed: {security_result['risk_level']}",
                    'alerts': security_result['alerts']
                }
            
            # Get or create vehicle
            vehicle = session.query(Vehicle).filter(
                Vehicle.license_plate == license_plate
            ).first()
            
            if not vehicle:
                vehicle = Vehicle(license_plate=license_plate)
                session.add(vehicle)
                session.commit()
                session.refresh(vehicle)
                logger.info(f"New vehicle registered: {license_plate}")
            
            # Find parking spot
            spot = self.guidance.find_nearest_available_spot()
            
            if not spot:
                logger.error("No available parking spots")
                return {'success': False, 'reason': 'Parking lot full'}
            
            # Create entry record
            from modules.database_module import ParkingEntry, EntryStatus
            
            entry = ParkingEntry(
                vehicle_id=vehicle.id,
                license_plate=license_plate,
                camera_id=camera_id,
                parking_spot=spot.spot_number,
                status=EntryStatus.ACTIVE
            )
            
            session.add(entry)
            
            # Update spot
            spot.is_occupied = True
            spot.current_vehicle_id = vehicle.id
            
            session.commit()
            
            logger.info(f"Vehicle {license_plate} parked in spot {spot.spot_number}")
            
            return {
                'success': True,
                'entry_id': entry.id,
                'parking_spot': spot.spot_number,
                'zone': spot.zone,
                'floor': spot.floor_level
            }
            
        except Exception as e:
            session.rollback()
            logger.error(f"Error processing entry: {e}")
            return {'success': False, 'error': str(e)}
        finally:
            self.db_manager.close_session(session)
    
    def process_vehicle_exit(self, entry_id: int):
        """
        Process a vehicle exit.
        
        Args:
            entry_id: Parking entry ID
        """
        logger.info(f"Processing vehicle exit for entry {entry_id}")
        
        result = self.payment.process_exit_payment(entry_id)
        
        if result.get('success'):
            logger.info(f"Payment processed: {result['amount']} {result['currency']}")
        
        return result
    
    def run_camera_demo(self, camera_id: int = 0):
        """
        Run live camera demonstration.
        
        Args:
            camera_id: Camera ID to use
        """
        logger.info(f"Starting camera demo with camera {camera_id}")
        
        cap = cv2.VideoCapture(camera_id)
        
        if not cap.isOpened():
            logger.error("Failed to open camera")
            return
        
        try:
            while True:
                ret, frame = cap.read()
                
                if not ret:
                    break
                
                # Process frame for LPR
                results = self.lpr.process_frame(frame, camera_id)
                
                # Draw results
                annotated_frame = self.lpr.draw_results(frame, results)
                
                # Add info text
                cv2.putText(annotated_frame, "Press 'q' to quit", (10, 30),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
                
                cv2.imshow('Smart Parking System - LPR Demo', annotated_frame)
                
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break
                
        finally:
            cap.release()
            cv2.destroyAllWindows()
    
    def show_dashboard_stats(self):
        """Display current parking statistics."""
        stats = self.analytics.get_occupancy_stats()
        
        print("\n" + "="*50)
        print("🅿️  SMART PARKING SYSTEM - CURRENT STATUS")
        print("="*50)
        print(f"Total Spots:     {stats.get('total_spots', 'N/A')}")
        print(f"Occupied Spots:  {stats.get('occupied_spots', 'N/A')}")
        print(f"Available Spots: {stats.get('available_spots', 'N/A')}")
        print(f"Occupancy Rate:  {stats.get('occupancy_rate', 'N/A')}%")
        print("="*50 + "\n")
    
    def demo_scenario(self):
        """Run a demonstration scenario."""
        logger.info("Running demonstration scenario...")
        
        # Show initial stats
        self.show_dashboard_stats()
        
        # Simulate vehicle entries
        demo_plates = ["ABC123", "XYZ789", "DEF456", "GHI012"]
        
        for plate in demo_plates:
            logger.info(f"Simulating entry for {plate}")
            result = self.process_vehicle_entry(plate)
            
            if result['success']:
                print(f"✓ {plate} → Spot {result['parking_spot']} (Zone {result['zone']})")
            else:
                print(f"✗ {plate} → {result.get('reason', 'Unknown error')}")
            
            time.sleep(0.5)
        
        # Show updated stats
        print("\nAfter entries:")
        self.show_dashboard_stats()
        
        # Get recent alerts
        alerts = self.analytics.get_recent_alerts(limit=5)
        if alerts:
            print("\nRecent Alerts:")
            for alert in alerts[:3]:
                print(f"  ⚠️  {alert['alert_type']}: {alert['description']}")
        
        print("\nDemo completed!")


def main():
    """Main entry point."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Smart Parking System")
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run demonstration scenario"
    )
    parser.add_argument(
        "--camera",
        type=int,
        default=-1,
        help="Camera ID for live demo (default: disabled)"
    )
    parser.add_argument(
        "--stats",
        action="store_true",
        help="Show current statistics"
    )
    parser.add_argument(
        "--api",
        action="store_true",
        help="Start API server"
    )
    
    args = parser.parse_args()
    
    # Initialize system
    system = SmartParkingSystem()
    
    if args.api:
        # Start API server
        logger.info("Starting API server...")
        import uvicorn
        from api import app
        uvicorn.run(
            app,
            host=settings.API_HOST,
            port=settings.API_PORT
        )
    elif args.camera >= 0:
        # Run camera demo
        system.run_camera_demo(args.camera)
    elif args.demo:
        # Run demo scenario
        system.demo_scenario()
    elif args.stats:
        # Show statistics
        system.show_dashboard_stats()
    else:
        # Default: show help
        print("""
🅿️  Smart Parking System with License Plate Recognition

Usage:
  python main.py --demo      Run demonstration scenario
  python main.py --camera 0  Run live camera demo (camera 0)
  python main.py --stats     Show current statistics
  python main.py --api       Start API server

For more information:
  python main.py --help

API Documentation: http://localhost:8000/docs
Dashboard: http://localhost:8000/dashboard
        """)


if __name__ == "__main__":
    main()
