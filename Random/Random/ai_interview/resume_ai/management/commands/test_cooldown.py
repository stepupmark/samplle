"""
Management command to test the new cooldown and termination logic
"""

from django.core.management.base import BaseCommand
from django.utils import timezone
from resume_ai.models import ProctoringSetting, InterviewSession, InterviewProctoring, ViolationLog


class Command(BaseCommand):
    help = 'Test the 30-second cooldown and termination logic'

    def add_arguments(self, parser):
        parser.add_argument(
            '--session-id',
            type=int,
            required=True,
            help='Session ID to test'
        )
        parser.add_argument(
            '--reset',
            action='store_true',
            help='Reset the session violation counts'
        )

    def handle(self, *args, **options):
        session_id = options['session_id']
        
        try:
            session = InterviewSession.objects.get(id=session_id)
            self.stdout.write(f"🧪 Testing session {session_id}...")
            
            # Get or create proctoring instance
            proctoring, created = InterviewProctoring.objects.get_or_create(
                session=session,
                defaults={
                    'is_active': True,
                    'total_violations': 0,
                    'audio_violations': 0,
                    'face_violations': 0,
                    'eye_violations': 0,
                    'multiple_person_violations': 0,
                    'object_violations': 0
                }
            )
            
            if options['reset']:
                # Reset violation counts
                proctoring.total_violations = 0
                proctoring.audio_violations = 0
                proctoring.face_violations = 0
                proctoring.eye_violations = 0
                proctoring.multiple_person_violations = 0
                proctoring.object_violations = 0
                proctoring.last_audio_violation = None
                proctoring.is_active = True
                proctoring.terminated_at = None
                proctoring.termination_reason = None
                proctoring.save()
                
                # Delete existing violations for this session
                ViolationLog.objects.filter(proctoring=proctoring).delete()
                
                self.stdout.write(
                    self.style.SUCCESS(f"✅ Reset session {session_id} violation counts")
                )
                return
            
            # Display current status
            self.stdout.write(f"\n📊 Current Status:")
            self.stdout.write(f"   • Total violations: {proctoring.total_violations}")
            self.stdout.write(f"   • Audio violations: {proctoring.audio_violations}")
            self.stdout.write(f"   • Face violations: {proctoring.face_violations}")
            self.stdout.write(f"   • Eye violations: {proctoring.eye_violations}")
            self.stdout.write(f"   • Multiple person violations: {proctoring.multiple_person_violations}")
            self.stdout.write(f"   • Object violations: {proctoring.object_violations}")
            self.stdout.write(f"   • Is active: {proctoring.is_active}")
            self.stdout.write(f"   • Last audio violation: {proctoring.last_audio_violation}")
            
            if proctoring.terminated_at:
                self.stdout.write(f"   • Terminated: {proctoring.terminated_at}")
                self.stdout.write(f"   • Reason: {proctoring.termination_reason}")
            
            # Get settings
            settings = ProctoringSetting.objects.first()
            if settings:
                max_violations = settings.max_violations_before_termination
                max_audio = settings.max_audio_warnings_before_termination
                
                self.stdout.write(f"\n⚙️ Settings:")
                self.stdout.write(f"   • Max total violations: {max_violations}")
                self.stdout.write(f"   • Max audio violations: {max_audio}")
                
                # Check cooldown status
                if proctoring.last_audio_violation:
                    current_time = timezone.now()
                    time_elapsed = (current_time - proctoring.last_audio_violation).total_seconds()
                    cooldown_remaining = max(0, 30 - time_elapsed)
                    
                    if cooldown_remaining > 0:
                        self.stdout.write(
                            self.style.WARNING(f"⏰ In cooldown: {cooldown_remaining:.1f}s remaining")
                        )
                    else:
                        self.stdout.write(
                            self.style.SUCCESS("✅ Not in cooldown - ready for next violation")
                        )
                
                # Check termination status
                if proctoring.should_terminate():
                    self.stdout.write(
                        self.style.ERROR("🔴 Session should be terminated (violation limit reached)")
                    )
                elif proctoring.audio_violations >= max_audio:
                    self.stdout.write(
                        self.style.ERROR("🔴 Session should be terminated (audio limit reached)")
                    )
                else:
                    remaining_total = max_violations - proctoring.total_violations
                    remaining_audio = max_audio - proctoring.audio_violations
                    self.stdout.write(
                        self.style.SUCCESS(f"✅ Session active - {remaining_total} total, {remaining_audio} audio violations remaining")
                    )
            
            # Show recent violations
            recent_violations = ViolationLog.objects.filter(
                proctoring=proctoring
            ).order_by('-timestamp')[:10]
            
            if recent_violations:
                self.stdout.write(f"\n📋 Recent Violations:")
                for violation in recent_violations:
                    self.stdout.write(
                        f"   • {violation.timestamp.strftime('%H:%M:%S')} - "
                        f"{violation.get_violation_type_display()} ({violation.severity})"
                    )
            
            self.stdout.write(f"\n🔧 Test Commands:")
            self.stdout.write(f"   • Reset: python manage.py test_cooldown --session-id {session_id} --reset")
            self.stdout.write(f"   • Check again: python manage.py test_cooldown --session-id {session_id}")
            
        except InterviewSession.DoesNotExist:
            self.stdout.write(
                self.style.ERROR(f"❌ Session {session_id} not found")
            )