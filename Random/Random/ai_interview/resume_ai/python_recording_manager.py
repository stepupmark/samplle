# Python Recording Manager
# This replaces most JavaScript logic with Python backend processing

import json
import time
import logging
from datetime import datetime
from django.conf import settings
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.utils.decorators import method_decorator
from django.views import View
import os

logger = logging.getLogger(__name__)

class InterviewRecordingManager:
    """
    Python-based recording manager that handles all recording logic
    Replaces complex JavaScript with simple Python methods
    """
    
    def __init__(self, session_id):
        """Initialize recording manager for interview session"""
        self.session_id = session_id
        self.recording_active = False
        self.voice_question_active = False
        self.current_voice_question = None
        self.recording_start_time = None
        self.voice_question_start_time = None
        
        # Create recording directory
        self.recording_dir = self.create_recording_directory()
        
        logger.info(f"Recording manager initialized for session {session_id}")
    
    def create_recording_directory(self):
        """Create unique directory for this interview recording"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        dir_name = f"session_{self.session_id}_{timestamp}"
        recording_path = os.path.join(settings.MEDIA_ROOT, 'interview_recordings', dir_name)
        
        os.makedirs(recording_path, exist_ok=True)
        
        logger.info(f"Created recording directory: {recording_path}")
        return recording_path
    
    def start_interview_recording(self):
        """Start the main interview recording session"""
        try:
            if self.recording_active:
                return {
                    'success': False, 
                    'message': 'Recording already active'
                }
            
            self.recording_active = True
            self.recording_start_time = datetime.now()
            
            # Initialize recording metadata
            metadata = {
                'session_id': self.session_id,
                'start_time': self.recording_start_time.isoformat(),
                'recording_directory': self.recording_dir,
                'voice_questions': [],
                'proctoring_events': []
            }
            
            # Save initial metadata
            self.save_metadata(metadata)
            
            logger.info(f"Started recording for session {self.session_id}")
            
            return {
                'success': True,
                'message': 'Recording started successfully',
                'recording_id': f"rec_{self.session_id}_{int(time.time())}",
                'start_time': self.recording_start_time.isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error starting recording: {str(e)}")
            return {
                'success': False,
                'message': f'Error starting recording: {str(e)}'
            }
    
    def stop_interview_recording(self):
        """Stop the main interview recording session"""
        try:
            if not self.recording_active:
                return {
                    'success': False,
                    'message': 'No active recording to stop'
                }
            
            end_time = datetime.now()
            duration = (end_time - self.recording_start_time).total_seconds()
            
            # Update metadata with end information
            metadata = self.load_metadata()
            metadata.update({
                'end_time': end_time.isoformat(),
                'total_duration_seconds': duration,
                'recording_completed': True
            })
            
            self.save_metadata(metadata)
            
            self.recording_active = False
            
            logger.info(f"Stopped recording for session {self.session_id}, duration: {duration}s")
            
            return {
                'success': True,
                'message': 'Recording stopped successfully',
                'duration': duration,
                'end_time': end_time.isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error stopping recording: {str(e)}")
            return {
                'success': False,
                'message': f'Error stopping recording: {str(e)}'
            }
    
    def start_voice_question(self, question_id, question_text):
        """Mark the start of a voice question in the recording"""
        try:
            if not self.recording_active:
                return {
                    'success': False,
                    'message': 'Main recording must be active first'
                }
            
            if self.voice_question_active:
                return {
                    'success': False,
                    'message': 'Another voice question is already active'
                }
            
            self.voice_question_active = True
            self.voice_question_start_time = datetime.now()
            
            # Calculate offset from recording start
            offset_seconds = (self.voice_question_start_time - self.recording_start_time).total_seconds()
            
            self.current_voice_question = {
                'question_id': question_id,
                'question_text': question_text,
                'start_timestamp': self.voice_question_start_time.isoformat(),
                'offset_seconds': offset_seconds
            }
            
            logger.info(f"Started voice question {question_id} at offset {offset_seconds}s")
            
            return {
                'success': True,
                'message': 'Voice question started',
                'question_id': question_id,
                'start_time': self.voice_question_start_time.isoformat(),
                'offset_seconds': offset_seconds
            }
            
        except Exception as e:
            logger.error(f"Error starting voice question: {str(e)}")
            return {
                'success': False,
                'message': f'Error starting voice question: {str(e)}'
            }
    
    def end_voice_question(self):
        """Mark the end of current voice question in the recording"""
        try:
            if not self.voice_question_active or not self.current_voice_question:
                return {
                    'success': False,
                    'message': 'No active voice question to end'
                }
            
            end_time = datetime.now()
            end_offset = (end_time - self.recording_start_time).total_seconds()
            duration = (end_time - self.voice_question_start_time).total_seconds()
            
            # Complete the voice question data
            self.current_voice_question.update({
                'end_timestamp': end_time.isoformat(),
                'end_offset_seconds': end_offset,
                'duration_seconds': duration
            })
            
            # Add to metadata
            metadata = self.load_metadata()
            metadata['voice_questions'].append(self.current_voice_question)
            self.save_metadata(metadata)
            
            question_id = self.current_voice_question['question_id']
            
            # Reset voice question state
            self.voice_question_active = False
            completed_question = self.current_voice_question
            self.current_voice_question = None
            
            logger.info(f"Ended voice question {question_id}, duration: {duration}s")
            
            return {
                'success': True,
                'message': 'Voice question ended',
                'question_data': completed_question,
                'duration': duration
            }
            
        except Exception as e:
            logger.error(f"Error ending voice question: {str(e)}")
            return {
                'success': False,
                'message': f'Error ending voice question: {str(e)}'
            }
    
    def process_voice_answer(self, question_id):
        """Process the recorded voice answer using AI"""
        try:
            # Find the question in metadata
            metadata = self.load_metadata()
            question_data = None
            
            for q in metadata['voice_questions']:
                if q['question_id'] == question_id:
                    question_data = q
                    break
            
            if not question_data:
                return {
                    'success': False,
                    'message': f'Voice question {question_id} not found'
                }
            
            # Here we would extract audio segment and process with OpenAI
            # For now, creating mock response (replace with actual OpenAI processing)
            
            ai_evaluation = self.create_mock_ai_evaluation(question_data)
            
            # Update question with AI evaluation
            question_data['ai_evaluation'] = ai_evaluation
            self.save_metadata(metadata)
            
            logger.info(f"Processed voice answer for question {question_id}")
            
            return {
                'success': True,
                'message': 'Voice answer processed successfully',
                'evaluation': ai_evaluation
            }
            
        except Exception as e:
            logger.error(f"Error processing voice answer: {str(e)}")
            return {
                'success': False,
                'message': f'Error processing voice answer: {str(e)}'
            }
    
    def create_mock_ai_evaluation(self, question_data):
        """Create mock AI evaluation (replace with actual OpenAI processing)"""
        return {
            'transcription': f"Mock transcription for question: {question_data['question_text']}",
            'score': 75,
            'feedback': 'Good technical understanding demonstrated',
            'strengths': ['Clear communication', 'Relevant experience'],
            'improvements': ['Could provide more specific examples'],
            'processed_at': datetime.now().isoformat()
        }
    
    def add_proctoring_event(self, event_type, event_data):
        """Add proctoring violation event to recording metadata"""
        try:
            if not self.recording_active:
                return {
                    'success': False,
                    'message': 'No active recording for proctoring event'
                }
            
            event_time = datetime.now()
            offset_seconds = (event_time - self.recording_start_time).total_seconds()
            
            proctoring_event = {
                'event_type': event_type,
                'timestamp': event_time.isoformat(),
                'offset_seconds': offset_seconds,
                'data': event_data
            }
            
            # Add to metadata
            metadata = self.load_metadata()
            metadata['proctoring_events'].append(proctoring_event)
            self.save_metadata(metadata)
            
            logger.info(f"Added proctoring event: {event_type} at {offset_seconds}s")
            
            return {
                'success': True,
                'message': 'Proctoring event recorded',
                'event': proctoring_event
            }
            
        except Exception as e:
            logger.error(f"Error adding proctoring event: {str(e)}")
            return {
                'success': False,
                'message': f'Error adding proctoring event: {str(e)}'
            }
    
    def get_recording_status(self):
        """Get current recording status and statistics"""
        try:
            metadata = self.load_metadata()
            
            current_time = datetime.now()
            if self.recording_active and self.recording_start_time:
                current_duration = (current_time - self.recording_start_time).total_seconds()
            else:
                current_duration = 0
            
            status = {
                'recording_active': self.recording_active,
                'voice_question_active': self.voice_question_active,
                'current_duration': current_duration,
                'voice_questions_count': len(metadata.get('voice_questions', [])),
                'proctoring_events_count': len(metadata.get('proctoring_events', [])),
                'recording_directory': self.recording_dir
            }
            
            if self.voice_question_active and self.current_voice_question:
                voice_duration = (current_time - self.voice_question_start_time).total_seconds()
                status['current_voice_question'] = {
                    'question_id': self.current_voice_question['question_id'],
                    'duration': voice_duration
                }
            
            return {
                'success': True,
                'status': status
            }
            
        except Exception as e:
            logger.error(f"Error getting recording status: {str(e)}")
            return {
                'success': False,
                'message': f'Error getting status: {str(e)}'
            }
    
    def save_metadata(self, metadata):
        """Save recording metadata to JSON file"""
        metadata_file = os.path.join(self.recording_dir, 'metadata.json')
        try:
            with open(metadata_file, 'w') as f:
                json.dump(metadata, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving metadata: {str(e)}")
    
    def load_metadata(self):
        """Load recording metadata from JSON file"""
        metadata_file = os.path.join(self.recording_dir, 'metadata.json')
        try:
            if os.path.exists(metadata_file):
                with open(metadata_file, 'r') as f:
                    return json.load(f)
            else:
                return {'voice_questions': [], 'proctoring_events': []}
        except Exception as e:
            logger.error(f"Error loading metadata: {str(e)}")
            return {'voice_questions': [], 'proctoring_events': []}


# Django Views using the Python Recording Manager
class PythonRecordingView(View):
    """Django view class using Python recording manager"""
    
    def __init__(self):
        super().__init__()
        self.recording_managers = {}  # Store managers by session_id
    
    def get_recording_manager(self, session_id):
        """Get or create recording manager for session"""
        if session_id not in self.recording_managers:
            self.recording_managers[session_id] = InterviewRecordingManager(session_id)
        return self.recording_managers[session_id]
    
    @method_decorator(csrf_exempt)
    def dispatch(self, request, *args, **kwargs):
        return super().dispatch(request, *args, **kwargs)
    
    def post(self, request):
        """Handle all recording operations via POST"""
        try:
            data = json.loads(request.body)
            action = data.get('action')
            session_id = data.get('session_id')
            
            if not session_id:
                return JsonResponse({
                    'success': False,
                    'message': 'session_id is required'
                })
            
            manager = self.get_recording_manager(session_id)
            
            # Route to appropriate method based on action
            if action == 'start_recording':
                result = manager.start_interview_recording()
                
            elif action == 'stop_recording':
                result = manager.stop_interview_recording()
                
            elif action == 'start_voice_question':
                question_id = data.get('question_id')
                question_text = data.get('question_text')
                result = manager.start_voice_question(question_id, question_text)
                
            elif action == 'end_voice_question':
                result = manager.end_voice_question()
                
            elif action == 'process_voice_answer':
                question_id = data.get('question_id')
                result = manager.process_voice_answer(question_id)
                
            elif action == 'add_proctoring_event':
                event_type = data.get('event_type')
                event_data = data.get('event_data', {})
                result = manager.add_proctoring_event(event_type, event_data)
                
            elif action == 'get_status':
                result = manager.get_recording_status()
                
            elif action == 'test_connection':
                result = {
                    'success': True,
                    'message': 'Backend connection successful',
                    'session_id': session_id,
                    'timestamp': datetime.now().isoformat()
                }
                
            else:
                result = {
                    'success': False,
                    'message': f'Unknown action: {action}'
                }
            
            return JsonResponse(result)
            
        except json.JSONDecodeError:
            return JsonResponse({
                'success': False,
                'message': 'Invalid JSON data'
            })
        except Exception as e:
            logger.error(f"Error in recording view: {str(e)}")
            return JsonResponse({
                'success': False,
                'message': f'Server error: {str(e)}'
            })


# Simple Python functions for easy usage
def start_interview_recording(session_id):
    """Simple function to start recording"""
    manager = InterviewRecordingManager(session_id)
    return manager.start_interview_recording()

def stop_interview_recording(session_id):
    """Simple function to stop recording"""
    # Note: In real usage, you'd need to maintain manager instances
    manager = InterviewRecordingManager(session_id)
    return manager.stop_interview_recording()

def start_voice_question(session_id, question_id, question_text):
    """Simple function to start voice question"""
    manager = InterviewRecordingManager(session_id)
    return manager.start_voice_question(question_id, question_text)

def end_voice_question(session_id):
    """Simple function to end voice question"""
    manager = InterviewRecordingManager(session_id)
    return manager.end_voice_question()

def process_voice_answer(session_id, question_id):
    """Simple function to process voice answer"""
    manager = InterviewRecordingManager(session_id)
    return manager.process_voice_answer(question_id)

def add_proctoring_event(session_id, event_type, event_data):
    """Simple function to add proctoring event"""
    manager = InterviewRecordingManager(session_id)
    return manager.add_proctoring_event(event_type, event_data)

def get_recording_status(session_id):
    """Simple function to get recording status"""
    manager = InterviewRecordingManager(session_id)
    return manager.get_recording_status()