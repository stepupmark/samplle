
from django.db import models
import json

class Resume(models.Model):
	file = models.FileField(upload_to='resumes/')
	uploaded_at = models.DateTimeField(auto_now_add=True)
	content = models.TextField(blank=True, null=True)  # Parsed resume text
	programming_languages = models.JSONField(blank=True, null=True)  # Detected programming languages
	
	def get_programming_languages(self):
		"""Returns list of detected programming languages"""
		if self.programming_languages:
			return self.programming_languages
		return []
	
	def set_programming_languages(self, languages):
		"""Set programming languages as a list"""
		self.programming_languages = languages if isinstance(languages, list) else [languages]

class InterviewSession(models.Model):
	resume = models.ForeignKey(Resume, on_delete=models.CASCADE)
	role = models.CharField(max_length=255)
	started_at = models.DateTimeField(auto_now_add=True)
	completed_at = models.DateTimeField(blank=True, null=True)
	score = models.FloatField(blank=True, null=True)
	scorecard_data = models.JSONField(blank=True, null=True)
	current_difficulty = models.IntegerField(default=1)  # 1=easy, 2=medium, 3=hard
	correct_answers = models.IntegerField(default=0)
	total_answers = models.IntegerField(default=0)
	primary_language = models.CharField(max_length=50, blank=True, null=True)  # Main programming language for questions
	used_question_hashes = models.JSONField(blank=True, null=True)  # Track used questions to avoid repetition
	
	# Recording fields
	recording_started = models.BooleanField(default=False)
	recording_completed = models.BooleanField(default=False)
	recording_path = models.CharField(max_length=500, blank=True, null=True)
	recording_duration = models.FloatField(default=0.0)  # Duration in seconds
	
	# Enhanced recording fields (Screen + Camera + Audio)
	enhanced_recording_enabled = models.BooleanField(default=True)  # Flag for new recording system
	screen_recording_path = models.CharField(max_length=500, blank=True, null=True)  # Screen capture file
	camera_recording_path = models.CharField(max_length=500, blank=True, null=True)  # Camera feed file
	combined_recording_path = models.CharField(max_length=500, blank=True, null=True)  # Combined screen+camera file
	
	# Legacy fields (for backward compatibility)
	video_file_path = models.CharField(max_length=500, blank=True, null=True)
	audio_file_path = models.CharField(max_length=500, blank=True, null=True)
	voice_questions_processed = models.IntegerField(default=0)
	video_recording = models.CharField(max_length=500, blank=True, null=True)  # Path to combined video file
	
	# Recording metadata
	recording_type = models.CharField(max_length=50, default='enhanced', 
									choices=[
										('legacy', 'Camera + Audio Only'),
										('enhanced', 'Screen + Camera + Audio'),
										('screen_only', 'Screen Capture Only'),
										('camera_only', 'Camera Only')
									])
	recording_quality = models.CharField(max_length=20, default='high',
									   choices=[
										   ('low', 'Low (480p)'),
										   ('medium', 'Medium (720p)'),
										   ('high', 'High (1080p)'),
										   ('ultra', 'Ultra (1440p)')
									   ])
	has_screen_audio = models.BooleanField(default=False)  # Whether screen audio was captured
	has_microphone_audio = models.BooleanField(default=False)  # Whether microphone audio was captured
	
	# Comprehensive recording metadata
	recording_metadata = models.JSONField(blank=True, null=True)  # Store detailed recording info
	
	# Voice answers storage
	voice_answers = models.JSONField(blank=True, null=True)  # Store voice answer file paths and metadata
	
	created_at = models.DateTimeField(auto_now_add=True)
	
	def get_accuracy(self):
		"""Returns current answer accuracy percentage"""
		if self.total_answers == 0:
			return 0
		return (self.correct_answers / self.total_answers) * 100
	
	def update_difficulty(self, is_correct):
		"""Update difficulty based on answer correctness"""
		self.total_answers += 1
		if is_correct:
			self.correct_answers += 1
			# Increase difficulty if accuracy is high (>70%) and not already at max
			if self.get_accuracy() > 70 and self.current_difficulty < 3:
				self.current_difficulty += 1
		else:
			# Keep difficulty same for wrong answers, or decrease if accuracy drops below 40%
			if self.get_accuracy() < 40 and self.current_difficulty > 1:
				self.current_difficulty -= 1
		self.save()

