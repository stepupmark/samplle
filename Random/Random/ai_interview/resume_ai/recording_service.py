"""
Enhanced Recording Service for Interview System
Handles continuous video/audio recording and voice question processing
"""

import os
import json
import base64
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from pathlib import Path

logger = logging.getLogger(__name__)

class InterviewRecordingService:
    """
    Manages continuous video/audio recording during interviews
    """
    
    def __init__(self):
        self.recording_sessions = {}  # session_id -> recording_info
        self.audio_segments = {}      # session_id -> list of audio segments
        self.recording_base_path = Path("media/interview_recordings")
        self.recording_base_path.mkdir(parents=True, exist_ok=True)
        
    def start_recording_session(self, session_id: int, candidate_info: Dict) -> Dict:
        """
        Initialize recording session for an interview
        """
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            session_folder = self.recording_base_path / f"session_{session_id}_{timestamp}"
            session_folder.mkdir(parents=True, exist_ok=True)
            
            recording_info = {
                'session_id': session_id,
                'candidate_name': candidate_info.get('name', 'Unknown'),
                'start_time': datetime.now(),
                'session_folder': str(session_folder),
                'recording_type': 'enhanced',  # New enhanced recording type
                
                # Enhanced recording files
                'screen_recording_file': str(session_folder / f"screen_capture_{timestamp}.webm"),
                'camera_recording_file': str(session_folder / f"camera_feed_{timestamp}.webm"),
                'combined_recording_file': str(session_folder / f"interview_combined_{timestamp}.webm"),
                'microphone_audio_file': str(session_folder / f"microphone_audio_{timestamp}.wav"),
                'screen_audio_file': str(session_folder / f"screen_audio_{timestamp}.wav"),
                
                # Legacy files (for backward compatibility)
                'video_file': str(session_folder / f"interview_video_{timestamp}.webm"),
                'audio_file': str(session_folder / f"interview_audio_{timestamp}.wav"),
                
                'metadata_file': str(session_folder / f"metadata_{timestamp}.json"),
                'voice_questions': [],
                'audio_segments': [],
                'status': 'active',
                
                # Recording capabilities
                'supports_screen_capture': True,
                'supports_camera': True,
                'supports_microphone': True,
                'supports_screen_audio': True
            }
            
            # Save enhanced metadata
            metadata = {
                'session_id': session_id,
                'candidate_info': candidate_info,
                'start_time': recording_info['start_time'].isoformat(),
                'recording_type': 'enhanced',
                'recording_version': '2.0',
                
                'recording_files': {
                    # Enhanced recording files
                    'screen_capture': recording_info['screen_recording_file'],
                    'camera_feed': recording_info['camera_recording_file'],
                    'combined_video': recording_info['combined_recording_file'],
                    'microphone_audio': recording_info['microphone_audio_file'],
                    'screen_audio': recording_info['screen_audio_file'],
                    
                    # Legacy files (for compatibility)
                    'video': recording_info['video_file'],
                    'audio': recording_info['audio_file']
                },
                
                'recording_capabilities': {
                    'screen_capture': recording_info['supports_screen_capture'],
                    'camera': recording_info['supports_camera'],
                    'microphone': recording_info['supports_microphone'],
                    'screen_audio': recording_info['supports_screen_audio']
                },
                
                'recording_settings': {
                    'video_resolution': '1920x1080',
                    'camera_resolution': '320x240',
                    'frame_rate': 30,
                    'audio_sample_rate': 44100,
                    'video_bitrate': 2500000,
                    'audio_bitrate': 128000
                },
                
                'voice_questions': [],
                'proctoring_events': [],
                'technical_events': []  # For recording-related events
            }
            
            with open(recording_info['metadata_file'], 'w') as f:
                json.dump(metadata, f, indent=2, default=str)
            
            self.recording_sessions[session_id] = recording_info
            self.audio_segments[session_id] = []
            
            logger.info(f"Started enhanced recording session for interview {session_id}")
            return {
                'success': True,
                'session_folder': str(session_folder),
                'recording_type': 'enhanced',
                
                # Enhanced recording files
                'screen_recording_file': recording_info['screen_recording_file'],
                'camera_recording_file': recording_info['camera_recording_file'],
                'combined_recording_file': recording_info['combined_recording_file'],
                'microphone_audio_file': recording_info['microphone_audio_file'],
                'screen_audio_file': recording_info['screen_audio_file'],
                
                # Legacy files (for backward compatibility)
                'video_file': recording_info['video_file'],
                'audio_file': recording_info['audio_file'],
                
                # Recording capabilities
                'capabilities': {
                    'screen_capture': True,
                    'camera': True,
                    'microphone': True,
                    'screen_audio': True
                }
            }
            
        except Exception as e:
            logger.error(f"Failed to start recording session: {e}")
            return {'success': False, 'error': str(e)}
    
    def add_voice_question_marker(self, session_id: int, question_id: int, 
                                question_text: str, timestamp: datetime = None) -> Dict:
        """
        Mark the start of a voice question in the recording
        """
        try:
            if session_id not in self.recording_sessions:
                return {'success': False, 'error': 'Recording session not found'}
            
            if timestamp is None:
                timestamp = datetime.now()
            
            recording_info = self.recording_sessions[session_id]
            start_time = recording_info['start_time']
            
            # Calculate offset from recording start
            offset_seconds = (timestamp - start_time).total_seconds()
            
            voice_question = {
                'question_id': question_id,
                'question_text': question_text,
                'start_timestamp': timestamp.isoformat(),
                'offset_seconds': offset_seconds,
                'end_timestamp': None,
                'end_offset_seconds': None,
                'audio_segment_file': None,
                'transcription': None,
                'ai_evaluation': None
            }
            
            recording_info['voice_questions'].append(voice_question)
            
            # Update metadata file
            self._update_metadata(session_id)
            
            logger.info(f"Added voice question marker: {question_id} at {offset_seconds}s")
            return {
                'success': True,
                'question_id': question_id,
                'offset_seconds': offset_seconds
            }
            
        except Exception as e:
            logger.error(f"Failed to add voice question marker: {e}")
            return {'success': False, 'error': str(e)}
    
    def end_voice_question(self, session_id: int, question_id: int, 
                          timestamp: datetime = None) -> Dict:
        """
        Mark the end of a voice question and prepare audio segment
        """
        try:
            if session_id not in self.recording_sessions:
                return {'success': False, 'error': 'Recording session not found'}
            
            if timestamp is None:
                timestamp = datetime.now()
            
            recording_info = self.recording_sessions[session_id]
            start_time = recording_info['start_time']
            
            # Find the voice question
            voice_question = None
            for vq in recording_info['voice_questions']:
                if vq['question_id'] == question_id and vq['end_timestamp'] is None:
                    voice_question = vq
                    break
            
            if not voice_question:
                return {'success': False, 'error': 'Voice question not found'}
            
            # Calculate end offset
            end_offset = (timestamp - start_time).total_seconds()
            voice_question['end_timestamp'] = timestamp.isoformat()
            voice_question['end_offset_seconds'] = end_offset
            
            # Prepare for audio segment extraction
            segment_duration = end_offset - voice_question['offset_seconds']
            
            # Create audio segment filename
            session_folder = Path(recording_info['session_folder'])
            audio_segment_file = session_folder / f"voice_answer_{question_id}_{int(voice_question['offset_seconds'])}.wav"
            voice_question['audio_segment_file'] = str(audio_segment_file)
            
            # Update metadata
            self._update_metadata(session_id)
            
            logger.info(f"Ended voice question {question_id}, duration: {segment_duration:.2f}s")
            return {
                'success': True,
                'question_id': question_id,
                'start_offset': voice_question['offset_seconds'],
                'end_offset': end_offset,
                'duration': segment_duration,
                'audio_segment_file': str(audio_segment_file)
            }
            
        except Exception as e:
            logger.error(f"Failed to end voice question: {e}")
            return {'success': False, 'error': str(e)}
    
    def extract_audio_segment(self, session_id: int, question_id: int) -> Dict:
        """
        Extract audio segment for a voice question from the main recording
        """
        try:
            if session_id not in self.recording_sessions:
                return {'success': False, 'error': 'Recording session not found'}
            
            recording_info = self.recording_sessions[session_id]
            
            # Find the voice question
            voice_question = None
            for vq in recording_info['voice_questions']:
                if vq['question_id'] == question_id:
                    voice_question = vq
                    break
            
            if not voice_question or voice_question['end_timestamp'] is None:
                return {'success': False, 'error': 'Voice question not completed'}
            
            # This would normally use ffmpeg or similar to extract audio segment
            # For now, we'll create a placeholder that can be implemented
            
            segment_info = {
                'success': True,
                'question_id': question_id,
                'audio_file': voice_question['audio_segment_file'],
                'start_time': voice_question['offset_seconds'],
                'end_time': voice_question['end_offset_seconds'],
                'duration': voice_question['end_offset_seconds'] - voice_question['offset_seconds'],
                'ready_for_processing': True
            }
            
            return segment_info
            
        except Exception as e:
            logger.error(f"Failed to extract audio segment: {e}")
            return {'success': False, 'error': str(e)}
    
    def process_voice_answer(self, session_id: int, question_id: int, 
                           question_text: str) -> Dict:
        """
        Process voice answer using OpenAI API
        """
        try:
            # Extract audio segment first
            segment_result = self.extract_audio_segment(session_id, question_id)
            
            if not segment_result['success']:
                return segment_result
            
            # Process with OpenAI
            transcription = self._transcribe_audio_with_openai(segment_result['audio_file'])
            
            if not transcription:
                return {'success': False, 'error': 'Failed to transcribe audio'}
            
            # Evaluate answer with GPT
            evaluation = self._evaluate_voice_answer_with_gpt(question_text, transcription)
            
            processing_result = {
                'success': True,
                'question_id': question_id,
                'transcription': transcription,
                'evaluation': evaluation,
                'audio_file': segment_result['audio_file'],
                'processing_timestamp': datetime.now().isoformat()
            }
            
            # Update recording info
            if session_id in self.recording_sessions:
                recording_info = self.recording_sessions[session_id]
                for vq in recording_info['voice_questions']:
                    if vq['question_id'] == question_id:
                        vq['transcription'] = processing_result['transcription']
                        vq['ai_evaluation'] = processing_result['evaluation']
                        break
                
                self._update_metadata(session_id)
            
            return processing_result
            
        except Exception as e:
            logger.error(f"Failed to process voice answer: {e}")
            return {'success': False, 'error': str(e)}
    
    def add_proctoring_event(self, session_id: int, event_type: str, 
                           event_data: Dict, timestamp: datetime = None) -> Dict:
        """
        Add proctoring event to recording metadata
        """
        try:
            if session_id not in self.recording_sessions:
                return {'success': False, 'error': 'Recording session not found'}
            
            if timestamp is None:
                timestamp = datetime.now()
            
            recording_info = self.recording_sessions[session_id]
            start_time = recording_info['start_time']
            offset_seconds = (timestamp - start_time).total_seconds()
            
            proctoring_event = {
                'event_type': event_type,
                'timestamp': timestamp.isoformat(),
                'offset_seconds': offset_seconds,
                'data': event_data
            }
            
            # Update metadata
            metadata_file = recording_info['metadata_file']
            if os.path.exists(metadata_file):
                with open(metadata_file, 'r') as f:
                    metadata = json.load(f)
                
                if 'proctoring_events' not in metadata:
                    metadata['proctoring_events'] = []
                
                metadata['proctoring_events'].append(proctoring_event)
                
                with open(metadata_file, 'w') as f:
                    json.dump(metadata, f, indent=2, default=str)
            
            return {'success': True, 'event_added': True}
            
        except Exception as e:
            logger.error(f"Failed to add proctoring event: {e}")
            return {'success': False, 'error': str(e)}
    
    def stop_recording_session(self, session_id: int) -> Dict:
        """
        Stop recording session and finalize files
        """
        try:
            if session_id not in self.recording_sessions:
                return {'success': False, 'error': 'Recording session not found'}
            
            recording_info = self.recording_sessions[session_id]
            recording_info['status'] = 'completed'
            recording_info['end_time'] = datetime.now()
            
            # Calculate total duration
            duration = (recording_info['end_time'] - recording_info['start_time']).total_seconds()
            
            # Update final metadata
            self._update_metadata(session_id, final=True)
            
            # Clean up active session
            completed_session = self.recording_sessions.pop(session_id, None)
            self.audio_segments.pop(session_id, None)
            
            logger.info(f"Completed recording session {session_id}, duration: {duration:.2f}s")
            
            return {
                'success': True,
                'session_id': session_id,
                'duration_seconds': duration,
                'video_file': recording_info['video_file'],
                'audio_file': recording_info['audio_file'],
                'metadata_file': recording_info['metadata_file'],
                'session_folder': recording_info['session_folder'],
                'voice_questions_count': len(recording_info['voice_questions'])
            }
            
        except Exception as e:
            logger.error(f"Failed to stop recording session: {e}")
            return {'success': False, 'error': str(e)}
    
    def get_session_info(self, session_id: int) -> Dict:
        """
        Get current recording session information
        """
        if session_id not in self.recording_sessions:
            return {'success': False, 'error': 'Recording session not found'}
        
        recording_info = self.recording_sessions[session_id]
        current_time = datetime.now()
        duration = (current_time - recording_info['start_time']).total_seconds()
        
        return {
            'success': True,
            'session_id': session_id,
            'status': recording_info['status'],
            'start_time': recording_info['start_time'].isoformat(),
            'current_duration': duration,
            'voice_questions_count': len(recording_info['voice_questions']),
            'video_file': recording_info['video_file'],
            'audio_file': recording_info['audio_file']
        }
    
    def _update_metadata(self, session_id: int, final: bool = False):
        """
        Update metadata file with current recording information
        """
        try:
            if session_id not in self.recording_sessions:
                return
            
            recording_info = self.recording_sessions[session_id]
            metadata_file = recording_info['metadata_file']
            
            if os.path.exists(metadata_file):
                with open(metadata_file, 'r') as f:
                    metadata = json.load(f)
            else:
                metadata = {}
            
            # Update with current info
            metadata.update({
                'last_updated': datetime.now().isoformat(),
                'voice_questions': recording_info['voice_questions'],
                'status': recording_info['status']
            })
            
            if final and 'end_time' in recording_info:
                metadata['end_time'] = recording_info['end_time'].isoformat()
                duration = (recording_info['end_time'] - recording_info['start_time']).total_seconds()
                metadata['total_duration_seconds'] = duration
            
            with open(metadata_file, 'w') as f:
                json.dump(metadata, f, indent=2, default=str)
                
        except Exception as e:
            logger.error(f"Failed to update metadata: {e}")
    
    def _transcribe_audio_with_openai(self, audio_file_path: str) -> Optional[str]:
        """
        Transcribe audio using OpenAI Whisper API
        """
        try:
            import openai
            from django.conf import settings
            
            # Set OpenAI API key
            openai.api_key = getattr(settings, 'OPENAI_API_KEY', None)
            
            if not openai.api_key:
                logger.error("OpenAI API key not configured")
                return None
            
            # For now, return a mock transcription since we don't have actual audio files yet
            # In production, you would:
            # with open(audio_file_path, "rb") as audio_file:
            #     transcript = openai.Audio.transcribe("whisper-1", audio_file)
            #     return transcript["text"]
            
            mock_transcription = (
                "Thank you for the question. In my experience with Python, "
                "I have worked extensively with frameworks like Django and Flask. "
                "I understand object-oriented programming concepts and have "
                "implemented various design patterns in my projects."
            )
            
            logger.info(f"Mock transcription generated for audio file: {audio_file_path}")
            return mock_transcription
            
        except Exception as e:
            logger.error(f"Error transcribing audio: {e}")
            return None
    
    def _evaluate_voice_answer_with_gpt(self, question: str, transcription: str) -> Dict:
        """
        Evaluate voice answer using GPT
        """
        try:
            import openai
            from django.conf import settings
            
            # Set OpenAI API key
            openai.api_key = getattr(settings, 'OPENAI_API_KEY', None)
            
            if not openai.api_key:
                logger.error("OpenAI API key not configured")
                return {
                    'score': 50,
                    'feedback': 'Unable to process answer - OpenAI not configured',
                    'strengths': [],
                    'improvements': ['Configure OpenAI API for proper evaluation']
                }
            
            # Create evaluation prompt
            prompt = f"""
            As an expert technical interviewer, evaluate this candidate's voice answer to the interview question.
            
            Question: {question}
            
            Candidate's Answer (transcribed): {transcription}
            
            Please provide a detailed evaluation with:
            1. A score out of 100
            2. Specific feedback on the answer quality
            3. Strengths demonstrated
            4. Areas for improvement
            
            Consider: technical accuracy, communication clarity, depth of knowledge, and relevance to the question.
            
            Respond in JSON format:
            {{
                "score": <number>,
                "feedback": "<detailed feedback>",
                "strengths": ["<strength1>", "<strength2>"],
                "improvements": ["<improvement1>", "<improvement2>"]
            }}
            """
            
            # For now, return a mock evaluation
            # In production, you would:
            # response = openai.ChatCompletion.create(
            #     model="gpt-4",
            #     messages=[{"role": "user", "content": prompt}],
            #     temperature=0.3
            # )
            # return json.loads(response.choices[0].message.content)
            
            mock_evaluation = {
                'score': 78,
                'feedback': 'Good technical understanding demonstrated with clear communication. Shows practical experience with mentioned technologies.',
                'strengths': [
                    'Clear and articulate communication',
                    'Mentioned relevant frameworks and technologies',
                    'Demonstrated practical experience'
                ],
                'improvements': [
                    'Could provide more specific examples',
                    'Elaborate on design patterns mentioned',
                    'Discuss challenges faced and solutions implemented'
                ]
            }
            
            logger.info(f"Mock evaluation generated for question: {question[:50]}...")
            return mock_evaluation
            
        except Exception as e:
            logger.error(f"Error evaluating voice answer: {e}")
            return {
                'score': 60,
                'feedback': f'Error processing answer: {str(e)}',
                'strengths': ['Answer was provided'],
                'improvements': ['Technical issue prevented full evaluation']
            }


# Global service instance
recording_service = InterviewRecordingService()