from django.contrib import admin
from .models import UserProfile, Job, Resume, Application, ResumeRanking, InterviewQuestion, OfferLetter, ChatMessage

@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'role', 'phone', 'location', 'experience_years', 'created_at')
    list_filter = ('role',)
    search_fields = ('user__username', 'user__first_name', 'user__last_name', 'user__email', 'skills')

@admin.register(Job)
class JobAdmin(admin.ModelAdmin):
    list_display = ('title', 'department', 'job_type', 'experience_level', 'salary_range', 'status', 'created_at')
    list_filter = ('department', 'job_type', 'status')
    search_fields = ('title', 'required_skills', 'description')

@admin.register(Resume)
class ResumeAdmin(admin.ModelAdmin):
    list_display = ('applicant', 'file_name', 'extracted_email', 'extracted_phone', 'uploaded_at')
    search_fields = ('applicant__username', 'file_name', 'extracted_skills')

@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = ('applicant', 'job', 'status', 'applied_at')
    list_filter = ('status', 'job')
    search_fields = ('applicant__username', 'job__title')

@admin.register(ResumeRanking)
class ResumeRankingAdmin(admin.ModelAdmin):
    list_display = ('application', 'score', 'skills_score', 'experience_score', 'education_score', 'ranked_at')
    list_filter = ('score',)
    search_fields = ('application__applicant__username', 'application__job__title')

@admin.register(InterviewQuestion)
class InterviewQuestionAdmin(admin.ModelAdmin):
    list_display = ('application', 'category', 'question_text', 'created_at')
    list_filter = ('category',)
    search_fields = ('question_text', 'application__applicant__username')

@admin.register(OfferLetter)
class OfferLetterAdmin(admin.ModelAdmin):
    list_display = ('candidate_name', 'job_title', 'annual_ctc', 'status', 'generated_at')
    list_filter = ('status',)
    search_fields = ('candidate_name', 'candidate_email', 'job_title')

@admin.register(ChatMessage)
class ChatMessageAdmin(admin.ModelAdmin):
    list_display = ('user', 'sender', 'message', 'timestamp')
    list_filter = ('sender',)
    search_fields = ('user__username', 'message')