class QuestionTemplate(models.Model):
	"""Template for generating programming language specific questions"""
	question_type = models.CharField(max_length=20, choices=[
		('mcq', 'Multiple Choice'),
		('coding', 'Coding'),
		('typing', 'Typing'),
		('voice', 'Voice')
	])
	difficulty = models.IntegerField(choices=[(1, 'Easy'), (2, 'Medium'), (3, 'Hard')])
	language = models.CharField(max_length=50)  # Programming language (python, java, c, etc.)
	template_text = models.TextField()  # Template with placeholders
	options_template = models.JSONField(blank=True, null=True)  # For MCQ/coding questions
	correct_answer = models.TextField(blank=True, null=True)
	
	class Meta:
		unique_together = ['question_type', 'difficulty', 'language']


class ProctoringSetting(models.Model):
	"""Global proctoring configuration settings"""
	# Face detection settings
	face_detection_enabled = models.BooleanField(default=True)
	face_absence_threshold = models.IntegerField(default=3)  # Max consecutive seconds without face
	multiple_faces_threshold = models.IntegerField(default=2)  # Max detections of multiple faces
	
	# Eye tracking settings
	eye_tracking_enabled = models.BooleanField(default=True)
	eye_closure_threshold = models.FloatField(default=2.0)  # Max seconds eyes can be closed
	looking_away_threshold = models.IntegerField(default=5)  # Max consecutive seconds looking away
	
	# Audio monitoring settings
	audio_monitoring_enabled = models.BooleanField(default=True)
	max_audio_warnings_before_termination = models.IntegerField(default=10)  # Max audio warnings before termination
	audio_detection_sensitivity = models.FloatField(default=0.3)  # Sensitivity for background voice detection (0.0-1.0)
	
	# General violation settings
	max_violations_before_termination = models.IntegerField(default=20)
	warning_before_violation = models.BooleanField(default=True)
	auto_terminate_on_limit = models.BooleanField(default=True)
	
	# Monitoring frequency
	detection_frequency_ms = models.IntegerField(default=1000)  # How often to check (milliseconds)
	
	created_at = models.DateTimeField(auto_now_add=True)
	updated_at = models.DateTimeField(auto_now=True)
	
	class Meta:
		verbose_name = "Proctoring Settings"
		verbose_name_plural = "Proctoring Settings"
	
	def __str__(self):
		return f"Proctoring Settings (Updated: {self.updated_at.strftime('%Y-%m-%d %H:%M')})"


class InterviewProctoring(models.Model):
	"""Track proctoring status for each interview session"""
	session = models.OneToOneField(InterviewSession, on_delete=models.CASCADE, related_name='proctoring')
	
	# Proctoring status
	is_active = models.BooleanField(default=False)
	started_at = models.DateTimeField(auto_now_add=True)
	terminated_at = models.DateTimeField(blank=True, null=True)
	termination_reason = models.CharField(max_length=255, blank=True, null=True)
	
	# Violation counters
	total_violations = models.IntegerField(default=0)
	face_violations = models.IntegerField(default=0)
	eye_violations = models.IntegerField(default=0)
	multiple_person_violations = models.IntegerField(default=0)
	audio_violations = models.IntegerField(default=0)  # Audio violation counter
	object_violations = models.IntegerField(default=0)
	
	# Current status indicators
	face_detected = models.BooleanField(default=False)
	eyes_detected = models.BooleanField(default=False)
	multiple_faces = models.BooleanField(default=False)
	
	# Timing tracking
	last_face_detection = models.DateTimeField(blank=True, null=True)
	last_eye_detection = models.DateTimeField(blank=True, null=True)
	last_audio_violation = models.DateTimeField(blank=True, null=True)  # Track last audio violation for cooldown
	
	# Settings snapshot (at time of interview start)
	settings_snapshot = models.JSONField(blank=True, null=True)
	
	def get_violation_percentage(self):
		"""Calculate violation percentage"""
		settings = ProctoringSetting.objects.first()
		if settings and settings.max_violations_before_termination > 0:
			return (self.total_violations / settings.max_violations_before_termination) * 100
		return 0
	
	def is_at_violation_limit(self):
		"""Check if violation limit is reached"""
		settings = ProctoringSetting.objects.first()
		if settings:
			return self.total_violations >= settings.max_violations_before_termination
		return False
	
	def should_terminate(self):
		"""Check if interview should be terminated"""
		return self.is_at_violation_limit() and not self.terminated_at
	
	def __str__(self):
		return f"Proctoring for Session {self.session.id} - Violations: {self.total_violations}"


