from django.core.management.base import BaseCommand
from resume_ai.models import ProctoringSetting

class Command(BaseCommand):
    help = 'Set up default proctoring settings'

    def handle(self, *args, **options):
        self.stdout.write('Setting up default proctoring settings...')
        
        # Create or update default settings
        settings, created = ProctoringSetting.objects.get_or_create(
            defaults={
                # Face detection settings
                'face_detection_enabled': True,
                'face_absence_threshold': 3,  # Max 3 seconds without face
                'multiple_faces_threshold': 2,  # Max 2 detections of multiple faces
                
                # Eye tracking settings
                'eye_tracking_enabled': True,
                'eye_closure_threshold': 2.0,  # Max 2 seconds eyes closed
                'looking_away_threshold': 5,  # Max 5 seconds looking away
                
                # Violation settings
                'max_violations_before_termination': 20,  # Terminate after 20 violations
                'warning_before_violation': True,
                'auto_terminate_on_limit': True,
                
                # Detection frequency
                'detection_frequency_ms': 2000,  # Check every 2 seconds
            }
        )
        
        if created:
            self.stdout.write(
                self.style.SUCCESS('✅ Default proctoring settings created successfully')
            )
        else:
            self.stdout.write(
                self.style.WARNING('⚠️  Proctoring settings already exist')
            )
        
        # Display current settings
        self.stdout.write('\n📋 Current Proctoring Settings:')
        self.stdout.write(f'  Face Detection: {"✅ Enabled" if settings.face_detection_enabled else "❌ Disabled"}')
        self.stdout.write(f'  Eye Tracking: {"✅ Enabled" if settings.eye_tracking_enabled else "❌ Disabled"}')
        self.stdout.write(f'  Max Violations: {settings.max_violations_before_termination}')
        self.stdout.write(f'  Auto Terminate: {"✅ Yes" if settings.auto_terminate_on_limit else "❌ No"}')
        self.stdout.write(f'  Detection Frequency: {settings.detection_frequency_ms}ms')
        
        self.stdout.write('\n🎯 Proctoring system is ready!')
        self.stdout.write('📝 You can modify these settings in the Django admin panel.')
        
        if created:
            self.stdout.write('\n⚠️  Note: Computer vision dependencies are required for full functionality.')
            self.stdout.write('   Install with: pip install -r requirements_cv.txt')