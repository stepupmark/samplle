"""
Management command to configure proctoring cooldown periods
"""
from django.core.management.base import BaseCommand
from django.utils import timezone
import sys
import os

class Command(BaseCommand):
    help = 'Configure proctoring violation cooldown periods'

    def add_arguments(self, parser):
        parser.add_argument(
            '--cooldown',
            type=int,
            default=20,
            help='Set violation cooldown period in seconds (default: 20)'
        )
        parser.add_argument(
            '--show',
            action='store_true',
            help='Show current cooldown settings'
        )

    def handle(self, *args, **options):
        try:
            # Import CV services
            sys.path.insert(0, os.getcwd())
            from resume_ai.cv_services import face_detection_service, violation_monitor, CV_SERVICE_TYPE
            
            if options['show']:
                self.stdout.write(self.style.SUCCESS(f"Current CV Service: {CV_SERVICE_TYPE}"))
                
                # Show current cooldown settings
                violation_cooldown = getattr(violation_monitor, 'COOLDOWN_PERIOD', 'Not set')
                frame_cooldown = getattr(face_detection_service, 'FRAME_COOLDOWN_SECONDS', 'Not set')
                
                self.stdout.write(f"Violation Monitor Cooldown: {violation_cooldown} seconds")
                self.stdout.write(f"Frame Detection Cooldown: {frame_cooldown} seconds")
                
            else:
                cooldown_seconds = options['cooldown']
                
                # Update cooldown periods
                if hasattr(violation_monitor, 'COOLDOWN_PERIOD'):
                    violation_monitor.COOLDOWN_PERIOD = cooldown_seconds
                    self.stdout.write(f"✅ Updated violation monitor cooldown to {cooldown_seconds} seconds")
                
                if hasattr(face_detection_service, 'FRAME_COOLDOWN_SECONDS'):
                    face_detection_service.FRAME_COOLDOWN_SECONDS = cooldown_seconds
                    self.stdout.write(f"✅ Updated frame detection cooldown to {cooldown_seconds} seconds")
                
                self.stdout.write(
                    self.style.SUCCESS(f"Cooldown period set to {cooldown_seconds} seconds")
                )
                self.stdout.write(
                    self.style.WARNING("Note: Changes apply to new proctoring sessions only")
                )
                
        except ImportError as e:
            self.stdout.write(
                self.style.ERROR(f"Failed to import CV services: {e}")
            )
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f"Error configuring cooldown: {e}")
            )

    def get_help_text(self):
        return """
Configure Proctoring Cooldown Settings

Examples:
  python manage.py configure_proctoring_cooldown --show
  python manage.py configure_proctoring_cooldown --cooldown 30
  python manage.py configure_proctoring_cooldown --cooldown 10

The cooldown period prevents rapid violation detection for the same issue.
After a violation is detected, the same violation type won't be triggered
again for the specified number of seconds.

Recommended settings:
- 20 seconds: Default (good balance)
- 30 seconds: More lenient for nervous candidates  
- 10 seconds: More strict monitoring
- 5 seconds: Very strict (may cause rapid violations)
"""