class ViolationLog(models.Model):
	"""Log individual violations during interview"""
	VIOLATION_TYPES = [
		('NO_FACE', 'No Face Detected'),
		('MULTIPLE_FACES', 'Multiple Faces Detected'),
		('EYES_CLOSED', 'Eyes Closed Too Long'),
		('LOOKING_AWAY', 'Looking Away From Screen'),
		('FACE_NOT_CLEAR', 'Face Not Clear/Visible'),
		('TECHNICAL_ERROR', 'Technical Detection Error'),
		('BACKGROUND_VOICE', 'Background Voice Detected'),
		('MULTIPLE_SPEAKERS', 'Multiple Speakers Detected'),
		('UNAUTHORIZED_OBJECT', 'Unauthorized Object Detected'),
	]
	
	SEVERITY_LEVELS = [
		('LOW', 'Low'),
		('MEDIUM', 'Medium'),
		('HIGH', 'High'),
		('CRITICAL', 'Critical'),
	]
	
	proctoring = models.ForeignKey(InterviewProctoring, on_delete=models.CASCADE, related_name='violations')
	violation_type = models.CharField(max_length=20, choices=VIOLATION_TYPES)
	severity = models.CharField(max_length=10, choices=SEVERITY_LEVELS, default='MEDIUM')
	
	# Violation details
	description = models.TextField()
	duration_seconds = models.FloatField(default=0)
	confidence_score = models.FloatField(default=0.0)  # Detection confidence (0-1)
	
	# Metadata
	timestamp = models.DateTimeField(auto_now_add=True)
	frame_data = models.JSONField(blank=True, null=True)  # Store detection metadata
	
	# Actions taken
	warning_issued = models.BooleanField(default=False)
	interview_paused = models.BooleanField(default=False)
	interview_terminated = models.BooleanField(default=False)
	
	def get_severity_color(self):
		"""Get color code for severity level"""
		colors = {
			'LOW': '#28a745',      # Green
			'MEDIUM': '#ffc107',   # Yellow  
			'HIGH': '#fd7e14',     # Orange
			'CRITICAL': '#dc3545'  # Red
		}
		return colors.get(self.severity, '#6c757d')
	
	def __str__(self):
		return f"{self.get_violation_type_display()} - {self.severity} ({self.timestamp.strftime('%H:%M:%S')})"
	
	class Meta:
		ordering = ['-timestamp']


class FaceRecognitionData(models.Model):
	"""Store face recognition baseline for each candidate"""
	session = models.OneToOneField(InterviewSession, on_delete=models.CASCADE, related_name='face_data')
	
	# Baseline face encoding
	face_encoding = models.JSONField()  # Stored as list of face encoding values
	face_landmarks = models.JSONField(blank=True, null=True)
	
	# Reference image metadata
	reference_image_quality = models.FloatField(default=0.0)
	face_detection_confidence = models.FloatField(default=0.0)
	
	# Calibration data
	baseline_created_at = models.DateTimeField(auto_now_add=True)
	calibration_successful = models.BooleanField(default=False)
	
	def __str__(self):
		return f"Face Data for Session {self.session.id}"
