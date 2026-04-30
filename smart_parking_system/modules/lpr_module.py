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
