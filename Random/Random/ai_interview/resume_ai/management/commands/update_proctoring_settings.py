"""
Management command to update proctoring settings and test termination logic
"""

from django.core.management.base import BaseCommand
from django.utils import timezone
from resume_ai.models import ProctoringSetting, InterviewSession, InterviewProctoring, ViolationLog


class Command(BaseCommand):
    help = 'Update proctoring settings with 30-second cooldown and proper termination limits'

    def add_arguments(self, parser):
        parser.add_argument(
            '--max-violations',
            type=int,
            default=10,
            help='Maximum violations before termination (default: 10)'
        )
        parser.add_argument(
            '--max-audio-warnings',
            type=int,
            default=6,
            help='Maximum audio warnings before termination (default: 6)'
        )
        parser.add_argument(
            '--test-session',
            type=int,
            help='Test session ID to check violation count'
        )

    def handle(self, *args, **options):
        self.stdout.write("🔧 Updating proctoring settings...")
        
        # Get or create proctoring settings
        settings, created = ProctoringSetting.objects.get_or_create(
            defaults={
                'face_detection_enabled': True,
                'eye_tracking_enabled': True,
                'audio_monitoring_enabled': True,
                'max_violations_before_termination': options['max_violations'],
                'max_audio_warnings_before_termination': options['max_audio_warnings'],
                'audio_detection_sensitivity': 0.25,
                'warning_before_violation': True,
                'auto_terminate_on_limit': True,
                'detection_frequency_ms': 1000,
                'face_absence_threshold': 3,
                'multiple_faces_threshold': 2,
                'eye_closure_threshold': 2.0,
                'looking_away_threshold': 5
            }
        )
        
        if not created:
            # Update existing settings
            settings.max_violations_before_termination = options['max_violations']
            settings.max_audio_warnings_before_termination = options['max_audio_warnings']
            settings.auto_terminate_on_limit = True
            settings.save()
            
        self.stdout.write(
            self.style.SUCCESS(
                f"✅ Settings updated: {options['max_violations']} max violations, "
                f"{options['max_audio_warnings']} max audio warnings"
            )
        )
        
        # Display current settings
        self.stdout.write("\n📊 Current Proctoring Settings:")
        self.stdout.write(f"   • Max violations before termination: {settings.max_violations_before_termination}")
        self.stdout.write(f"   • Max audio warnings: {settings.max_audio_warnings_before_termination}")
        self.stdout.write(f"   • Auto-terminate enabled: {settings.auto_terminate_on_limit}")
        self.stdout.write(f"   • Face detection enabled: {settings.face_detection_enabled}")
        self.stdout.write(f"   • Audio monitoring enabled: {settings.audio_monitoring_enabled}")
        
        # Test session if provided
        if options['test_session']:
            self._test_session_violations(options['test_session'])
        
        # Show recent sessions with violations
        self._show_recent_violations()
        
        self.stdout.write("\n🔧 Next steps:")
        self.stdout.write("   1. Restart the Django server to apply changes")
        self.stdout.write("   2. Each violation now has a 30-second cooldown period")
        self.stdout.write("   3. Interview will terminate when limits are reached")

    def _test_session_violations(self, session_id):
        """Test a specific session's violation count"""
        try:
            session = InterviewSession.objects.get(id=session_id)
            proctoring = InterviewProctoring.objects.get(session=session)
            
            self.stdout.write(f"\n🔍 Testing Session {session_id}:")
            self.stdout.write(f"   • Total violations: {proctoring.total_violations}")
            self.stdout.write(f"   • Face violations: {proctoring.face_violations}")
            self.stdout.write(f"   • Eye violations: {proctoring.eye_violations}")
            self.stdout.write(f"   • Multiple person violations: {proctoring.multiple_person_violations}")
            self.stdout.write(f"   • Object violations: {proctoring.object_violations}")
            self.stdout.write(f"   • Is active: {proctoring.is_active}")
            self.stdout.write(f"   • Terminated: {proctoring.terminated_at is not None}")
            
            if proctoring.terminated_at:
                self.stdout.write(f"   • Termination reason: {proctoring.termination_reason}")
            
            # Check if should terminate
            if proctoring.should_terminate():
                self.stdout.write(
                    self.style.WARNING("⚠️ This session should be terminated based on current settings!")
                )
            else:
                remaining = ProctoringSetting.objects.first().max_violations_before_termination - proctoring.total_violations
                self.stdout.write(
                    self.style.SUCCESS(f"✅ Session OK - {remaining} violations remaining before termination")
                )
                
        except InterviewSession.DoesNotExist:
            self.stdout.write(
                self.style.ERROR(f"❌ Session {session_id} not found")
            )
        except InterviewProctoring.DoesNotExist:
            self.stdout.write(
                self.style.ERROR(f"❌ No proctoring data found for session {session_id}")
            )

    def _show_recent_violations(self):
        """Show recent violations across all sessions"""
        recent_violations = ViolationLog.objects.filter(
            timestamp__gte=timezone.now() - timezone.timedelta(hours=24)
        ).order_by('-timestamp')[:10]
        
        if recent_violations:
            self.stdout.write(f"\n📋 Recent Violations (last 24 hours):")
            for violation in recent_violations:
                self.stdout.write(
                    f"   • {violation.timestamp.strftime('%H:%M:%S')} - "
                    f"Session {violation.proctoring.session.id}: "
                    f"{violation.get_violation_type_display()} ({violation.severity})"
                )
        else:
            self.stdout.write("\n📋 No recent violations found")