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
