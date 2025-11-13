"""
API Views for Enhanced Recording System
Handles recording session management and voice processing
"""

import json
import logging
from datetime import datetime
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.shortcuts import get_object_or_404
from django.core.files.storage import default_storage
from django.conf import settings
import os

from .models import InterviewSession
from .recording_service import recording_service

logger = logging.getLogger(__name__)

@csrf_exempt
@require_http_methods(["POST"])
def start_recording(request):
    """
    Start recording session for an interview
    """
    try:
        data = json.loads(request.body)
        session_id = data.get('session_id')
        
        if not session_id:
            return JsonResponse({'error': 'Session ID required'}, status=400)
        
        # Get interview session
        try:
            interview_session = InterviewSession.objects.get(id=session_id)
        except InterviewSession.DoesNotExist:
            return JsonResponse({'error': 'Interview session not found'}, status=404)
        
        # Get candidate info
        candidate_info = {
            'name': getattr(interview_session, 'candidate_name', 'Unknown'),
            'session_id': session_id,
            'interview_started': datetime.now().isoformat()
        }
        
        # Start recording session
        result = recording_service.start_recording_session(session_id, candidate_info)
        
        if not result['success']:
            return JsonResponse({'error': result.get('error', 'Failed to start recording')}, status=500)
        
        # Update interview session
        interview_session.recording_started = True
        interview_session.recording_path = result.get('session_folder', '')
        interview_session.save()
        
        return JsonResponse({
            'success': True,
            'message': 'Recording started successfully',
            'session_folder': result.get('session_folder'),
            'video_file': result.get('video_file'),
            'audio_file': result.get('audio_file')
        })
        
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON data'}, status=400)
    except Exception as e:
        logger.error(f"Error starting recording: {e}")
        return JsonResponse({'error': 'Internal server error'}, status=500)

@csrf_exempt
@require_http_methods(["POST"])
def stop_recording(request):
    """
    Stop recording session
    """
    try:
        data = json.loads(request.body)
        session_id = data.get('session_id')
        
        if not session_id:
            return JsonResponse({'error': 'Session ID required'}, status=400)
        
        # Stop recording session
        result = recording_service.stop_recording_session(session_id)
        
        if not result['success']:
            return JsonResponse({'error': result.get('error', 'Failed to stop recording')}, status=500)
        
        # Update interview session
        try:
            interview_session = InterviewSession.objects.get(id=session_id)
            interview_session.recording_completed = True
            interview_session.recording_duration = result.get('duration_seconds', 0)
            interview_session.save()
        except InterviewSession.DoesNotExist:
            logger.warning(f"Interview session {session_id} not found when stopping recording")
        
        return JsonResponse({
            'success': True,
            'message': 'Recording stopped successfully',
            'duration_seconds': result.get('duration_seconds'),
            'video_file': result.get('video_file'),
            'voice_questions_count': result.get('voice_questions_count', 0)
        })
        
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON data'}, status=400)
    except Exception as e:
        logger.error(f"Error stopping recording: {e}")
        return JsonResponse({'error': 'Internal server error'}, status=500)

@csrf_exempt
@require_http_methods(["POST"])
def start_voice_question(request):
    """
    Mark the start of a voice question in recording
    """
    try:
        data = json.loads(request.body)
        session_id = data.get('session_id')
        question_id = data.get('question_id')
        question_text = data.get('question_text', '')
        timestamp_str = data.get('timestamp')
        
        if not all([session_id, question_id]):
            return JsonResponse({'error': 'Session ID and question ID required'}, status=400)
        
        # Parse timestamp
        timestamp = None
        if timestamp_str:
            try:
                timestamp = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
            except ValueError:
                pass
        
        # Add voice question marker
        result = recording_service.add_voice_question_marker(
            session_id, question_id, question_text, timestamp
        )
        
        if not result['success']:
            return JsonResponse({'error': result.get('error', 'Failed to start voice question')}, status=500)
        
        return JsonResponse({
            'success': True,
            'message': 'Voice question started',
            'question_id': question_id,
            'offset_seconds': result.get('offset_seconds')
        })
        
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON data'}, status=400)
    except Exception as e:
        logger.error(f"Error starting voice question: {e}")
        return JsonResponse({'error': 'Internal server error'}, status=500)

@csrf_exempt
@require_http_methods(["POST"])
def end_voice_question(request):
    """
    Mark the end of a voice question in recording
    """
    try:
        data = json.loads(request.body)
        session_id = data.get('session_id')
        question_id = data.get('question_id')
        timestamp_str = data.get('timestamp')
        
        if not all([session_id, question_id]):
            return JsonResponse({'error': 'Session ID and question ID required'}, status=400)
        
        # Parse timestamp
        timestamp = None
        if timestamp_str:
            try:
                timestamp = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
            except ValueError:
                pass
        
        # End voice question
        result = recording_service.end_voice_question(session_id, question_id, timestamp)
        
        if not result['success']:
            return JsonResponse({'error': result.get('error', 'Failed to end voice question')}, status=500)
        
        return JsonResponse({
            'success': True,
            'message': 'Voice question ended',
            'question_id': question_id,
            'start_offset': result.get('start_offset'),
            'end_offset': result.get('end_offset'),
            'duration': result.get('duration'),
            'audio_segment_file': result.get('audio_segment_file')
        })
        
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON data'}, status=400)
    except Exception as e:
        logger.error(f"Error ending voice question: {e}")
        return JsonResponse({'error': 'Internal server error'}, status=500)

