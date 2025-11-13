#!/usr/bin/env python
"""
Test script to debug phone detection specifically
"""
import os
import sys
import django

# Setup Django
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'interview_project.settings')
django.setup()

import numpy as np
import cv2
import base64
from io import BytesIO
from PIL import Image

def test_phone_detection():
    print("=== Phone Detection Test ===")
    
    from resume_ai.cv_service_alternate import face_detection_service
    
    if face_detection_service.object_model is None:
        print("❌ Object model not loaded")
        return
    
    # Test with a more phone-like rectangular object
    test_image = np.zeros((480, 640, 3), dtype=np.uint8)
    
    # Create a phone-like rectangle (narrow and tall)
    cv2.rectangle(test_image, (250, 150), (300, 250), (50, 50, 50), -1)  # Dark phone shape
    cv2.rectangle(test_image, (255, 155), (295, 200), (200, 200, 200), -1)  # Screen
    
    # Add some noise to make it more realistic
    noise = np.random.randint(0, 50, test_image.shape, dtype=np.uint8)
    test_image = cv2.add(test_image, noise)
    
    # Convert to base64
    pil_image = Image.fromarray(cv2.cvtColor(test_image, cv2.COLOR_BGR2RGB))
    buffer = BytesIO()
    pil_image.save(buffer, format='JPEG')
    img_str = base64.b64encode(buffer.getvalue()).decode()
    frame_data = f"data:image/jpeg;base64,{img_str}"
    
    print("Testing with phone-like object...")
    try:
        result = face_detection_service.process_frame(frame_data)
        print(f"Objects detected: {len(result.objects_detected)}")
        
        for obj in result.objects_detected:
            print(f"  - {obj['label']}: {obj['confidence']:.3f}")
            
        if result.object_warning:
            print(f"⚠️ Object warning: {result.object_warning}")
        else:
            print("ℹ️ No object warning generated")
            
        # Check violations
        if result.violations:
            print(f"🚨 Violations: {result.violations}")
        else:
            print("ℹ️ No violations detected")
            
    except Exception as e:
        print(f"❌ Phone detection test failed: {e}")
        import traceback
        traceback.print_exc()

def test_with_real_phone_simulation():
    """Test by loading an actual photo if available, or create a better simulation"""
    print("\n=== Real Phone Simulation ===")
    
    from resume_ai.cv_service_alternate import face_detection_service
    
    # Create a more realistic phone-like image
    test_image = np.ones((480, 640, 3), dtype=np.uint8) * 240  # Light background
    
    # Phone body (black rectangle)
    cv2.rectangle(test_image, (300, 100), (380, 200), (20, 20, 20), -1)
    
    # Screen (slightly lighter)
    cv2.rectangle(test_image, (305, 110), (375, 190), (40, 40, 60), -1)
    
    # Home button
    cv2.circle(test_image, (340, 185), 8, (60, 60, 60), -1)
    
    # Speaker
    cv2.rectangle(test_image, (325, 115), (355, 120), (80, 80, 80), -1)
    
    # Add texture to make it more realistic
    for i in range(10):
        x, y = np.random.randint(0, 640), np.random.randint(0, 480)
        cv2.circle(test_image, (x, y), 1, (200, 200, 200), -1)
    
    # Convert to base64
    pil_image = Image.fromarray(cv2.cvtColor(test_image, cv2.COLOR_BGR2RGB))
    buffer = BytesIO()
    pil_image.save(buffer, format='JPEG')
    img_str = base64.b64encode(buffer.getvalue()).decode()
    frame_data = f"data:image/jpeg;base64,{img_str}"
    
    try:
        result = face_detection_service.process_frame(frame_data)
        print(f"Objects detected: {len(result.objects_detected)}")
        
        phone_detected = False
        for obj in result.objects_detected:
            print(f"  - {obj['label']}: {obj['confidence']:.3f}")
            if obj['label'] in ['cell phone', 'remote', 'mouse']:
                phone_detected = True
                
        if phone_detected:
            print("📱 Phone-like object detected!")
        else:
            print("ℹ️ No phone-like objects detected")
            
        if result.object_warning:
            print(f"⚠️ Object warning: {result.object_warning}")
            
        if result.violations:
            print(f"🚨 Violations: {result.violations}")
            
    except Exception as e:
        print(f"❌ Real phone simulation failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_phone_detection()
    test_with_real_phone_simulation()