"""
Video upload and management views for interview recordings
"""
import os
import json
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.conf import settings
from django.core.files.storage import default_storage
from django.utils import timezone
from .models import InterviewSession

@csrf_exempt
@require_http_methods(["POST"])
def upload_video(request):
    """
    Handle video file upload from interview recordings
    """
    try:
        # Get session ID
        session_id = request.POST.get('session_id')
        if not session_id:
            return JsonResponse({
                'success': False,
                'message': 'Session ID is required'
            }, status=400)
        
        # Get video file
        video_file = request.FILES.get('video_file')
        if not video_file:
            return JsonResponse({
                'success': False,
                'message': 'Video file is required'
            }, status=400)
        
        # Validate session exists
        try:
            session = InterviewSession.objects.get(id=session_id)
        except InterviewSession.DoesNotExist:
            return JsonResponse({
                'success': False,
                'message': 'Invalid session ID'
            }, status=404)
        
        # Create recordings directory if it doesn't exist
        recordings_dir = os.path.join(settings.MEDIA_ROOT, 'interview_recordings')
        os.makedirs(recordings_dir, exist_ok=True)
        
        # Generate unique filename
        timestamp = timezone.now().strftime('%Y%m%d_%H%M%S')
        filename = f"interview_session_{session_id}_{timestamp}.webm"
        file_path = os.path.join(recordings_dir, filename)
        
        # Save file to disk
        with open(file_path, 'wb') as f:
            for chunk in video_file.chunks():
                f.write(chunk)
        
        # Update session with video file path
        relative_path = os.path.join('interview_recordings', filename)
        session.video_recording = relative_path
        session.save()
        
        # Get file size for logging
        file_size = os.path.getsize(file_path)
        file_size_mb = round(file_size / (1024 * 1024), 2)
        
        print(f"✅ Video uploaded successfully:")
        print(f"   Session ID: {session_id}")
        print(f"   File: {filename}")
        print(f"   Size: {file_size_mb} MB")
        print(f"   Path: {file_path}")
        
        return JsonResponse({
            'success': True,
            'message': 'Video uploaded successfully',
            'file_path': relative_path,
            'file_size': file_size,
            'file_size_mb': file_size_mb
        })
        
    except Exception as e:
        print(f"❌ Error uploading video: {str(e)}")
        return JsonResponse({
            'success': False,
            'message': f'Error uploading video: {str(e)}'
        }, status=500)

@require_http_methods(["GET"])
def get_video_info(request, session_id):
    """
    Get information about a video recording for a session
    """
    try:
        session = InterviewSession.objects.get(id=session_id)
        
        if not session.video_recording:
            return JsonResponse({
                'success': False,
                'message': 'No video recording found for this session'
            }, status=404)
        
        # Get full path
        full_path = os.path.join(settings.MEDIA_ROOT, session.video_recording)
        
        # Check if file exists
        if not os.path.exists(full_path):
            return JsonResponse({
                'success': False,
                'message': 'Video file not found on disk'
            }, status=404)
        
        # Get file info
        file_size = os.path.getsize(full_path)
        file_size_mb = round(file_size / (1024 * 1024), 2)
        
        return JsonResponse({
            'success': True,
            'video_path': session.video_recording,
            'file_size': file_size,
            'file_size_mb': file_size_mb,
            'created': session.created_at.isoformat(),
            'session_id': session_id
        })
        
    except InterviewSession.DoesNotExist:
        return JsonResponse({
            'success': False,
            'message': 'Session not found'
        }, status=404)
    except Exception as e:
        print(f"❌ Error getting video info: {str(e)}")
        return JsonResponse({
            'success': False,
            'message': f'Error: {str(e)}'
        }, status=500)

@require_http_methods(["GET"])
def list_recordings(request):
    """
    List all interview recordings
    """
    try:
        sessions_with_videos = InterviewSession.objects.exclude(
            video_recording__isnull=True
        ).exclude(
            video_recording__exact=''
        ).order_by('-created_at')
        
        recordings = []
        for session in sessions_with_videos:
            # Check if file exists
            full_path = os.path.join(settings.MEDIA_ROOT, session.video_recording)
            file_exists = os.path.exists(full_path)
            
            file_size = 0
            file_size_mb = 0
            if file_exists:
                file_size = os.path.getsize(full_path)
                file_size_mb = round(file_size / (1024 * 1024), 2)
            
            recordings.append({
                'session_id': session.id,
                'video_path': session.video_recording,
                'file_exists': file_exists,
                'file_size': file_size,
                'file_size_mb': file_size_mb,
                'created': session.created_at.isoformat(),
                'score': session.score,
                'violations_count': session.proctoring_events.count()
            })
        
        return JsonResponse({
            'success': True,
            'recordings': recordings,
            'total_count': len(recordings)
        })
        
    except Exception as e:
        print(f"❌ Error listing recordings: {str(e)}")
        return JsonResponse({
            'success': False,
            'message': f'Error: {str(e)}'
        }, status=500)