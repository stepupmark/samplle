"""
New Computer Vision Service for Interview Proctoring
Simple, reliable implementation using MediaPipe and OpenCV
Focuses on core functionality: face detection, eye tracking, and violation monitoring
"""

import cv2
import numpy as np
import mediapipe as mp
from datetime import datetime, timedelta
import logging
import base64
from io import BytesIO
from PIL import Image
import json
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass

logger = logging.getLogger(__name__)

@dataclass
class DetectionResult:
    """Simple structure to hold detection results"""
    face_detected: bool = False
    face_count: int = 0
    eyes_detected: bool = False
    eye_aspect_ratio: float = 0.3
    eyes_open: bool = True
    looking_at_camera: bool = True
    confidence_score: float = 0.0
    frame_quality: float = 0.0
    violations: List[str] = None
    
    def __post_init__(self):
        if self.violations is None:
            self.violations = []

class FaceDetectionService:
    """Streamlined face detection service using MediaPipe"""
    
    def __init__(self):
        logger.info("Initializing new Face Detection Service...")
        
        # Initialize MediaPipe
        self.mp_face_detection = mp.solutions.face_detection
        self.mp_face_mesh = mp.solutions.face_mesh
        
        # Create detection instances with reasonable settings
        self.face_detection = self.mp_face_detection.FaceDetection(
            model_selection=0,  # 0 for close-range detection
            min_detection_confidence=0.7  # Higher confidence for reliability
        )
        
        self.face_mesh = self.mp_face_mesh.FaceMesh(
            static_image_mode=False,
            max_num_faces=2,  # Allow up to 2 faces for multiple person detection
            refine_landmarks=True,
            min_detection_confidence=0.7,
            min_tracking_confidence=0.5
        )
        
        # Eye landmark indices for MediaPipe face mesh
        self.LEFT_EYE = [33, 7, 163, 144, 145, 153, 154, 155, 133, 173, 157, 158, 159, 160, 161, 246]
        self.RIGHT_EYE = [362, 382, 381, 380, 374, 373, 390, 249, 263, 466, 388, 387, 386, 385, 384, 398]
        
        logger.info("✅ Face Detection Service initialized successfully")
    
    def process_frame(self, frame_data: str, baseline_encoding: Optional[List] = None) -> DetectionResult:
        """
        Process a video frame for face detection and analysis
        
        Args:
            frame_data: Base64 encoded image data
            baseline_encoding: Not used in this simple implementation
            
        Returns:
            DetectionResult with analysis results
        """
        try:
            # Decode the base64 image
            if ',' in frame_data:
                frame_data = frame_data.split(',')[1]
            
            image_data = base64.b64decode(frame_data)
            image = Image.open(BytesIO(image_data))
            
            # Convert to OpenCV format
            frame = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            
            # Initialize result
            result = DetectionResult()
            
            # 1. FACE DETECTION
            face_results = self.face_detection.process(rgb_frame)
            
            if face_results.detections:
                result.face_detected = True
                result.face_count = len(face_results.detections)
                result.confidence_score = face_results.detections[0].score[0]
                
                # Check for multiple faces (violation)
                if result.face_count > 1:
                    result.violations.append('MULTIPLE_FACES')
                    logger.warning(f"Multiple faces detected: {result.face_count}")
                
                # 2. DETAILED FACE ANALYSIS
                mesh_results = self.face_mesh.process(rgb_frame)
                
                if mesh_results.multi_face_landmarks:
                    landmarks = mesh_results.multi_face_landmarks[0]
                    
                    # Calculate eye aspect ratio
                    result.eye_aspect_ratio = self._calculate_eye_aspect_ratio(landmarks, frame.shape)
                    result.eyes_detected = True
                    
                    # Check if eyes are closed (lenient threshold)
                    if result.eye_aspect_ratio < 0.20:  # Very lenient
                        result.eyes_open = False
                        result.violations.append('EYES_CLOSED')
                    
                    # Check gaze direction (lenient)
                    result.looking_at_camera = self._check_gaze_direction(landmarks, frame.shape)
                    if not result.looking_at_camera:
                        result.violations.append('LOOKING_AWAY')
                
                # 3. FRAME QUALITY CHECK (very lenient)
                result.frame_quality = self._calculate_frame_quality(frame)
                if result.frame_quality < 0.2:  # Very lenient threshold
                    result.violations.append('FACE_NOT_CLEAR')
                    
            else:
                # No face detected
                result.face_detected = False
                result.face_count = 0
                result.violations.append('NO_FACE')
            
            logger.debug(f"Frame processing result: Face={result.face_detected}, Count={result.face_count}, Violations={result.violations}")
            return result
            
        except Exception as e:
            logger.error(f"Error processing frame: {str(e)}")
            result = DetectionResult()
            result.violations = ['TECHNICAL_ERROR']
            return result
    
    def create_baseline_encoding(self, frame_data: str) -> Tuple[Optional[List], Dict]:
        """
        Create baseline encoding (simplified for MediaPipe)
        """
        try:
            result = self.process_frame(frame_data)
            
            if result.face_detected and result.face_count == 1:
                # Return dummy encoding for compatibility
                return [1.0] * 128, {
                    'success': True, 
                    'message': 'Baseline established successfully',
                    'confidence': result.confidence_score
                }
            else:
                return None, {
                    'success': False,
                    'message': f'Cannot establish baseline - faces detected: {result.face_count}'
                }
                
        except Exception as e:
            logger.error(f"Error creating baseline: {str(e)}")
            return None, {'success': False, 'message': f'Error: {str(e)}'}
    
    def _calculate_eye_aspect_ratio(self, landmarks, image_shape) -> float:
        """Calculate Eye Aspect Ratio for blink detection"""
        try:
            height, width = image_shape[:2]
            
            # Get eye landmark coordinates
            left_eye_points = []
            for idx in self.LEFT_EYE[:6]:  # Use first 6 points for simplicity
                if idx < len(landmarks.landmark):
                    point = landmarks.landmark[idx]
                    left_eye_points.append([point.x * width, point.y * height])
            
            right_eye_points = []
            for idx in self.RIGHT_EYE[:6]:  # Use first 6 points for simplicity
                if idx < len(landmarks.landmark):
                    point = landmarks.landmark[idx]
                    right_eye_points.append([point.x * width, point.y * height])
            
            if len(left_eye_points) >= 6 and len(right_eye_points) >= 6:
                left_ear = self._compute_eye_aspect_ratio(left_eye_points)
                right_ear = self._compute_eye_aspect_ratio(right_eye_points)
                return (left_ear + right_ear) / 2.0
            
            return 0.3  # Default value
            
        except Exception as e:
            logger.debug(f"Error calculating EAR: {e}")
            return 0.3
    
    def _compute_eye_aspect_ratio(self, eye_points) -> float:
        """Compute EAR for a single eye"""
        try:
            eye_points = np.array(eye_points)
            
            # Vertical distances
            A = np.linalg.norm(eye_points[1] - eye_points[5])
            B = np.linalg.norm(eye_points[2] - eye_points[4])
            
            # Horizontal distance
            C = np.linalg.norm(eye_points[0] - eye_points[3])
            
            # EAR calculation
            ear = (A + B) / (2.0 * C)
            return ear
            
        except:
            return 0.3
    
    def _check_gaze_direction(self, landmarks, image_shape) -> bool:
        """Simple gaze direction check"""
        try:
            height, width = image_shape[:2]
            
            # Get nose tip and face center points
            nose_tip = landmarks.landmark[1]  # Nose tip
            face_center = landmarks.landmark[10]  # Face center point
            
            # Convert to pixel coordinates
            nose_x = nose_tip.x * width
            center_x = face_center.x * width
            
            # Calculate horizontal offset
            offset = abs(nose_x - center_x)
            
            # Very lenient threshold - allow significant head movement
            threshold = width * 0.1  # 10% of image width
            return offset < threshold
            
        except:
            return True  # Default to looking at camera
    
    def _calculate_frame_quality(self, image) -> float:
        """Simple frame quality assessment"""
        try:
            # Convert to grayscale
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            
            # Calculate sharpness using Laplacian variance
            laplacian_var = cv2.Laplacian(gray, cv2.CV_64F).var()
            
            # Calculate brightness
            brightness = np.mean(gray)
            
            # Simple quality score (normalized)
            sharpness_score = min(laplacian_var / 500.0, 1.0)  # Lower threshold
            brightness_score = 1.0 - abs(brightness - 128) / 128.0
            
            quality = (sharpness_score + brightness_score) / 2.0
            return max(0.0, min(1.0, quality))
            
        except:
            return 0.5


