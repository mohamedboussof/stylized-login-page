"""
Test module for Smart Parking System.
Tests all core modules and functionality.
"""

import pytest
from datetime import datetime, timedelta
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class TestDatabaseModule:
    """Test database module functionality."""
    
    def test_database_initialization(self):
        """Test database manager initialization."""
        from modules.database_module import DatabaseManager
        
        db_manager = DatabaseManager("sqlite:///./data/test_parking.db")
        assert db_manager is not None
        
        session = db_manager.get_session()
        assert session is not None
        
        db_manager.close_session(session)
    
    def test_create_vehicle(self):
        """Test vehicle creation."""
        from modules.database_module import (
            DatabaseManager, Vehicle, create_vehicle
        )
        
        db_manager = DatabaseManager("sqlite:///./data/test_parking.db")
        session = db_manager.get_session()
        
        try:
            vehicle = create_vehicle(
                session,
                license_plate="TEST123",
                vehicle_type="sedan",
                color="blue"
            )
            
            assert vehicle is not None
            assert vehicle.license_plate == "TEST123"
            assert vehicle.vehicle_type == "sedan"
        finally:
            db_manager.close_session(session)
    
    def test_get_vehicle_by_plate(self):
        """Test retrieving vehicle by license plate."""
        from modules.database_module import (
            DatabaseManager, get_vehicle_by_plate, create_vehicle
        )
        
        db_manager = DatabaseManager("sqlite:///./data/test_parking.db")
        session = db_manager.get_session()
        
        try:
            # Create test vehicle
            vehicle = create_vehicle(
                session,
                license_plate="FINDME",
                vehicle_type="suv"
            )
            
            # Retrieve it
            found = get_vehicle_by_plate(session, "FINDME")
            
            assert found is not None
            assert found.id == vehicle.id
        finally:
            db_manager.close_session(session)


class TestLPRModule:
    """Test LPR module functionality."""
    
    def test_lpr_initialization(self):
        """Test LPR module initialization."""
        from modules.lpr_module import LPRModule
        
        lpr = LPRModule(use_yolo=False, use_easyocr=False)
        assert lpr is not None
    
    def test_clean_plate_text(self):
        """Test plate text cleaning."""
        from modules.lpr_module import LPRModule
        
        lpr = LPRModule(use_yolo=False, use_easyocr=False)
        
        # Test various inputs
        assert lpr._clean_plate_text("ABC123") == "ABC123"
        assert lpr._clean_plate_text("abc 123!") == "ABC123"
        assert lpr._clean_plate_text("AB CD 12 34") == "ABCD1234"
    
    def test_validate_plate_format(self):
        """Test plate format validation."""
        from modules.lpr_module import LPRModule
        
        lpr = LPRModule(use_yolo=False, use_easyocr=False)
        
        # Valid plates
        assert lpr._validate_plate_format("ABC123") == True
        assert lpr._validate_plate_format("AB12CD34") == True
        
        # Invalid plates
        assert lpr._validate_plate_format("") == False
        assert lpr._validate_plate_format("AB") == False


class TestSecurityModule:
    """Test security module functionality."""
    
    def test_security_initialization(self):
        """Test security module initialization."""
        from modules.security_module import SecurityModule
        from modules.database_module import DatabaseManager
        
        db_manager = DatabaseManager("sqlite:///./data/test_parking.db")
        security = SecurityModule(db_manager)
        
        assert security is not None
    
    def test_fake_plate_detection(self):
        """Test fake plate detection."""
        from modules.security_module import SecurityModule
        from modules.database_module import DatabaseManager
        
        db_manager = DatabaseManager("sqlite:///./data/test_parking.db")
        security = SecurityModule(db_manager)
        
        # Test with good confidence
        result = security.detect_fake_plate(
            plate_text="ABC123",
            ocr_confidence=0.9,
            detection_confidence=0.9
        )
        
        assert result['is_suspicious'] == False
        assert result['risk_score'] < 0.5
        
        # Test with low confidence
        result = security.detect_fake_plate(
            plate_text="ABC123",
            ocr_confidence=0.3,
            detection_confidence=0.3
        )
        
        assert result['risk_score'] > 0.3
    
    def test_suspicious_pattern_detection(self):
        """Test suspicious pattern detection."""
        from modules.security_module import SecurityModule
        from modules.database_module import DatabaseManager
        
        db_manager = DatabaseManager("sqlite:///./data/test_parking.db")
        security = SecurityModule(db_manager)
        
        # Test repeated characters
        assert security._has_suspicious_pattern("AAAA") == True
        assert security._has_suspicious_pattern("0000") == True
        
        # Test normal plates
        assert security._has_suspicious_pattern("ABC123") == False


