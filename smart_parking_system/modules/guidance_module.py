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
