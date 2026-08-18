from django.urls import path
from . import views

urlpatterns = [
    # Auth
    path('', views.login_view, name='home'),
    path('login/', views.login_view, name='login'),
    path('register/', views.register_view, name='register'),
    path('logout/', views.logout_view, name='logout'),

    # Applicant Module
    path('applicant/dashboard/', views.applicant_dashboard, name='applicant_dashboard'),
    path('jobs/', views.job_list, name='job_list'),
    path('jobs/<int:job_id>/', views.job_detail, name='job_detail'),
    path('jobs/<int:job_id>/apply/', views.apply_job, name='apply_job'),
    path('chatbot/', views.applicant_chatbot, name='applicant_chatbot'),
    path('api/chatbot/', views.ai_chatbot_api, name='ai_chatbot_api'),

    # HR Admin Module
    path('dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('hr-admin/jobs/', views.job_manage, name='job_manage'),
    path('hr-admin/jobs/create/', views.job_create_edit, name='job_create'),
    path('hr-admin/jobs/<int:job_id>/edit/', views.job_create_edit, name='job_edit'),
    path('hr-admin/jobs/<int:job_id>/delete/', views.job_delete, name='job_delete'),
    path('hr-admin/applicants/', views.applicant_list, name='applicant_list'),
    path('hr-admin/selected-candidates/', views.selected_candidates_list, name='selected_candidates_list'),
    path('hr-admin/applicants/<int:app_id>/', views.applicant_detail, name='applicant_detail'),
    path('hr-admin/resume-ranking/', views.resume_ranking_page, name='resume_ranking_page'),
    path('hr-admin/resume-ranking/<int:app_id>/trigger/', views.trigger_ai_ranking, name='trigger_ai_ranking'),
    path('hr-admin/interview-questions/', views.interview_generator_page, name='interview_generator_page'),
    path('offer-letter/', views.offer_letter_page, name='offer_letter_page'),
    path('export/rankings-csv/', views.export_rankings_csv, name='export_rankings_csv'),
]
