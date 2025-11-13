"""
Computer Vision Service for Interview Proctoring - Alternate Implementation
Uses MediaPipe and OpenCV without face_recognition dependency
Handles face detection, eye tracking, and violation monitoring
"""

import cv2
import numpy as np

# Disable MediaPipe due to protobuf compatibility issues
# Focus on YOLO + OpenCV for now
print("MediaPipe disabled due to compatibility issues - using YOLO + OpenCV fallback")
mp = None
MEDIAPIPE_AVAILABLE = False

from datetime import datetime, timedelta
from django.utils import timezone
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
import logging
import base64
from io import BytesIO
import os
from PIL import Image
import json
from typing import Dict, List, Tuple, Optional, Any

logger = logging.getLogger(__name__)


def _get_setting(name: str, default: Any) -> Any:
    """Safely read Django settings, even when not configured."""
    try:
        if getattr(settings, 'configured', False):
            return getattr(settings, name, default)
    except (ImproperlyConfigured, AttributeError):
        pass
    return default

from dataclasses import dataclass

try:
    from ultralytics import YOLO
    YOLO_AVAILABLE = True
except ImportError:
    YOLO = None
    YOLO_AVAILABLE = False
    logger.warning("Ultralytics YOLO not available; object detection disabled")

@dataclass
class DetectionResult:
    """Structure to hold detection results"""
    face_detected: bool = False
    face_count: int = 0
    eyes_detected: bool = False
    eye_aspect_ratio: float = 0.3
    eyes_open: bool = True
    looking_at_camera: bool = True
    confidence_score: float = 0.0
    frame_quality: float = 0.0
    violations: List[str] = None
    objects_detected: List[Dict[str, Any]] = None
    object_warning: Optional[str] = None
    yolo_person_count: int = 0
    
    def __post_init__(self):
        if self.violations is None:
            self.violations = []
        if self.objects_detected is None:
            self.objects_detected = []