@csrf_exempt
@require_http_methods(["POST"])
def process_voice_question(request):
    """
    Process voice answer using OpenAI API
    """
    try:
        data = json.loads(request.body)
        session_id = data.get('session_id')
        question_id = data.get('question_id')
        
        if not all([session_id, question_id]):
            return JsonResponse({'error': 'Session ID and question ID required'}, status=400)
        
        # Get the question text (you might want to get this from database)
        question_text = "Sample voice question"  # Replace with actual question retrieval
        
        # Process voice answer
        result = recording_service.process_voice_answer(session_id, question_id, question_text)
        
        if not result['success']:
            return JsonResponse({'error': result.get('error', 'Failed to process voice answer')}, status=500)
        
        return JsonResponse({
            'success': True,
            'message': 'Voice answer processed',
            'question_id': question_id,
            'transcription': result.get('transcription'),
            'evaluation': result.get('evaluation'),
            'audio_file': result.get('audio_file')
        })
        
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON data'}, status=400)
    except Exception as e:
        logger.error(f"Error processing voice question: {e}")
        return JsonResponse({'error': 'Internal server error'}, status=500)

@csrf_exempt
@require_http_methods(["POST"])
def upload_recording(request):
    """
    Handle recording file upload from InterviewRecorder
    """
    try:
        session_id = request.POST.get('session_id')
        duration = request.POST.get('duration', '0')
        recording_file = request.FILES.get('recording')
        
        if not session_id:
            return JsonResponse({'success': False, 'error': 'Session ID required'}, status=400)
        
        if not recording_file:
            return JsonResponse({'success': False, 'error': 'Recording file required'}, status=400)
        
        # Validate session exists
        try:
            from .models import InterviewSession
            session = InterviewSession.objects.get(id=session_id)
        except InterviewSession.DoesNotExist:
            return JsonResponse({'success': False, 'error': 'Invalid session ID'}, status=404)
        
        # Create session-specific directory
        from django.utils import timezone
        timestamp = timezone.now().strftime("%Y%m%d_%H%M%S")
        upload_subdir = f'interview_recordings/session_{session_id}_{timestamp}'
        upload_dir = os.path.join(settings.MEDIA_ROOT, upload_subdir)
        os.makedirs(upload_dir, exist_ok=True)
        
        # Generate filename
        filename = f'interview_enhanced_{timestamp}.webm'
        full_path = os.path.join(upload_dir, filename)
        relative_path = os.path.join(upload_subdir, filename)
        
        # Save the file
        try:
            with open(full_path, 'wb') as destination:
                for chunk in recording_file.chunks():
                    destination.write(chunk)
        except IOError as e:
            return JsonResponse({'success': False, 'error': f'Failed to save file: {str(e)}'}, status=500)
        
        # Update session with recording information
        session.recording_completed = True
        session.recording_path = relative_path
        session.video_recording = relative_path  # Also update video_recording field
        if duration:
            try:
                session.recording_duration = float(duration)
            except ValueError:
                pass
        session.save()
        
        # Get file size
        file_size = os.path.getsize(full_path)
        size_mb = round(file_size / (1024 * 1024), 2)
        
        logger.info(f"Enhanced recording uploaded for session {session_id}: {relative_path} ({size_mb} MB)")
        
        print(f'✅ Enhanced recording uploaded successfully:')
        print(f'   Session ID: {session_id}')
        print(f'   File: {filename}')
        print(f'   Size: {size_mb} MB')
        print(f'   Path: {full_path}')
        
        return JsonResponse({
            'success': True,
            'message': 'Recording uploaded successfully',
            'file_path': relative_path,
            'duration': float(duration) if duration else 0,
            'size_mb': size_mb,
            'filename': filename
        })
        
    except Exception as e:
        logger.error(f"Error uploading recording: {e}")
        import traceback
        traceback.print_exc()
        return JsonResponse({'success': False, 'error': f'Internal server error: {str(e)}'}, status=500)

@require_http_methods(["GET"])
def get_recording_status(request, session_id):
    """
    Get current recording status for a session
    """
    try:
        result = recording_service.get_session_info(int(session_id))
        
        if not result['success']:
            return JsonResponse({'error': result.get('error', 'Session not found')}, status=404)
        
        return JsonResponse(result)
        
    except ValueError:
        return JsonResponse({'error': 'Invalid session ID'}, status=400)
    except Exception as e:
        logger.error(f"Error getting recording status: {e}")
        return JsonResponse({'error': 'Internal server error'}, status=500)

@csrf_exempt
@require_http_methods(["POST"])
def add_proctoring_event(request):
    """
    Add proctoring event to recording metadata
    """
    try:
        data = json.loads(request.body)
        session_id = data.get('session_id')
        event_type = data.get('event_type')
        event_data = data.get('event_data', {})
        timestamp_str = data.get('timestamp')
        
        if not all([session_id, event_type]):
            return JsonResponse({'error': 'Session ID and event type required'}, status=400)
        
        # Parse timestamp
        timestamp = None
        if timestamp_str:
            try:
                timestamp = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
            except ValueError:
                pass
        
        # Add proctoring event
        result = recording_service.add_proctoring_event(
            session_id, event_type, event_data, timestamp
        )
        
        if not result['success']:
            return JsonResponse({'error': result.get('error', 'Failed to add proctoring event')}, status=500)
        
        return JsonResponse({
            'success': True,
            'message': 'Proctoring event added',
            'event_type': event_type
        })
        
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON data'}, status=400)
    except Exception as e:
        logger.error(f"Error adding proctoring event: {e}")
        return JsonResponse({'error': 'Internal server error'}, status=500)