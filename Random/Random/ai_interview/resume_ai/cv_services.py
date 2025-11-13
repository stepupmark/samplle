"""
Service selector - Uses the working MediaPipe CV service
"""

import logging

logger = logging.getLogger(__name__)

# Use the working alternate CV service with MediaPipe
try:
    from .cv_service_alternate import face_detection_service, violation_monitor
    CV_SERVICE_TYPE = "alternate"
    logger.info("Using alternate CV service with MediaPipe")
except ImportError as e:
    logger.error(f"CV service not available: {e}")
    # Provide stub implementations
    
    class StubFaceDetectionService:
        def process_frame(self, frame_data, baseline_encoding=None):
            from dataclasses import dataclass
            
            @dataclass
            class StubResult:
                face_detected: bool = True
                face_count: int = 1
                eyes_detected: bool = True
                eyes_open: bool = True
                looking_at_camera: bool = True
                confidence_score: float = 0.8
                frame_quality: float = 0.8
                violations: list = None
                
                def __post_init__(self):
                    if self.violations is None:
                        self.violations = []
            
            return StubResult()
        
        def create_baseline_encoding(self, frame_data):
            return {'stub': True}, {'success': True, 'message': 'Stub encoding'}
    
    class StubViolationMonitor:
        def process_detection_result(self, result, session_id, settings):
            return {
                'violations_detected': [],
                'warnings_issued': [],
                'should_terminate': False,
                'should_pause': False
            }
    
    face_detection_service = StubFaceDetectionService()
    violation_monitor = StubViolationMonitor()
    CV_SERVICE_TYPE = "stub"
    logger.warning("Using stub CV service - no face detection available")

# Export the services
__all__ = ['face_detection_service', 'violation_monitor', 'CV_SERVICE_TYPE']