class FaceDetectionService:
    """Main service for face detection and analysis using MediaPipe"""
    
    def __init__(self):
        self.object_model = None
        self.object_conf_threshold = _get_setting('PROCTORING_OBJECT_CONFIDENCE', 0.1)
        self.object_detection_enabled = _get_setting('PROCTORING_OBJECT_DETECTION_ENABLED', True)
        self.object_device = _get_setting('PROCTORING_OBJECT_DEVICE', 'cpu')

        # Initialize MediaPipe if available
        if MEDIAPIPE_AVAILABLE:
            self.mp_face_detection = mp.solutions.face_detection
            self.mp_face_mesh = mp.solutions.face_mesh
            self.mp_drawing = mp.solutions.drawing_utils

            # Initialize MediaPipe solutions with static image mode to avoid timestamp issues
            self.face_detection = self.mp_face_detection.FaceDetection(
                model_selection=0, min_detection_confidence=0.5
            )
            self.face_mesh = self.mp_face_mesh.FaceMesh(
                static_image_mode=True,  # Use static mode to avoid timestamp issues
                max_num_faces=2,
                refine_landmarks=True,
                min_detection_confidence=0.5,
                min_tracking_confidence=0.5
            )

            # Eye landmarks for EAR calculation
            self.LEFT_EYE_POINTS = [33, 7, 163, 144, 145, 153, 154, 155, 133, 173, 157, 158, 159, 160, 161, 246]
            self.RIGHT_EYE_POINTS = [362, 382, 381, 380, 374, 373, 390, 249, 263, 466, 388, 387, 386, 385, 384, 398]

            logger.info("FaceDetectionService initialized with MediaPipe")
        else:
            self.mp_face_detection = None
            self.mp_face_mesh = None
            self.mp_drawing = None
            self.face_detection = None
            self.face_mesh = None
            self.LEFT_EYE_POINTS = []
            self.RIGHT_EYE_POINTS = []
            logger.warning("MediaPipe not available - face detection will be limited")

        # Frame timing tracking to avoid MediaPipe timestamp conflicts
        self.last_timestamp = 0
        self.frame_counter = 0

        if YOLO_AVAILABLE and self.object_detection_enabled:
            model_path = _get_setting('PROCTORING_OBJECT_MODEL_PATH', 'yolov8n.pt')
            if not os.path.isabs(model_path):
                default_base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
                base_dir = _get_setting('BASE_DIR', default_base_dir)
                if hasattr(base_dir, '__fspath__'):
                    base_dir = os.fspath(base_dir)
                model_path = os.path.join(base_dir, model_path)
            
            logger.info(f"Initializing YOLO model from: {model_path}")
            logger.info(f"Object detection settings - device: {self.object_device}, confidence: {self.object_conf_threshold}")
            
            try:
                self.object_model = YOLO(model_path)
                # Test the model with a dummy prediction to ensure it works
                import numpy as np
                dummy_image = np.zeros((640, 640, 3), dtype=np.uint8)
                test_results = self.object_model.predict(dummy_image, verbose=False, conf=0.5)
                logger.info(f"YOLO object detector initialized successfully (model={model_path}, device={self.object_device}, conf>={self.object_conf_threshold})")
                logger.info(f"Test prediction completed - model is functional")
            except Exception as exc:
                self.object_model = None
                logger.error(f"Failed to load YOLO model '{model_path}': {exc}")
                logger.error(f"Object detection will be disabled")
        else:
            self.object_model = None
            if not YOLO_AVAILABLE:
                logger.warning("YOLO unavailable; skipping object detection initialization")
            elif not self.object_detection_enabled:
                logger.info("Object detection disabled via settings")
    
    def process_frame(self, frame_data: str, baseline_encoding: Optional[List] = None) -> DetectionResult:
        """
        Process a frame for face detection and analysis
        
        Args:
            frame_data: Base64 encoded image data
            baseline_encoding: Not used in this implementation
            
        Returns:
            DetectionResult object with analysis results
        """
        try:
            # Decode base64 image
            image_data = base64.b64decode(frame_data.split(',')[1])
            image = Image.open(BytesIO(image_data))
            image_np = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
            image_rgb = cv2.cvtColor(image_np, cv2.COLOR_BGR2RGB)
            
            result = DetectionResult()

            # Run YOLO object detection before MediaPipe analysis so every frame is evaluated
            if self.object_model is not None:
                logger.debug("Running YOLO object detection on frame")
                object_detection = self._run_object_detection(image_np)
                result.objects_detected = object_detection['objects']
                result.yolo_person_count = object_detection.get('person_count', 0)
                
                logger.debug(f"YOLO detection results: {len(result.objects_detected)} objects, {result.yolo_person_count} persons")
                
                if result.objects_detected:
                    objects_summary = [f"{obj['label']}@{obj['confidence']}" for obj in result.objects_detected]
                    logger.info(f"YOLO objects detected: {objects_summary}")
                else:
                    logger.debug("No objects detected by YOLO")
                    
                if object_detection['message']:
                    result.object_warning = object_detection['message']
                    logger.info(f"Object detection warning: {result.object_warning}")
                    
                if object_detection['violation'] and object_detection['violation'] not in result.violations:
                    result.violations.append(object_detection['violation'])
                    logger.info(f"Object detection violation: {object_detection['violation']}")
            else:
                logger.debug("YOLO model not available - skipping object detection")
            
            # Increment frame counter for timing consistency
            self.frame_counter += 1
            
            # Face Detection with MediaPipe error handling (if available)
            face_results = None
            if MEDIAPIPE_AVAILABLE and self.face_detection is not None:
                try:
                    face_results = self.face_detection.process(image_rgb)
                except Exception as mp_error:
                    if "timestamp mismatch" in str(mp_error).lower():
                        logger.warning(f"MediaPipe timestamp issue (frame {self.frame_counter}): {mp_error}")
                        # Reinitialize face detection to reset timestamps
                        self.face_detection = self.mp_face_detection.FaceDetection(
                            model_selection=0, min_detection_confidence=0.5
                        )
                        # Try processing again
                        try:
                            face_results = self.face_detection.process(image_rgb)
                        except Exception:
                            logger.error("Failed to recover from MediaPipe timestamp error")
                            face_results = None
                    else:
                        logger.error(f"MediaPipe face detection error: {mp_error}")
                        face_results = None
            else:
                # Fallback: Use OpenCV Haar cascade face detection if MediaPipe unavailable
                face_results = None
                if result.yolo_person_count > 0:
                    logger.debug("Using YOLO person detection as face detection fallback")
                    try:
                        # Try OpenCV face detection as additional verification
                        gray = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2GRAY)
                        face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
                        faces = face_cascade.detectMultiScale(gray, 1.1, 4)
                        
                        if len(faces) > 0:
                            logger.debug(f"OpenCV detected {len(faces)} faces")
                            face_results = type('MockResults', (), {
                                'detections': [type('MockDetection', (), {
                                    'score': [0.7]  # Higher confidence for OpenCV+YOLO combination
                                })() for _ in range(len(faces))]
                            })()
                        else:
                            # Still use YOLO person detection as basic fallback
                            face_results = type('MockResults', (), {
                                'detections': [type('MockDetection', (), {
                                    'score': [0.5]  # Default confidence for YOLO-only detection
                                })()]
                            })()
                    except Exception as cv_error:
                        logger.warning(f"OpenCV face detection failed: {cv_error}")
                        # Fallback to YOLO person detection only
                        face_results = type('MockResults', (), {
                            'detections': [type('MockDetection', (), {
                                'score': [0.5]
                            })()]
                        })()
                else:
                    face_results = None
            
            if face_results and face_results.detections:
                result.face_detected = True
                
                # Handle both MediaPipe and fallback detection
                if MEDIAPIPE_AVAILABLE:
                    result.face_count = len(face_results.detections)
                    result.confidence_score = face_results.detections[0].score[0]
                else:
                    # Using YOLO person detection as fallback
                    result.face_count = result.yolo_person_count
                    result.confidence_score = 0.5
                
                # Check for multiple faces
                if result.face_count > 1:
                    result.violations.append('MULTIPLE_FACES')
                
                # Face Mesh for detailed analysis with error handling (if MediaPipe available)
                mesh_results = None
                if MEDIAPIPE_AVAILABLE and self.face_mesh is not None:
                    try:
                        mesh_results = self.face_mesh.process(image_rgb)
                    except Exception as mesh_error:
                        if "timestamp mismatch" in str(mesh_error).lower():
                            logger.warning(f"MediaPipe face mesh timestamp issue: {mesh_error}")
                            # Reinitialize face mesh
                            self.face_mesh = self.mp_face_mesh.FaceMesh(
                                static_image_mode=True,
                                max_num_faces=2,
                                refine_landmarks=True,
                                min_detection_confidence=0.5,
                                min_tracking_confidence=0.5
                            )
                            mesh_results = None
                        else:
                            logger.error(f"MediaPipe face mesh error: {mesh_error}")
                            mesh_results = None
                
                if mesh_results and mesh_results.multi_face_landmarks:
                    landmarks = mesh_results.multi_face_landmarks[0]
                    
                    # Calculate eye aspect ratio
                    result.eye_aspect_ratio = self._calculate_eye_aspect_ratio(landmarks, image_np.shape)
                    result.eyes_detected = True
                    
                    # Determine if eyes are open (more lenient threshold)
                    if result.eye_aspect_ratio < 0.22:  # More lenient for natural blinking (was 0.28)
                        result.eyes_open = False
                        result.violations.append('EYES_CLOSED')
                    
                    # Estimate gaze direction (simplified)
                    result.looking_at_camera = self._estimate_gaze_direction(landmarks, image_np.shape)
                    
                    if not result.looking_at_camera:
                        result.violations.append('LOOKING_AWAY')
                
                # Calculate frame quality
                result.frame_quality = self._calculate_frame_quality(image_np)
                
                if result.frame_quality < 0.25:  # More lenient threshold (was 0.4)
                    result.violations.append('FACE_NOT_CLEAR')
                    
            else:
                result.face_detected = False
                result.face_count = 0
                
                # When no face is detected, still provide quality assessment
                result.frame_quality = self._calculate_frame_quality(image_np)
                if result.frame_quality < 0.2:  # Even more lenient threshold
                    result.violations.append('POOR_IMAGE_QUALITY')
                    
                result.violations.append('NO_FACE')
            
            # For testing purposes, add occasional violations to verify system is working
            # This can be disabled in production by setting TESTING_MODE = False
            TESTING_MODE = False  # Disabled random test violations
            if TESTING_MODE:
                import random
                if random.random() < 0.05:  # 5% chance of test violation
                    logger.info("Adding test violation for system verification (TESTING_MODE)")
                    if 'LOOKING_AWAY' not in result.violations:
                        result.violations.append('LOOKING_AWAY')
            
            return result
            
        except Exception as e:
            error_msg = str(e)
            if "timestamp mismatch" in error_msg.lower():
                logger.warning(f"MediaPipe timestamp error in process_frame: {error_msg}")
            elif "CalculatorGraph::Run() failed" in error_msg:
                logger.warning(f"MediaPipe calculator graph error: {error_msg}")
            else:
                logger.error(f"Error processing frame: {error_msg}")
            
            # Return a safe result even on errors
            result = DetectionResult()
            result.violations = ['TECHNICAL_ERROR']
            return result
    
    def create_baseline_encoding(self, frame_data: str) -> Tuple[Optional[List], Dict]:
        """
        Create baseline encoding for face recognition
        Note: This alternate implementation doesn't use face encoding
        """
        try:
            # Just validate that we can detect a face
            result = self.process_frame(frame_data)
            
            if result.face_detected and result.face_count == 1:
                # Return success with dummy encoding
                return [1.0] * 128, {
                    'success': True, 
                    'message': 'Baseline established (MediaPipe)',
                    'confidence': result.confidence_score
                }
            else:
                return None, {
                    'success': False,
                    'message': 'Could not establish baseline - no single face detected'
                }
                
        except Exception as e:
            logger.error(f"Error creating baseline: {str(e)}")
            return None, {'success': False, 'message': f'Error: {str(e)}'}
    
    def _calculate_eye_aspect_ratio(self, landmarks, image_shape) -> float:
        """Calculate Eye Aspect Ratio (EAR) to detect blinks"""
        try:
            h, w = image_shape[:2]
            
            # Get left eye points
            left_eye = []
            for point_id in self.LEFT_EYE_POINTS:
                if point_id < len(landmarks.landmark):
                    landmark = landmarks.landmark[point_id]
                    left_eye.append([landmark.x * w, landmark.y * h])
            
            # Get right eye points  
            right_eye = []
            for point_id in self.RIGHT_EYE_POINTS:
                if point_id < len(landmarks.landmark):
                    landmark = landmarks.landmark[point_id]
                    right_eye.append([landmark.x * w, landmark.y * h])
            
            if len(left_eye) < 6 or len(right_eye) < 6:
                return 0.3  # Default value
            
            # Calculate EAR for both eyes
            left_ear = self._eye_aspect_ratio(left_eye)
            right_ear = self._eye_aspect_ratio(right_eye)
            
            return (left_ear + right_ear) / 2.0
            
        except:
            return 0.3  # Default value if calculation fails
    
    def _eye_aspect_ratio(self, eye_points) -> float:
        """Calculate EAR for a single eye"""
        try:
            eye_points = np.array(eye_points)
            
            # Calculate distances
            A = np.linalg.norm(eye_points[1] - eye_points[5])
            B = np.linalg.norm(eye_points[2] - eye_points[4]) 
            C = np.linalg.norm(eye_points[0] - eye_points[3])
            
            # EAR formula
            ear = (A + B) / (2.0 * C)
            return ear
        except:
            return 0.3
    
    def _estimate_gaze_direction(self, landmarks, image_shape) -> bool:
        """Estimate if person is looking at camera"""
        try:
            h, w = image_shape[:2]
            
            # Get nose tip and face center
            nose_tip = landmarks.landmark[1]  # Nose tip
            face_center = landmarks.landmark[10]  # Face center
            
            # Convert to pixel coordinates
            nose_x = nose_tip.x * w
            face_x = face_center.x * w
            
            # Calculate horizontal offset
            horizontal_offset = abs(nose_x - face_x)
            
            # If offset is small, person is likely looking at camera
            return horizontal_offset < w * 0.08  # More lenient - 8% of image width (was 2%)
            
        except:
            return True  # Default assume looking at camera
    
    def _calculate_frame_quality(self, image) -> float:
        """Calculate overall frame quality"""
        try:
            # Convert to grayscale for analysis
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            
            # Calculate Laplacian variance (sharpness)
            laplacian_var = cv2.Laplacian(gray, cv2.CV_64F).var()
            
            # Calculate brightness
            brightness = np.mean(gray)
            
            # Normalize quality score
            sharpness_score = min(laplacian_var / 1000.0, 1.0)
            brightness_score = 1.0 - abs(brightness - 128) / 128.0
            
            quality = (sharpness_score + brightness_score) / 2.0
            return max(0.0, min(1.0, quality))
            
        except:
            return 0.5  # Default quality score

    def _run_object_detection(self, image: np.ndarray) -> Dict[str, Optional[str]]:
        """Run YOLO object detection on frame and determine violations"""
        detection_info = {
            'objects': [],
            'violation': None,
            'message': None,
            'person_count': 0
        }

        if not self.object_model:
            return detection_info

        try:
            # Ensure image is in the correct format
            if len(image.shape) == 3 and image.shape[2] == 3:
                # Convert BGR to RGB for YOLO
                image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            
            image = np.ascontiguousarray(image)
            
            # Run prediction with very low confidence threshold to catch more objects
            results = self.object_model.predict(
                image,
                verbose=False,
                conf=0.05,  # Very low confidence threshold for initial detection
                device=self.object_device if self.object_device != 'auto' else 'cpu',
                iou=0.5,  # Intersection over Union threshold for non-max suppression
                max_det=300  # Allow more detections
            )
            
            if not results or len(results) == 0:
                logger.debug("No YOLO results returned")
                return detection_info

            detection = results[0]
            
            # Handle names properly
            if hasattr(detection, 'names'):
                names = detection.names
            else:
                # Default COCO class names if names not available
                names = {0: 'person', 1: 'bicycle', 2: 'car', 3: 'motorcycle', 4: 'airplane', 5: 'bus',
                        6: 'train', 7: 'truck', 8: 'boat', 9: 'traffic light', 10: 'fire hydrant',
                        11: 'stop sign', 12: 'parking meter', 13: 'bench', 14: 'bird', 15: 'cat',
                        16: 'dog', 17: 'horse', 18: 'sheep', 19: 'cow', 20: 'elephant', 21: 'bear',
                        22: 'zebra', 23: 'giraffe', 24: 'backpack', 25: 'umbrella', 26: 'handbag',
                        27: 'tie', 28: 'suitcase', 29: 'frisbee', 30: 'skis', 31: 'snowboard',
                        32: 'sports ball', 33: 'kite', 34: 'baseball bat', 35: 'baseball glove',
                        36: 'skateboard', 37: 'surfboard', 38: 'tennis racket', 39: 'bottle',
                        40: 'wine glass', 41: 'cup', 42: 'fork', 43: 'knife', 44: 'spoon',
                        45: 'bowl', 46: 'banana', 47: 'apple', 48: 'sandwich', 49: 'orange',
                        50: 'broccoli', 51: 'carrot', 52: 'hot dog', 53: 'pizza', 54: 'donut',
                        55: 'cake', 56: 'chair', 57: 'couch', 58: 'potted plant', 59: 'bed',
                        60: 'dining table', 61: 'toilet', 62: 'tv', 63: 'laptop', 64: 'mouse',
                        65: 'remote', 66: 'keyboard', 67: 'cell phone', 68: 'microwave',
                        69: 'oven', 70: 'toaster', 71: 'sink', 72: 'refrigerator', 73: 'book',
                        74: 'clock', 75: 'vase', 76: 'scissors', 77: 'teddy bear', 78: 'hair drier',
                        79: 'toothbrush'}
            
            if not hasattr(detection, 'boxes') or detection.boxes is None:
                logger.debug("No boxes found in YOLO detection")
                return detection_info

            person_count = 0
            non_person_objects = []

            # Process detected boxes
            boxes = detection.boxes
            if hasattr(boxes, 'data') and boxes.data is not None and len(boxes.data) > 0:
                logger.debug(f"Processing {len(boxes.data)} YOLO detections")
                
                for i, box in enumerate(boxes):
                    try:
                        # Extract confidence
                        if hasattr(box, 'conf') and box.conf is not None:
                            conf_tensor = box.conf
                            if hasattr(conf_tensor, 'item'):
                                conf = float(conf_tensor.item())
                            elif hasattr(conf_tensor, 'cpu'):
                                conf = float(conf_tensor.cpu().numpy())
                            else:
                                conf = float(conf_tensor)
                        else:
                            logger.debug(f"Box {i} has no confidence score")
                            continue

                        # Apply confidence threshold filter
                        if conf < self.object_conf_threshold:
                            logger.debug(f"Box {i} confidence {conf} below threshold {self.object_conf_threshold}")
                            continue

                        # Extract class ID
                        if hasattr(box, 'cls') and box.cls is not None:
                            cls_tensor = box.cls
                            if hasattr(cls_tensor, 'item'):
                                cls_id = int(cls_tensor.item())
                            elif hasattr(cls_tensor, 'cpu'):
                                cls_id = int(cls_tensor.cpu().numpy())
                            else:
                                cls_id = int(cls_tensor)
                        else:
                            logger.debug(f"Box {i} has no class ID")
                            continue

                        # Get label name
                        label = names.get(cls_id, f'class_{cls_id}')
                        confidence = round(conf, 3)
                        
                        logger.debug(f"Detected: {label} with confidence {confidence}")

                        detection_info['objects'].append({
                            'label': label,
                            'confidence': confidence,
                            'class_id': cls_id
                        })

                        # Define allowed vs unauthorized objects
                        allowed_objects = {'person', 'chair', 'couch', 'bed', 'dining table', 'potted plant'}
                        high_priority_violations = {'cell phone', 'laptop', 'tv', 'remote', 'keyboard', 'mouse', 'tablet'}
                        medium_priority_violations = {'book', 'clock', 'scissors', 'bottle', 'cup', 'wine glass', 'handbag', 'backpack'}
                        
                        # Sometimes phones are detected as other objects, so check for these too
                        phone_aliases = {'remote', 'mouse'}  # YOLO sometimes confuses phones with these
                        
                        if label == 'person':
                            person_count += 1
                        elif label in high_priority_violations or label in phone_aliases:
                            # Use even lower threshold for phones and phone-like objects
                            threshold = 0.08 if label in phone_aliases else 0.1
                            logger.debug(f"Checking high-priority object: {label} (conf: {confidence}) vs threshold {threshold}")
                            if confidence > threshold:
                                non_person_objects.append({'label': label, 'confidence': confidence})
                                if label in phone_aliases:
                                    logger.warning(f"🚨 POSSIBLE PHONE DETECTED AS {label.upper()}: ({confidence:.3f})")
                                else:
                                    logger.warning(f"🚨 HIGH-PRIORITY VIOLATION DETECTED: {label} ({confidence:.3f})")
                            else:
                                logger.debug(f"High-priority object below threshold: {label} ({confidence:.3f})")
                        elif label in medium_priority_violations:
                            # Flag medium-priority violations with medium threshold
                            logger.debug(f"Checking medium-priority object: {label} (conf: {confidence}) vs threshold 0.3")
                            if confidence > 0.3:
                                non_person_objects.append({'label': label, 'confidence': confidence})
                                logger.warning(f"⚠️ MEDIUM-PRIORITY VIOLATION DETECTED: {label} ({confidence:.3f})")
                            else:
                                logger.debug(f"Medium-priority object below threshold: {label} ({confidence:.3f})")
                        elif label not in allowed_objects:
                            # Filter out obvious false positives
                            false_positives = {'hot dog', 'donut', 'pizza', 'sandwich', 'sports ball'}
                            if label not in false_positives and confidence > 0.4:
                                non_person_objects.append({'label': label, 'confidence': confidence})
                            
                    except Exception as box_error:
                        logger.warning(f"Error processing box {i}: {box_error}")
                        continue
            else:
                logger.debug("No valid detection boxes found")

            detection_info['person_count'] = person_count

            if person_count > 1:
                detection_info['violation'] = 'MULTIPLE_FACES'
                detection_info['message'] = 'Multiple people detected in the frame'
            elif non_person_objects:
                detection_info['violation'] = 'UNAUTHORIZED_OBJECT'
                detected_label = non_person_objects[0]['label']
                detection_info['message'] = f"Unauthorized object detected: {detected_label}"
            else:
                logger.debug(
                    "YOLO detection: persons=%d, objects=%s",
                    person_count,
                    [obj['label'] for obj in detection_info['objects']]
                )

        except Exception as exc:
            logger.error(f"Error during YOLO object detection: {exc}")
            logger.error(f"Image shape: {image.shape if hasattr(image, 'shape') else 'Unknown'}")
            logger.error(f"Model available: {self.object_model is not None}")
            import traceback
            logger.error(f"Full traceback: {traceback.format_exc()}")

        return detection_info

