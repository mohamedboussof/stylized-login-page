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