class ViolationMonitor:
    """Simple violation monitoring system"""
    
    def __init__(self):
        self.violation_history = []
        self.cooldown_periods = {
            'NO_FACE': 30,
            'MULTIPLE_FACES': 30,
            'EYES_CLOSED': 30,
            'LOOKING_AWAY': 30,
            'FACE_NOT_CLEAR': 30,
            'TECHNICAL_ERROR': 30
        }
        self.last_violations = {}
        
        logger.info("✅ Violation Monitor initialized")
    
    def process_detection_result(self, result: DetectionResult, session_id: int, settings: Dict) -> Dict:
        """
        Process detection results and determine violations
        """
        try:
            current_time = datetime.now()
            violations_detected = []
            warnings_issued = []
            
            # Process each violation
            for violation_type in result.violations:
                # Check cooldown
                if self._is_in_cooldown(violation_type, current_time):
                    continue
                
                # Record violation
                violation_data = {
                    'type': violation_type,
                    'timestamp': current_time,
                    'session_id': session_id,
                    'confidence': result.confidence_score,
                    'frame_quality': result.frame_quality
                }
                
                self.violation_history.append(violation_data)
                violations_detected.append(violation_type)
                
                # Issue warning
                warning_message = self._get_violation_message(violation_type)
                warnings_issued.append({
                    'type': violation_type,
                    'message': warning_message,
                    'severity': self._get_violation_severity(violation_type)
                })
                
                # Update cooldown
                self.last_violations[violation_type] = current_time
                
                logger.info(f"Violation detected: {violation_type} for session {session_id}")
            
            # Determine if interview should be terminated or paused
            should_terminate = self._should_terminate_interview(session_id)
            should_pause = self._should_pause_interview(session_id)
            
            return {
                'violations_detected': violations_detected,
                'warnings_issued': warnings_issued,
                'should_terminate': should_terminate,
                'should_pause': should_pause,
                'total_violations': len(self.violation_history),
                'session_violations': len([v for v in self.violation_history if v['session_id'] == session_id])
            }
            
        except Exception as e:
            logger.error(f"Error processing detection result: {str(e)}")
            return {
                'violations_detected': [],
                'warnings_issued': [],
                'should_terminate': False,
                'should_pause': False
            }
    
    def _is_in_cooldown(self, violation_type: str, current_time: datetime) -> bool:
        """Check if violation type is in cooldown period"""
        if violation_type not in self.last_violations:
            return False
        
        cooldown_period = self.cooldown_periods.get(violation_type, 10)
        last_time = self.last_violations[violation_type]
        
        return (current_time - last_time).total_seconds() < cooldown_period
    
    def _get_violation_message(self, violation_type: str) -> str:
        """Get user-friendly violation message"""
        messages = {
            'NO_FACE': 'Please ensure your face is visible in the camera',
            'MULTIPLE_FACES': 'Multiple people detected - only the candidate should be visible',
            'EYES_CLOSED': 'Please keep your eyes open during the interview',
            'LOOKING_AWAY': 'Please look at the camera while answering',
            'FACE_NOT_CLEAR': 'Please improve lighting or camera position for clearer image',
            'TECHNICAL_ERROR': 'Technical issue with face detection - please check your camera'
        }
        return messages.get(violation_type, f'Violation detected: {violation_type}')
    
    def _get_violation_severity(self, violation_type: str) -> str:
        """Get violation severity level"""
        severity_map = {
            'NO_FACE': 'HIGH',
            'MULTIPLE_FACES': 'CRITICAL',
            'EYES_CLOSED': 'MEDIUM',
            'LOOKING_AWAY': 'MEDIUM',
            'FACE_NOT_CLEAR': 'LOW',
            'TECHNICAL_ERROR': 'LOW'
        }
        return severity_map.get(violation_type, 'MEDIUM')
    
    def _should_terminate_interview(self, session_id: int) -> bool:
        """Determine if interview should be terminated based on database settings"""
        from .models import ProctoringSetting, InterviewProctoring
        
        try:
            # Get proctoring settings from database
            settings = ProctoringSetting.objects.first()
            if not settings:
                # Fallback to default if no settings exist
                max_violations = 10
            else:
                max_violations = settings.max_violations_before_termination
            
            # Get actual violation count from database
            try:
                proctoring = InterviewProctoring.objects.get(session_id=session_id)
                total_violations = proctoring.total_violations
            except InterviewProctoring.DoesNotExist:
                # Fallback to in-memory count if no proctoring record exists
                session_violations = [v for v in self.violation_history if v['session_id'] == session_id]
                total_violations = len(session_violations)
            
            # Critical violations (multiple faces) should terminate faster
            session_violations = [v for v in self.violation_history if v['session_id'] == session_id]
            critical_violations = [v for v in session_violations if v['type'] == 'MULTIPLE_FACES']
            if len(critical_violations) >= 2:
                logger.warning(f"Terminating session {session_id}: 2 critical violations (MULTIPLE_FACES)")
                return True
            
            # Check if total violations exceed limit
            if total_violations >= max_violations:
                logger.warning(f"Terminating session {session_id}: {total_violations}/{max_violations} violations")
                return True
            
            return False
            
        except Exception as e:
            logger.error(f"Error checking termination conditions: {str(e)}")
            # Fallback to original logic on error
            session_violations = [v for v in self.violation_history if v['session_id'] == session_id]
            return len(session_violations) >= 10
    
    def _should_pause_interview(self, session_id: int) -> bool:
        """Determine if interview should be paused"""
        recent_time = datetime.now() - timedelta(minutes=2)
        recent_violations = [
            v for v in self.violation_history 
            if v['session_id'] == session_id and v['timestamp'] > recent_time
        ]
        
        # Pause if too many recent violations (using higher threshold)
        return len(recent_violations) >= 10


# Create service instances
face_detection_service = FaceDetectionService()
violation_monitor = ViolationMonitor()

logger.info("✅ New CV Service initialized and ready")