class TestAnalyticsModule:
    """Test analytics module functionality."""
    
    def test_analytics_initialization(self):
        """Test analytics module initialization."""
        from modules.analytics_module import AnalyticsModule
        from modules.database_module import DatabaseManager
        
        db_manager = DatabaseManager("sqlite:///./data/test_parking.db")
        analytics = AnalyticsModule(db_manager)
        
        assert analytics is not None
    
    def test_occupancy_stats(self):
        """Test occupancy statistics retrieval."""
        from modules.analytics_module import AnalyticsModule
        from modules.database_module import DatabaseManager
        
        db_manager = DatabaseManager("sqlite:///./data/test_parking.db")
        analytics = AnalyticsModule(db_manager)
        
        stats = analytics.get_occupancy_stats()
        
        assert 'total_spots' in stats
        assert 'occupied_spots' in stats
        assert 'available_spots' in stats
        assert 'occupancy_rate' in stats


class TestPaymentModule:
    """Test payment module functionality."""
    
    def test_payment_initialization(self):
        """Test payment module initialization."""
        from modules.payment_module import PaymentModule
        from modules.database_module import DatabaseManager
        
        db_manager = DatabaseManager("sqlite:///./data/test_parking.db")
        payment = PaymentModule(db_manager)
        
        assert payment is not None
    
    def test_fee_calculation(self):
        """Test parking fee calculation."""
        from modules.payment_module import PaymentModule
        from modules.database_module import DatabaseManager
        
        db_manager = DatabaseManager("sqlite:///./data/test_parking.db")
        payment = PaymentModule(db_manager)
        
        # Test 2-hour parking
        entry_time = datetime.utcnow() - timedelta(hours=2)
        fee_info = payment.calculate_parking_fee(entry_time)
        
        assert fee_info['duration_hours'] >= 2.0
        assert fee_info['final_fee'] >= payment.minimum_fee
        
        # Test minimum fee
        entry_time = datetime.utcnow() - timedelta(minutes=15)
        fee_info = payment.calculate_parking_fee(entry_time)
        
        assert fee_info['final_fee'] >= payment.minimum_fee


class TestGuidanceModule:
    """Test guidance module functionality."""
    
    def test_guidance_initialization(self):
        """Test guidance module initialization."""
        from modules.guidance_module import GuidanceModule
        from modules.database_module import DatabaseManager
        
        db_manager = DatabaseManager("sqlite:///./data/test_parking.db")
        guidance = GuidanceModule(db_manager)
        
        assert guidance is not None
    
    def test_find_nearest_spot(self):
        """Test finding nearest available spot."""
        from modules.guidance_module import GuidanceModule
        from modules.database_module import DatabaseManager
        
        db_manager = DatabaseManager("sqlite:///./data/test_parking.db")
        guidance = GuidanceModule(db_manager)
        
        spot = guidance.find_nearest_available_spot()
        
        # Should return a spot or None if lot is full
        # Just verify it doesn't crash
        assert spot is None or hasattr(spot, 'spot_number')


class TestIntegration:
    """Integration tests for the complete system."""
    
    def test_full_entry_exit_flow(self):
        """Test complete vehicle entry and exit flow."""
        from modules.database_module import (
            DatabaseManager, Vehicle, ParkingEntry, 
            ParkingSpot, EntryStatus
        )
        from modules.payment_module import PaymentModule
        from modules.guidance_module import GuidanceModule
        
        db_manager = DatabaseManager("sqlite:///./data/test_parking.db")
        session = db_manager.get_session()
        
        try:
            # Create vehicle
            vehicle = Vehicle(
                license_plate="INTEGRATION_TEST",
                vehicle_type="sedan"
            )
            session.add(vehicle)
            session.commit()
            session.refresh(vehicle)
            
            # Find available spot
            guidance = GuidanceModule(db_manager)
            spot = guidance.find_nearest_available_spot()
            
            if spot:
                # Create entry
                entry = ParkingEntry(
                    vehicle_id=vehicle.id,
                    license_plate=vehicle.license_plate,
                    camera_id=0,
                    parking_spot=spot.spot_number,
                    status=EntryStatus.ACTIVE
                )
                session.add(entry)
                
                # Update spot
                spot.is_occupied = True
                spot.current_vehicle_id = vehicle.id
                
                session.commit()
                
                # Process exit
                payment = PaymentModule(db_manager)
                result = payment.process_exit_payment(entry.id)
                
                assert result['success'] == True
                assert result['amount'] >= 0
            
        finally:
            db_manager.close_session(session)


def run_tests():
    """Run all tests."""
    pytest.main([__file__, "-v"])


if __name__ == "__main__":
    run_tests()
