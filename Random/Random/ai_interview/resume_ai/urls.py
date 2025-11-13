from django.shortcuts import redirect
from django.urls import path
from . import views
from . import proctoring_views
from . import recording_views
from . import video_views
from .python_recording_manager import PythonRecordingView

def root_redirect(request):
    return redirect('upload_resume')

def scorecard_redirect(request):
    # Handle legacy show_scorecard URLs by redirecting to the correct scorecard URL
    session_id = request.GET.get('session_id')
    if session_id:
        return redirect(f'/scorecard/?session_id={session_id}')
    return redirect('show_scorecard')

urlpatterns = [
    path('', root_redirect, name='root_redirect'),
    path('upload/', views.upload_resume, name='upload_resume'),
    path('suggest_roles/<int:resume_id>/', views.suggest_roles, name='suggest_roles'),
    path('interview/', views.start_interview, name='start_interview'),
    path('interview/<int:session_id>/', views.start_interview, name='start_interview_with_id'),
    path('scorecard/', views.show_scorecard, name='show_scorecard'),
    path('scorecard/<int:session_id>/', views.show_scorecard, name='show_scorecard_with_id'),
    path('show_scorecard/', scorecard_redirect, name='legacy_scorecard_redirect'),  # Legacy redirect
    path('interview-terminated/', views.interview_terminated, name='interview_terminated'),
    
    
    path('python-demo/', views.python_recording_demo, name='python_recording_demo'),
    
    
    path('video_test/', views.video_test, name='video_test'),
    
    
    path('debug-questions/<int:session_id>/', views.debug_questions_simple, name='debug_questions_simple'),
    path('debug-scorecard/<int:session_id>/', views.debug_scorecard_data, name='debug_scorecard_data'),
    
    
    path('proctoring-debug/', views.proctoring_debug, name='proctoring_debug'),
    path('recording-debug/', views.recording_debug, name='recording_debug'),
    path('screen-recording-diagnostic/', views.screen_recording_diagnostic, name='screen_recording_diagnostic'),
    
    # Audio test page (removed - use browser console for testing)
    
    
    path('api/proctoring/start/<int:session_id>/', proctoring_views.start_proctoring, name='start_proctoring'),
    path('api/proctoring/baseline/<int:session_id>/', proctoring_views.setup_baseline, name='setup_baseline'),
    path('api/proctoring/process/<int:session_id>/', proctoring_views.process_frame, name='process_frame'),
    path('api/proctoring/stop/<int:session_id>/', proctoring_views.stop_proctoring, name='stop_proctoring'),
    path('api/proctoring/status/<int:session_id>/', proctoring_views.proctoring_status, name='proctoring_status'),
    path('api/proctoring/terminate/<int:session_id>/', proctoring_views.force_terminate_interview, name='force_terminate'),
    path('api/proctoring/log-audio-violation/<int:session_id>/', proctoring_views.log_audio_violation, name='log_audio_violation'),
    
    # Enhanced Audio Monitoring endpoints
    path('api/proctoring/voice-warning/', proctoring_views.voice_warning, name='voice_warning'),
    path('api/proctoring/terminate-interview/', proctoring_views.terminate_interview, name='terminate_interview'),
    
    
    path('api/recording/start/', recording_views.start_recording, name='start_recording'),
    path('api/recording/stop/', recording_views.stop_recording, name='stop_recording'),
    path('api/recording/voice-question/start/', recording_views.start_voice_question, name='start_voice_question'),
    path('api/recording/voice-question/end/', recording_views.end_voice_question, name='end_voice_question'),
    path('api/recording/voice-question/process/', recording_views.process_voice_question, name='process_voice_question'),
    path('api/recording/upload/', recording_views.upload_recording, name='upload_recording'),
    path('api/recording/status/<int:session_id>/', recording_views.get_recording_status, name='recording_status'),
    path('api/recording/proctoring-event/', recording_views.add_proctoring_event, name='add_proctoring_event'),
    
    
    path('api/python-recording/', PythonRecordingView.as_view(), name='python_recording'),
    
    
    path('api/process-simple-voice/', views.process_simple_voice, name='process_simple_voice'),
    
    
    path('api/save-interview-recording/', views.save_interview_recording, name='save_interview_recording'),
    path('api/save-voice-answer/', views.save_voice_answer, name='save_voice_answer'),
    
    # Real-time answer saving endpoint
    path('api/save-answer/', views.save_answer, name='save_answer'),
    path('api/save-answer-realtime/', views.save_answer_realtime, name='save_answer_realtime'),
    
    path('debug/questions/<int:session_id>/', views.debug_questions, name='debug_questions'),
    path('debug/json/<int:session_id>/', views.debug_json, name='debug_json'),
    path('debug/scorecard/<int:session_id>/', views.debug_scorecard_data, name='debug_scorecard_data'),
    path('test/questions/', views.test_questions, name='test_questions'),
    
    # Audio diagnostic tool
    path('audio-diagnostic/', views.audio_diagnostic, name='audio_diagnostic'),
    
    path('api/video/upload/', video_views.upload_video, name='upload_video'),
    path('api/recording/info/<int:session_id>/', video_views.get_video_info, name='get_video_info'),
    path('api/recording/list/', video_views.list_recordings, name='list_recordings'),
]
