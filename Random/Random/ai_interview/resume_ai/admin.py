from django.contrib import admin
from .models import (
    Resume, InterviewSession, QuestionTemplate,
    ProctoringSetting, InterviewProctoring, ViolationLog, FaceRecognitionData
)

@admin.register(Resume)
class ResumeAdmin(admin.ModelAdmin):
    list_display = ['id', 'uploaded_at', 'content_preview']
    list_filter = ['uploaded_at']
    search_fields = ['content']
    readonly_fields = ['uploaded_at']
    
    def content_preview(self, obj):
        return obj.content[:100] + "..." if obj.content else "No content"
    content_preview.short_description = "Content Preview"

@admin.register(InterviewSession)
class InterviewSessionAdmin(admin.ModelAdmin):
    list_display = ['id', 'role', 'score', 'current_difficulty', 'started_at', 'completed_at', 'has_proctoring']
    list_filter = ['role', 'current_difficulty', 'started_at', 'completed_at']
    search_fields = ['role', 'resume__content']
    readonly_fields = ['started_at', 'get_accuracy']
    
    def has_proctoring(self, obj):
        return hasattr(obj, 'proctoring')
    has_proctoring.boolean = True
    has_proctoring.short_description = "Proctored"

@admin.register(ProctoringSetting) 
class ProctoringSettingAdmin(admin.ModelAdmin):
    list_display = ['id', 'face_detection_enabled', 'eye_tracking_enabled', 'max_violations_before_termination', 'updated_at']
    fieldsets = (
        ('Face Detection', {
            'fields': ('face_detection_enabled', 'face_absence_threshold', 'multiple_faces_threshold')
        }),
        ('Eye Tracking', {
            'fields': ('eye_tracking_enabled', 'eye_closure_threshold', 'looking_away_threshold')
        }),
        ('Violation Management', {
            'fields': ('max_violations_before_termination', 'warning_before_violation', 'auto_terminate_on_limit')
        }),
        ('System Settings', {
            'fields': ('detection_frequency_ms',)
        })
    )
    readonly_fields = ['created_at', 'updated_at']

@admin.register(InterviewProctoring)
class InterviewProctoringAdmin(admin.ModelAdmin):
    list_display = ['id', 'session_role', 'is_active', 'total_violations', 'violation_percentage', 'started_at', 'terminated_at']
    list_filter = ['is_active', 'started_at', 'terminated_at']
    search_fields = ['session__role', 'termination_reason']
    readonly_fields = ['started_at', 'get_violation_percentage', 'is_at_violation_limit', 'should_terminate']
    
    fieldsets = (
        ('Session Info', {
            'fields': ('session', 'is_active', 'started_at', 'terminated_at', 'termination_reason')
        }),
        ('Violation Counters', {
            'fields': ('total_violations', 'face_violations', 'eye_violations', 'multiple_person_violations', 'object_violations')
        }),
        ('Current Status', {
            'fields': ('face_detected', 'eyes_detected', 'multiple_faces', 'last_face_detection', 'last_eye_detection')
        }),
        ('System Info', {
            'fields': ('settings_snapshot',)
        })
    )
    
    def session_role(self, obj):
        return f"Session {obj.session.id} - {obj.session.role}"
    session_role.short_description = "Session"
    
    def violation_percentage(self, obj):
        return f"{obj.get_violation_percentage():.1f}%"
    violation_percentage.short_description = "Violation %"

@admin.register(ViolationLog)
class ViolationLogAdmin(admin.ModelAdmin):
    list_display = ['id', 'session_info', 'violation_type', 'severity', 'timestamp', 'interview_terminated']
    list_filter = ['violation_type', 'severity', 'timestamp', 'warning_issued', 'interview_terminated']
    search_fields = ['description', 'proctoring__session__role']
    readonly_fields = ['timestamp', 'get_severity_color']
    date_hierarchy = 'timestamp'
    
    fieldsets = (
        ('Violation Details', {
            'fields': ('proctoring', 'violation_type', 'severity', 'description', 'duration_seconds', 'confidence_score')
        }),
        ('Actions Taken', {
            'fields': ('warning_issued', 'interview_paused', 'interview_terminated')
        }),
        ('Metadata', {
            'fields': ('timestamp', 'frame_data')
        })
    )
    
    def session_info(self, obj):
        return f"Session {obj.proctoring.session.id} - {obj.proctoring.session.role}"
    session_info.short_description = "Session"

@admin.register(FaceRecognitionData)
class FaceRecognitionDataAdmin(admin.ModelAdmin):
    list_display = ['id', 'session_role', 'calibration_successful', 'reference_image_quality', 'baseline_created_at']
    list_filter = ['calibration_successful', 'baseline_created_at']
    readonly_fields = ['baseline_created_at']
    
    fieldsets = (
        ('Session Info', {
            'fields': ('session', 'calibration_successful', 'baseline_created_at')
        }),
        ('Quality Metrics', {
            'fields': ('reference_image_quality', 'face_detection_confidence')
        }),
        ('Technical Data', {
            'fields': ('face_encoding', 'face_landmarks'),
            'classes': ('collapse',)
        })
    )
    
    def session_role(self, obj):
        return f"Session {obj.session.id} - {obj.session.role}"
    session_role.short_description = "Session"

@admin.register(QuestionTemplate)
class QuestionTemplateAdmin(admin.ModelAdmin):
    list_display = ['question_type', 'difficulty', 'language', 'template_preview']
    list_filter = ['question_type', 'difficulty', 'language']
    search_fields = ['template_text', 'language']
    
    def template_preview(self, obj):
        return obj.template_text[:100] + "..." if obj.template_text else ""
    template_preview.short_description = "Template Preview"
