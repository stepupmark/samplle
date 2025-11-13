"""
Proctoring API Views
Handles real-time face detection, violation tracking, and interview monitoring
"""

import json
import logging
from datetime import datetime, timedelta
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.db import transaction

from .models import (
    InterviewSession, InterviewProctoring, ProctoringSetting, 
    ViolationLog, FaceRecognitionData
)
from .cv_services import face_detection_service, violation_monitor, CV_SERVICE_TYPE

logger = logging.getLogger(__name__)

@csrf_exempt
@require_http_methods(["POST"])
def start_proctoring(request, session_id):
    """
    Initialize proctoring for an interview session
    """
    try:
        session = get_object_or_404(InterviewSession, id=session_id)
        
        # Get or create proctoring settings
        settings, created = ProctoringSetting.objects.get_or_create(
            defaults={
                'face_detection_enabled': True,
                'eye_tracking_enabled': True,
                'max_violations_before_termination': 20,
                'audio_monitoring_enabled': True,
                'max_audio_warnings_before_termination': 10,
                'audio_detection_sensitivity': 0.25
            }
        )
        
        # Create or get proctoring instance
        proctoring, created = InterviewProctoring.objects.get_or_create(
            session=session,
            defaults={
                'is_active': True,
                'settings_snapshot': {
                    'face_detection_enabled': settings.face_detection_enabled,
                    'eye_tracking_enabled': settings.eye_tracking_enabled,
                    'max_violations_before_termination': settings.max_violations_before_termination,
                    'face_absence_threshold': settings.face_absence_threshold,
                    'multiple_faces_threshold': settings.multiple_faces_threshold,
                    'eye_closure_threshold': settings.eye_closure_threshold,
                    'looking_away_threshold': settings.looking_away_threshold,
                    'audio_monitoring_enabled': settings.audio_monitoring_enabled,
                    'max_audio_warnings_before_termination': settings.max_audio_warnings_before_termination,
                    'audio_detection_sensitivity': settings.audio_detection_sensitivity,
                }
            }
        )
        
        if not created:
            proctoring.is_active = True
            proctoring.save()
        
        return JsonResponse({
            'success': True,
            'proctoring_id': proctoring.id,
            'settings': proctoring.settings_snapshot,
            'message': 'Proctoring started successfully'
        })
        
    except Exception as e:
        logger.error(f"Error starting proctoring: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def setup_baseline(request, session_id):
    """
    Set up baseline face recognition for the candidate
    """
    try:
        session = get_object_or_404(InterviewSession, id=session_id)
        data = json.loads(request.body)
        frame_data = data.get('frame_data')
        
        if not frame_data:
            return JsonResponse({
                'success': False,
                'error': 'No frame data provided'
            }, status=400)
        
        # Create baseline face encoding
        encoding, metadata = face_detection_service.create_baseline_encoding(frame_data)
        
        if encoding is None:
            return JsonResponse({
                'success': False,
                'error': metadata.get('error', 'Failed to create baseline')
            }, status=400)
        
        # Save baseline to database
        face_data, created = FaceRecognitionData.objects.get_or_create(
            session=session,
            defaults={
                'face_encoding': encoding,
                'reference_image_quality': metadata.get('quality_score', 0),
                'face_detection_confidence': 1.0,
                'calibration_successful': True
            }
        )
        
        if not created:
            face_data.face_encoding = encoding
            face_data.reference_image_quality = metadata.get('quality_score', 0)
            face_data.calibration_successful = True
            face_data.save()
        
        return JsonResponse({
            'success': True,
            'message': 'Baseline setup completed successfully',
            'quality_score': metadata.get('quality_score', 0)
        })
        
    except Exception as e:
        logger.error(f"Error setting up baseline: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def process_frame(request, session_id):
    """
    Process video frame for face detection and violation monitoring
    """
    try:
        session = get_object_or_404(InterviewSession, id=session_id)
        proctoring = get_object_or_404(InterviewProctoring, session=session)
        
        if not proctoring.is_active:
            return JsonResponse({
                'success': False,
                'error': 'Proctoring is not active'
            }, status=400)
        
        # Parse request body with better error handling
        try:
            data = json.loads(request.body)
        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON in process_frame request for session {session_id}: {e}")
            return JsonResponse({
                'success': False,
                'error': 'Invalid JSON data'
            }, status=400)
        
        frame_data = data.get('frame_data')
        
        if not frame_data:
            logger.error(f"No frame data provided in request for session {session_id}")
            return JsonResponse({
                'success': False,
                'error': 'No frame data provided'
            }, status=400)
        
        # Validate frame data format
        if not isinstance(frame_data, str) or not frame_data.startswith('data:image/'):
            logger.error(f"Invalid frame data format for session {session_id}: {type(frame_data)} - {str(frame_data)[:50] if frame_data else 'None'}")
            return JsonResponse({
                'success': False,
                'error': 'Invalid frame data format'
            }, status=400)
        
        # Get baseline encoding if available
        baseline_encoding = None
        try:
            face_data = FaceRecognitionData.objects.get(session=session)
            baseline_encoding = face_data.face_encoding
        except FaceRecognitionData.DoesNotExist:
            pass
        
        # Process frame with computer vision
        detection_result = face_detection_service.process_frame(frame_data, baseline_encoding)
        
        # Monitor violations
        settings = proctoring.settings_snapshot or {}
        violation_actions = violation_monitor.process_detection_result(
            detection_result, session_id, settings
        )
        
        # Add proctoring events to recording metadata using Python recording manager
        if detection_result.violations:
            try:
                from .python_recording_manager import InterviewRecordingManager
                recording_manager = InterviewRecordingManager(session_id)
                
                for violation in detection_result.violations:
                    recording_manager.add_proctoring_event(
                        event_type='VIOLATION_DETECTED',
                        event_data={
                            'violation_type': violation,
                            'face_detected': detection_result.face_detected,
                            'face_count': detection_result.face_count,
                            'confidence_score': detection_result.confidence_score,
                            'total_violations': proctoring.total_violations,
                            'timestamp': datetime.now().isoformat()
                        }
                    )
                logger.info(f"Added proctoring event for session {session_id}: {violation}")
            except Exception as e:
                logger.warning(f"Failed to add proctoring event to recording: {e}")
                # Continue processing even if recording event fails
        
        # Prepare response
        response_data = {
            'success': True,
            'detection': {
                'face_detected': detection_result.face_detected,
                'face_count': detection_result.face_count,
                'eyes_detected': detection_result.eyes_detected,
                'eyes_open': detection_result.eyes_open,
                'looking_at_camera': detection_result.looking_at_camera,
                'confidence_score': detection_result.confidence_score,
                'frame_quality': detection_result.frame_quality,
                'objects_detected': detection_result.objects_detected,
                'object_warning': detection_result.object_warning,
                'yolo_person_count': detection_result.yolo_person_count
            },
            'violations': {
                'current': detection_result.violations,
                'total_count': proctoring.total_violations,
                'violation_percentage': proctoring.get_violation_percentage()
            },
            'actions': violation_actions
        }
        
        # Check if interview should be terminated
        if violation_actions.get('should_terminate'):
            response_data['terminate_interview'] = True
            response_data['termination_reason'] = 'Maximum violations exceeded'
        
        return JsonResponse(response_data)
        
    except Exception as e:
        logger.error(f"Error processing frame: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def stop_proctoring(request, session_id):
    """
    Stop proctoring for an interview session
    """
    try:
        session = get_object_or_404(InterviewSession, id=session_id)
        proctoring = get_object_or_404(InterviewProctoring, session=session)
        
        proctoring.is_active = False
        if not proctoring.terminated_at:
            proctoring.terminated_at = timezone.now()
        proctoring.save()
        
        # Get final statistics
        total_violations = proctoring.total_violations
        violation_breakdown = {
            'face_violations': proctoring.face_violations,
            'eye_violations': proctoring.eye_violations,
            'multiple_person_violations': proctoring.multiple_person_violations,
            'object_violations': proctoring.object_violations
        }
        
        return JsonResponse({
            'success': True,
            'message': 'Proctoring stopped successfully',
            'statistics': {
                'total_violations': total_violations,
                'breakdown': violation_breakdown,
                'session_duration': str(proctoring.terminated_at - proctoring.started_at)
            }
        })
        
    except Exception as e:
        logger.error(f"Error stopping proctoring: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@require_http_methods(["GET"])
def proctoring_status(request, session_id):
    """
    Get current proctoring status and statistics
    """
    try:
        session = get_object_or_404(InterviewSession, id=session_id)
        
        try:
            proctoring = InterviewProctoring.objects.get(session=session)
        except InterviewProctoring.DoesNotExist:
            return JsonResponse({
                'success': True,
                'status': 'not_started',
                'proctoring_enabled': False
            })
        
        # Get recent violations
        recent_violations = ViolationLog.objects.filter(
            proctoring=proctoring
        ).order_by('-timestamp')[:10]
        
        violations_data = [{
            'id': v.id,
            'type': v.violation_type,
            'severity': v.severity,
            'description': v.description,
            'timestamp': v.timestamp.isoformat()
        } for v in recent_violations]
        
        return JsonResponse({
            'success': True,
            'status': 'active' if proctoring.is_active else 'stopped',
            'proctoring_enabled': True,
            'statistics': {
                'total_violations': proctoring.total_violations,
                'face_violations': proctoring.face_violations,
                'eye_violations': proctoring.eye_violations,
                'multiple_person_violations': proctoring.multiple_person_violations,
                'object_violations': proctoring.object_violations,
                'violation_percentage': proctoring.get_violation_percentage(),
                'at_limit': proctoring.is_at_violation_limit()
            },
            'current_status': {
                'face_detected': proctoring.face_detected,
                'eyes_detected': proctoring.eyes_detected,
                'multiple_faces': proctoring.multiple_faces
            },
            'recent_violations': violations_data,
            'settings': proctoring.settings_snapshot
        })
        
    except Exception as e:
        logger.error(f"Error getting proctoring status: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@csrf_exempt  
@require_http_methods(["POST"])
def force_terminate_interview(request, session_id):
    """
    Manually terminate interview due to violations
    """
    try:
        session = get_object_or_404(InterviewSession, id=session_id)
        proctoring = get_object_or_404(InterviewProctoring, session=session)
        
        data = json.loads(request.body)
        reason = data.get('reason', 'Manually terminated by proctor')
        
        with transaction.atomic():
            # Mark proctoring as terminated
            proctoring.is_active = False
            proctoring.terminated_at = timezone.now()
            proctoring.termination_reason = reason
            proctoring.save()
            
            # Mark interview session as completed
            session.completed_at = timezone.now()
            session.save()
            
            # Log the termination as a violation
            ViolationLog.objects.create(
                proctoring=proctoring,
                violation_type='MANUAL_TERMINATION',
                severity='CRITICAL',
                description=reason,
                interview_terminated=True
            )
        
        return JsonResponse({
            'success': True,
            'message': 'Interview terminated successfully',
            'reason': reason
        })
        
    except Exception as e:
        logger.error(f"Error terminating interview: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def log_audio_violation(request, session_id):
    """
    Log audio violations (background voice detection) with 30-second cooldown
    """
    try:
        session = get_object_or_404(InterviewSession, id=session_id)
        
        # Get or create proctoring instance
        proctoring, created = InterviewProctoring.objects.get_or_create(
            session=session,
            defaults={'is_active': True}
        )
        
        # Get proctoring settings from database
        proctoring_settings = ProctoringSetting.objects.first()
        max_audio_warnings = proctoring_settings.max_audio_warnings_before_termination if proctoring_settings else 10
        
        # Parse request data
        data = json.loads(request.body)
        audio_level = data.get('audio_level', 0.0)
        description = data.get('description', 'Background voice detected during interview')
        
        # Check for 30-second cooldown period
        current_time = timezone.now()
        cooldown_period = 30  # 30 seconds
        
        if proctoring.last_audio_violation:
            time_elapsed = (current_time - proctoring.last_audio_violation).total_seconds()
            if time_elapsed < cooldown_period:
                remaining_cooldown = cooldown_period - time_elapsed
                logger.info(f"Audio violation in cooldown period for session {session_id}. {remaining_cooldown:.1f}s remaining")
                return JsonResponse({
                    'success': True,
                    'violation_logged': False,
                    'in_cooldown': True,
                    'cooldown_remaining': remaining_cooldown,
                    'should_terminate': False,
                    'message': f"Audio violation detected but in cooldown period ({remaining_cooldown:.1f}s remaining)"
                })
        
        # Increment audio violation count
        proctoring.audio_violations += 1
        proctoring.last_audio_violation = current_time
        
        # Log the violation
        violation = ViolationLog.objects.create(
            proctoring=proctoring,
            violation_type='BACKGROUND_VOICE',
            severity='HIGH',  # Audio violations are high severity
            description=f"{description} (Warning #{proctoring.audio_violations}/{max_audio_warnings})",
            confidence_score=audio_level,
            frame_data={
                'audio_level': audio_level,
                'violation_count': proctoring.audio_violations,
                'max_audio_warnings': max_audio_warnings,
                'timestamp': current_time.isoformat(),
                'cooldown_applied': True
            },
            warning_issued=True,
            interview_terminated=(proctoring.audio_violations >= max_audio_warnings)
        )
        
        # Update proctoring statistics
        proctoring.total_violations += 1
        
        # Check if interview should be terminated
        if proctoring.audio_violations >= max_audio_warnings:
            proctoring.is_active = False
            proctoring.terminated_at = current_time
            proctoring.termination_reason = f"Interview terminated after {proctoring.audio_violations} background voice violations (limit: {max_audio_warnings})"
            proctoring.save()
            
            logger.warning(f"Interview {session_id} terminated due to audio violations ({proctoring.audio_violations}/{max_audio_warnings})")
            
            return JsonResponse({
                'success': True,
                'violation_logged': True,
                'should_terminate': True,
                'termination_reason': proctoring.termination_reason,
                'audio_violations': proctoring.audio_violations,
                'max_audio_warnings': max_audio_warnings
            })
        
        proctoring.save()
        
        logger.info(f"Audio violation logged for session {session_id} (warning #{proctoring.audio_violations}/{max_audio_warnings})")
        
        return JsonResponse({
            'success': True,
            'violation_logged': True,
            'should_terminate': False,
            'total_violations': proctoring.total_violations,
            'audio_violations': proctoring.audio_violations,
            'max_audio_warnings': max_audio_warnings,
            'next_cooldown_in': cooldown_period
        })
        
    except Exception as e:
        logger.error(f"Error logging audio violation: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def voice_warning(request):
    """
    Handle voice detection warnings from Enhanced Audio Monitoring System with 30-second cooldown
    """
    try:
        data = json.loads(request.body)
        session_id = data.get('session_id')
        audio_level = data.get('audio_level', 0.0)
        baseline_level = data.get('baseline_level', 0.0)
        timestamp = data.get('timestamp', timezone.now().isoformat())
        
        if not session_id:
            return JsonResponse({
                'success': False,
                'error': 'Session ID is required'
            }, status=400)
        
        session = get_object_or_404(InterviewSession, id=session_id)
        
        # Get or create proctoring instance
        proctoring, created = InterviewProctoring.objects.get_or_create(
            session=session,
            defaults={'is_active': True}
        )
        
        # Check for 30-second cooldown period
        current_time = timezone.now()
        cooldown_period = 30  # 30 seconds
        
        if proctoring.last_audio_violation:
            time_elapsed = (current_time - proctoring.last_audio_violation).total_seconds()
            if time_elapsed < cooldown_period:
                remaining_cooldown = cooldown_period - time_elapsed
                logger.info(f"Voice warning in cooldown period for session {session_id}. {remaining_cooldown:.1f}s remaining")
                return JsonResponse({
                    'success': True,
                    'warning_logged': False,
                    'in_cooldown': True,
                    'cooldown_remaining': remaining_cooldown,
                    'message': f"Voice warning detected but in cooldown period ({remaining_cooldown:.1f}s remaining)"
                })
        
        # Get proctoring settings for termination check
        proctoring_settings = ProctoringSetting.objects.first()
        max_audio_warnings = proctoring_settings.max_audio_warnings_before_termination if proctoring_settings else 6
        
        # Increment audio violation count
        proctoring.audio_violations += 1
        proctoring.last_audio_violation = current_time
        
        # Log the voice warning
        violation = ViolationLog.objects.create(
            proctoring=proctoring,
            violation_type='SECONDARY_VOICE_DETECTED',
            severity='HIGH',
            description=f"Secondary voice detected during interview (Warning #{proctoring.audio_violations}/{max_audio_warnings})",
            confidence_score=audio_level,
            frame_data={
                'audio_level': audio_level,
                'baseline_level': baseline_level,
                'warning_count': proctoring.audio_violations,
                'timestamp': timestamp,
                'detection_method': 'enhanced_audio_monitoring',
                'cooldown_applied': True
            },
            warning_issued=True,
            interview_terminated=(proctoring.audio_violations >= max_audio_warnings)
        )
        
        # Update proctoring statistics
        proctoring.total_violations += 1
        
        # Check if interview should be terminated
        should_terminate = proctoring.audio_violations >= max_audio_warnings
        if should_terminate:
            proctoring.is_active = False
            proctoring.terminated_at = current_time
            proctoring.termination_reason = f"Interview terminated after {proctoring.audio_violations} voice warnings (limit: {max_audio_warnings})"
        
        proctoring.save()
        
        logger.warning(f"Voice warning #{proctoring.audio_violations}/{max_audio_warnings} logged for session {session_id} - Audio level: {audio_level:.3f}")
        
        return JsonResponse({
            'success': True,
            'warning_logged': True,
            'warning_count': proctoring.audio_violations,
            'max_audio_warnings': max_audio_warnings,
            'should_terminate': should_terminate,
            'total_violations': proctoring.total_violations,
            'next_cooldown_in': cooldown_period,
            'message': f'Voice warning #{proctoring.audio_violations}/{max_audio_warnings} logged successfully'
        })
        
    except Exception as e:
        logger.error(f"Error logging voice warning: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def terminate_interview(request):
    """
    Terminate interview due to excessive voice warnings or other violations
    """
    try:
        data = json.loads(request.body)
        session_id = data.get('session_id')
        reason = data.get('reason', 'Interview terminated due to policy violations')
        warning_count = data.get('warning_count', 0)
        timestamp = data.get('timestamp', timezone.now().isoformat())
        
        if not session_id:
            return JsonResponse({
                'success': False,
                'error': 'Session ID is required'
            }, status=400)
        
        session = get_object_or_404(InterviewSession, id=session_id)
        
        # Get or create proctoring instance
        proctoring, created = InterviewProctoring.objects.get_or_create(
            session=session,
            defaults={'is_active': True}
        )
        
        # Mark interview as terminated
        proctoring.interview_terminated = True
        proctoring.termination_reason = reason
        proctoring.is_active = False
        proctoring.save()
        
        # Update session status
        session.status = 'terminated'
        session.completed_at = timezone.now()
        session.save()
        
        # Log final termination violation
        ViolationLog.objects.create(
            proctoring=proctoring,
            violation_type='INTERVIEW_TERMINATED',
            severity='CRITICAL',
            description=f"Interview terminated: {reason}",
            confidence_score=1.0,
            frame_data={
                'reason': reason,
                'warning_count': warning_count,
                'timestamp': timestamp,
                'termination_method': 'enhanced_audio_monitoring'
            },
            warning_issued=True,
            interview_terminated=True
        )
        
        logger.critical(f"Interview {session_id} terminated: {reason} (Warnings: {warning_count})")
        
        return JsonResponse({
            'success': True,
            'interview_terminated': True,
            'reason': reason,
            'warning_count': warning_count,
            'session_status': session.status,
            'message': 'Interview terminated successfully'
        })
        
    except Exception as e:
        logger.error(f"Error terminating interview: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)