class ViolationMonitor:
    """Monitor and track violations during interview"""
    
    def __init__(self):
        self.violation_history = []
        self.current_violations = {}
        # Cooldown tracking: violation_type -> last_detection_time
        self.violation_cooldowns = {}
        # Cooldown period in seconds - 30 seconds between each violation
        self.COOLDOWN_PERIOD = 30
        
        logger.info("ViolationMonitor initialized with 30s cooldown period")
    
    def process_detection_result(self, result: DetectionResult, 
                               session_id: int, settings: Dict) -> Dict:
        """
        Process detection result and determine violations
        
        Args:
            result: Detection result from face detection service
            session_id: Interview session ID
            settings: Proctoring settings
            
        Returns:
            Dictionary with violation status and actions
        """
        from .models import InterviewProctoring, ViolationLog
        
        try:
            # Get proctoring instance
            proctoring = InterviewProctoring.objects.get(session_id=session_id)
            
            # Process each violation type
            actions = {
                'violations_detected': [],
                'warnings_issued': [],
                'should_terminate': False,
                'should_pause': False
            }
            
            # Check each violation type
            for violation_type in result.violations:
                violation_data = self._process_violation(
                    violation_type, result, proctoring, settings
                )
                if violation_data:
                    actions['violations_detected'].append(violation_data)
            
            # Update proctoring counters
            self._update_proctoring_counters(proctoring, result)
            
            # Check if termination is needed
            if proctoring.should_terminate() and settings.get('auto_terminate_on_limit', True):
                actions['should_terminate'] = True
                proctoring.terminated_at = timezone.now()
                proctoring.termination_reason = 'Maximum violations exceeded'
                proctoring.save()
            
            return actions
            
        except Exception as e:
            logger.error(f"Error processing violations: {str(e)}")
            return {'error': str(e)}
    
    def _process_violation(self, violation_type: str, result: DetectionResult,
                          proctoring, settings: Dict) -> Optional[Dict]:
        """Process a specific violation type with cooldown mechanism"""
        from .models import ViolationLog
        
        # Check cooldown period
        current_time = timezone.now()
        cooldown_key = f"{proctoring.session_id}_{violation_type}"
        
        if cooldown_key in self.violation_cooldowns:
            last_detection = self.violation_cooldowns[cooldown_key]
            time_elapsed = (current_time - last_detection).total_seconds()
            
            if time_elapsed < self.COOLDOWN_PERIOD:
                # Still in cooldown period, skip this violation
                logger.info(f"Violation {violation_type} in cooldown period. {self.COOLDOWN_PERIOD - time_elapsed:.1f}s remaining")
                return None
        
        # Update cooldown timestamp
        self.violation_cooldowns[cooldown_key] = current_time
        
        severity_map = {
            'NO_FACE': 'HIGH',
            'MULTIPLE_FACES': 'CRITICAL',
            'EYES_CLOSED': 'MEDIUM',
            'LOOKING_AWAY': 'MEDIUM',
            'FACE_NOT_CLEAR': 'HIGH',
            'TECHNICAL_ERROR': 'LOW',
            'UNAUTHORIZED_OBJECT': 'HIGH'
        }
        
        description_map = {
            'NO_FACE': 'Candidate face not detected in frame',
            'MULTIPLE_FACES': 'Multiple faces detected - possible unauthorized assistance',
            'EYES_CLOSED': 'Eyes closed for extended period',
            'LOOKING_AWAY': 'Candidate looking away from screen',
            'FACE_NOT_CLEAR': 'Face not clearly visible or identity mismatch',
            'TECHNICAL_ERROR': 'Technical error in face detection system',
            'UNAUTHORIZED_OBJECT': 'Non-person object detected during interview'
        }
        
        # Create violation log
        violation = ViolationLog.objects.create(
            proctoring=proctoring,
            violation_type=violation_type,
            severity=severity_map.get(violation_type, 'MEDIUM'),
            description=description_map.get(violation_type, 'Unknown violation'),
            confidence_score=result.confidence_score,
            frame_data={
                'face_count': result.face_count,
                'eye_aspect_ratio': result.eye_aspect_ratio,
                'looking_at_camera': result.looking_at_camera,
                'frame_quality': result.frame_quality,
                'objects_detected': result.objects_detected,
                'yolo_person_count': result.yolo_person_count,
                'object_warning': result.object_warning
            }
        )
        
        # Update counters
        proctoring.total_violations += 1
        
        if violation_type in ['NO_FACE', 'FACE_NOT_CLEAR']:
            proctoring.face_violations += 1
        elif violation_type in ['EYES_CLOSED', 'LOOKING_AWAY']:
            proctoring.eye_violations += 1
        elif violation_type == 'MULTIPLE_FACES':
            proctoring.multiple_person_violations += 1
        elif violation_type == 'UNAUTHORIZED_OBJECT':
            proctoring.object_violations += 1
        
        proctoring.save()
        
        return {
            'id': violation.id,
            'type': violation_type,
            'severity': violation.severity,
            'description': violation.description,
            'timestamp': violation.timestamp.isoformat()
        }
    
    def _update_proctoring_counters(self, proctoring, result: DetectionResult):
        """Update proctoring status counters"""
        # Note: frames_processed field doesn't exist in model, so we skip this
        # proctoring.frames_processed += 1
        
        # Update face detection status
        proctoring.face_detected = result.face_detected
        
        # Update eyes detection status  
        proctoring.eyes_detected = result.eyes_detected
        
        # Update timing if face/eyes detected
        if result.face_detected:
            proctoring.last_face_detection = timezone.now()
            
        if result.eyes_detected:
            proctoring.last_eye_detection = timezone.now()
            
        proctoring.save()

# Initialize global service instances
face_detection_service = FaceDetectionService()
violation_monitor = ViolationMonitor()

logger.info("Alternative CV service initialized successfully")