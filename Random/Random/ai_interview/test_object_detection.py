#!/usr/bin/env python
"""
Test script to debug object detection issues
"""
import os
import sys
import django

# Setup Django
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'interview_project.settings')
django.setup()

from django.conf import settings
import numpy as np
import cv2
import base64
from io import BytesIO
from PIL import Image

def test_object_detection():
    print("=== Object Detection Test ===")
    
    # Check YOLO availability
    try:
        from ultralytics import YOLO
        print("✅ YOLO import successful")
    except Exception as e:
        print(f"❌ YOLO import failed: {e}")
        return False
    
    # Check CV service
    try:
        from resume_ai.cv_service_alternate import face_detection_service
        print("✅ CV service import successful")
        
        print(f"Object model available: {face_detection_service.object_model is not None}")
        print(f"Object detection enabled: {face_detection_service.object_detection_enabled}")
        print(f"Object confidence threshold: {face_detection_service.object_conf_threshold}")
        print(f"Object device: {face_detection_service.object_device}")
        
        if face_detection_service.object_model is None:
            print("❌ Object model is None - checking initialization...")
            
            # Check settings
            print(f"PROCTORING_OBJECT_DETECTION_ENABLED: {getattr(settings, 'PROCTORING_OBJECT_DETECTION_ENABLED', 'Not set (default: True)')}")
            print(f"PROCTORING_OBJECT_CONFIDENCE: {getattr(settings, 'PROCTORING_OBJECT_CONFIDENCE', 'Not set (default: 0.1)')}")
            print(f"PROCTORING_OBJECT_MODEL_PATH: {getattr(settings, 'PROCTORING_OBJECT_MODEL_PATH', 'Not set (default: yolov8n.pt)')}")
            
            # Try manual initialization
            print("\nTrying manual YOLO initialization...")
            try:
                model = YOLO('yolov8n.pt')
                print("✅ Manual YOLO model load successful")
                
                # Test with dummy image
                dummy_image = np.zeros((640, 640, 3), dtype=np.uint8)
                results = model.predict(dummy_image, verbose=False, conf=0.5)
                print("✅ Manual YOLO prediction successful")
                
            except Exception as e:
                print(f"❌ Manual YOLO test failed: {e}")
                import traceback
                traceback.print_exc()
        
        else:
            print("✅ Object model is loaded")
            
            # Test with a dummy frame
            print("\nTesting object detection with dummy frame...")
            
            # Create a test image with some objects
            test_image = np.zeros((480, 640, 3), dtype=np.uint8)
            # Add some simple shapes that might be detected
            cv2.rectangle(test_image, (100, 100), (200, 200), (255, 255, 255), -1)
            cv2.circle(test_image, (400, 300), 50, (128, 128, 128), -1)
            
            # Convert to base64 (like the real system does)
            pil_image = Image.fromarray(cv2.cvtColor(test_image, cv2.COLOR_BGR2RGB))
            buffer = BytesIO()
            pil_image.save(buffer, format='JPEG')
            img_str = base64.b64encode(buffer.getvalue()).decode()
            frame_data = f"data:image/jpeg;base64,{img_str}"
            
            # Process the frame
            try:
                result = face_detection_service.process_frame(frame_data)
                print(f"✅ Frame processing successful")
                print(f"Objects detected: {len(result.objects_detected)}")
                print(f"Object details: {result.objects_detected}")
                print(f"YOLO person count: {result.yolo_person_count}")
                if result.object_warning:
                    print(f"Object warning: {result.object_warning}")
                
            except Exception as e:
                print(f"❌ Frame processing failed: {e}")
                import traceback
                traceback.print_exc()
        
    except Exception as e:
        print(f"❌ CV service test failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    return True

if __name__ == "__main__":
    test_object_detection()