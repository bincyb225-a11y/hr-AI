import os
import json
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse, HttpResponse
from django.db.models import Q, Count, Avg
from django.utils import timezone
import csv

from .models import (
    UserProfile, Job, Resume, Application, ResumeRanking,
    InterviewQuestion, OfferLetter, ChatMessage,
    APPLICATION_STATUS_CHOICES
)
from .ai_engine import (
    extract_text_from_file, parse_resume_info, rank_resume_against_job,
    generate_interview_questions, generate_offer_letter_content, chatbot_ai_response
)

# Helper function for HR access check
def is_hr_admin(user):
    return hasattr(user, 'profile') and user.profile.role == 'hr_admin'

# --- AUTHENTICATION VIEWS ---

def login_view(request):
    if request.user.is_authenticated:
        if is_hr_admin(request.user):
            return redirect('admin_dashboard')
        return redirect('applicant_dashboard')

    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        role_type = request.POST.get('role_type', 'applicant')

        user = authenticate(request, username=username, password=password)
        if user:
            # Ensure profile exists
            profile, created = UserProfile.objects.get_or_create(user=user)
            if created:
                profile.role = role_type
                profile.save()

            login(request, user)
            messages.success(request, f"Welcome back, {user.get_full_name() or user.username}!")

            if profile.role == 'hr_admin' or user.is_superuser:
                return redirect('admin_dashboard')
            else:
                return redirect('applicant_dashboard')
        else:
            messages.error(request, "Invalid username or password.")

    return render(request, 'auth/login.html')


def register_view(request):
    if request.user.is_authenticated:
        return redirect('applicant_dashboard')

    if request.method == 'POST':
        username = request.POST.get('username')
        email = request.POST.get('email')
        password = request.POST.get('password')
        first_name = request.POST.get('first_name', '')
        last_name = request.POST.get('last_name', '')
        phone = request.POST.get('phone', '')
        role = request.POST.get('role', 'applicant')
        skills = request.POST.get('skills', '')
        experience_years = request.POST.get('experience_years', 0)

        if User.objects.filter(username=username).exists():
            messages.error(request, "Username is already taken.")
            return render(request, 'auth/register.html')

        if User.objects.filter(email=email).exists():
            messages.error(request, "Email address is already registered.")
            return render(request, 'auth/register.html')

        user = User.objects.create_user(
            username=username,
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name
        )

        UserProfile.objects.create(
            user=user,
            role=role,
            phone=phone,
            skills=skills,
            experience_years=int(experience_years) if experience_years else 0
        )

        login(request, user)
        messages.success(request, "Account created successfully!")
        
        if role == 'hr_admin':
            return redirect('admin_dashboard')
        return redirect('applicant_dashboard')

    return render(request, 'auth/register.html')


def logout_view(request):
    logout(request)
    messages.info(request, "You have been logged out.")
    return redirect('login')


# --- APPLICANT MODULE VIEWS ---

@login_required
def applicant_dashboard(request):
    user = request.user
    applications = Application.objects.filter(applicant=user).select_related('job', 'resume', 'ranking')
    resumes = Resume.objects.filter(applicant=user)
    
    context = {
        'applications': applications,
        'resumes': resumes,
        'total_applications': applications.count(),
        'shortlisted_count': applications.filter(status__in=['Shortlisted', 'Selected']).count(),
        'pending_count': applications.filter(status='Pending').count(),
    }
    return render(request, 'applicant/dashboard.html', context)


@login_required
def job_list(request):
    query = request.GET.get('q', '')
    dept = request.GET.get('dept', '')
    job_type = request.GET.get('job_type', '')

    jobs = Job.objects.filter(status='Active')

    if query:
        jobs = jobs.filter(
            Q(title__icontains=query) |
            Q(required_skills__icontains=query) |
            Q(description__icontains=query) |
            Q(location__icontains=query)
        )
    if dept:
        jobs = jobs.filter(department=dept)
    if job_type:
        jobs = jobs.filter(job_type=job_type)

    # Get user's applied job IDs
    applied_job_ids = Application.objects.filter(applicant=request.user).values_list('job_id', flat=True)

    departments = Job.objects.values_list('department', flat=True).distinct()

    context = {
        'jobs': jobs,
        'query': query,
        'selected_dept': dept,
        'selected_type': job_type,
        'departments': departments,
        'applied_job_ids': list(applied_job_ids),
    }
    return render(request, 'applicant/job_list.html', context)


@login_required
def job_detail(request, job_id):
    job = get_object_or_404(Job, id=job_id)
    user_application = Application.objects.filter(applicant=request.user, job=job).first()
    user_resumes = Resume.objects.filter(applicant=request.user)

    context = {
        'job': job,
        'user_application': user_application,
        'user_resumes': user_resumes,
    }
    return render(request, 'applicant/job_detail.html', context)


@login_required
def apply_job(request, job_id):
    job = get_object_or_404(Job, id=job_id)

    if Application.objects.filter(applicant=request.user, job=job).exists():
        messages.warning(request, "You have already applied for this job.")
        return redirect('job_detail', job_id=job.id)

    if request.method == 'POST':
        cover_letter = request.POST.get('cover_letter', '')
        resume_choice = request.POST.get('resume_choice') # 'existing' or 'new'
        resume_obj = None

        if resume_choice == 'existing':
            resume_id = request.POST.get('existing_resume_id')
            if resume_id:
                resume_obj = Resume.objects.filter(id=resume_id, applicant=request.user).first()

        if not resume_obj and 'resume_file' in request.FILES:
            uploaded_file = request.FILES['resume_file']
            
            # Save file & extract text
            resume_obj = Resume.objects.create(
                applicant=request.user,
                file=uploaded_file,
                file_name=uploaded_file.name
            )

            # Process AI Extraction
            file_path = resume_obj.file.path
            extracted_text = extract_text_from_file(file_path)
            parsed_info = parse_resume_info(extracted_text)

            resume_obj.extracted_text = extracted_text
            resume_obj.extracted_skills = ', '.join(parsed_info['skills'])
            resume_obj.extracted_experience_years = parsed_info['experience_years']
            resume_obj.extracted_education = parsed_info['education']
            resume_obj.extracted_email = parsed_info['email'] or request.user.email
            resume_obj.extracted_phone = parsed_info['phone'] or request.user.profile.phone
            resume_obj.save()

            # Update User profile phone & skills if empty
            profile = request.user.profile
            if not profile.phone and parsed_info['phone']:
                profile.phone = parsed_info['phone']
            if not profile.skills and parsed_info['skills']:
                profile.skills = ', '.join(parsed_info['skills'])
            profile.save()

        if not resume_obj:
            messages.error(request, "Please upload or select a resume to apply.")
            return redirect('job_detail', job_id=job.id)

        # Create Application
        application = Application.objects.create(
            job=job,
            applicant=request.user,
            resume=resume_obj,
            cover_letter=cover_letter,
            status='Pending'
        )

        # Automatically Trigger AI Resume Ranking
        app_skills = resume_obj.extracted_skills_list if hasattr(resume_obj, 'extracted_skills_list') else [s.strip() for s in (resume_obj.extracted_skills or '').split(',') if s.strip()]
        ranking_data = rank_resume_against_job(
            resume_text=resume_obj.extracted_text or '',
            applicant_skills=app_skills,
            applicant_exp=resume_obj.extracted_experience_years,
            job_title=job.title,
            job_desc=job.description,
            required_skills_list=job.skills_list,
            required_exp_str=job.experience_level
        )

        ResumeRanking.objects.create(
            application=application,
            score=ranking_data['score'],
            skills_score=ranking_data['skills_score'],
            experience_score=ranking_data['experience_score'],
            education_score=ranking_data['education_score'],
            matching_skills=ranking_data['matching_skills'],
            missing_skills=ranking_data['missing_skills'],
            summary_feedback=ranking_data['summary_feedback']
        )

        messages.success(request, f"Your application for '{job.title}' was successfully submitted!")
        return redirect('applicant_dashboard')

    return redirect('job_detail', job_id=job.id)


@login_required
def applicant_chatbot(request):
    chat_history = ChatMessage.objects.filter(user=request.user)
    return render(request, 'applicant/chatbot.html', {'chat_history': chat_history})


@login_required
def ai_chatbot_api(request):
    if request.method == 'POST':
        data = json.loads(request.body)
        user_message = data.get('message', '').strip()

        if not user_message:
            return JsonResponse({'error': 'Empty message'}, status=400)

        # Save User Message
        ChatMessage.objects.create(user=request.user, sender='user', message=user_message)

        # Fetch Applicant Application Context
        user_apps = Application.objects.filter(applicant=request.user).select_related('job')
        applied_jobs = [
            {
                'job_title': app.job.title,
                'status': app.status,
                'applied_at': app.applied_at.strftime('%b %d, %Y')
            }
            for app in user_apps
        ]

        # Generate AI Response
        user_name = request.user.first_name or request.user.username
        ai_reply = chatbot_ai_response(
            user_query=user_message,
            user_name=user_name,
            applied_jobs=applied_jobs
        )

        # Save AI Response
        ChatMessage.objects.create(user=request.user, sender='ai', message=ai_reply)

        return JsonResponse({
            'user_message': user_message,
            'ai_reply': ai_reply,
            'timestamp': timezone.now().strftime('%H:%M')
        })

    return JsonResponse({'error': 'Invalid request method'}, status=405)


# --- HR ADMIN MODULE VIEWS ---

@login_required
def admin_dashboard(request):
    if not is_hr_admin(request.user) and not request.user.is_superuser:
        messages.error(request, "Access restricted to HR Admin.")
        return redirect('applicant_dashboard')

    total_applicants = UserProfile.objects.filter(role='applicant').count()
    total_jobs = Job.objects.count()
    active_jobs = Job.objects.filter(status='Active').count()
    selected_candidates = Application.objects.filter(status='Selected').count()
    pending_applications = Application.objects.filter(status='Pending').count()
    total_applications = Application.objects.count()

    avg_score = ResumeRanking.objects.aggregate(Avg('score'))['score__avg'] or 0

    recent_applications = Application.objects.select_related('applicant', 'job', 'ranking').order_by('-applied_at')[:8]

    # Chart data: score distribution
    high_match = ResumeRanking.objects.filter(score__gte=80).count()
    med_match = ResumeRanking.objects.filter(score__gte=60, score__lt=80).count()
    low_match = ResumeRanking.objects.filter(score__lt=60).count()

    context = {
        'total_applicants': total_applicants,
        'total_jobs': total_jobs,
        'active_jobs': active_jobs,
        'selected_candidates': selected_candidates,
        'pending_applications': pending_applications,
        'total_applications': total_applications,
        'avg_score': round(avg_score, 1),
        'recent_applications': recent_applications,
        'high_match': high_match,
        'med_match': med_match,
        'low_match': low_match,
    }
    return render(request, 'admin/dashboard.html', context)


@login_required
def job_manage(request):
    if not is_hr_admin(request.user) and not request.user.is_superuser:
        return redirect('applicant_dashboard')

    jobs = Job.objects.all().annotate(app_count=Count('applications')).order_by('-created_at')
    return render(request, 'admin/jobs.html', {'jobs': jobs})


@login_required
def job_create_edit(request, job_id=None):
    if not is_hr_admin(request.user) and not request.user.is_superuser:
        return redirect('applicant_dashboard')

    job = get_object_or_404(Job, id=job_id) if job_id else None

    if request.method == 'POST':
        title = request.POST.get('title')
        department = request.POST.get('department')
        location = request.POST.get('location', 'Remote')
        job_type = request.POST.get('job_type', 'Full-time')
        experience_level = request.POST.get('experience_level', '1-3 years')
        salary_range = request.POST.get('salary_range', '$70,000 - $90,000')
        required_skills = request.POST.get('required_skills', '')
        description = request.POST.get('description', '')
        responsibilities = request.POST.get('responsibilities', '')
        status = request.POST.get('status', 'Active')

        if job:
            job.title = title
            job.department = department
            job.location = location
            job.job_type = job_type
            job.experience_level = experience_level
            job.salary_range = salary_range
            job.required_skills = required_skills
            job.description = description
            job.responsibilities = responsibilities
            job.status = status
            job.save()
            messages.success(request, f"Job '{job.title}' updated successfully.")
        else:
            Job.objects.create(
                title=title,
                department=department,
                location=location,
                job_type=job_type,
                experience_level=experience_level,
                salary_range=salary_range,
                required_skills=required_skills,
                description=description,
                responsibilities=responsibilities,
                status=status,
                created_by=request.user
            )
            messages.success(request, f"New Job Posting '{title}' created successfully!")

        return redirect('job_manage')

    return render(request, 'admin/job_form.html', {'job': job})


@login_required
def job_delete(request, job_id):
    if not is_hr_admin(request.user) and not request.user.is_superuser:
        return redirect('applicant_dashboard')

    job = get_object_or_404(Job, id=job_id)
    job.delete()
    messages.success(request, "Job posting deleted successfully.")
    return redirect('job_manage')


@login_required
def applicant_list(request):
    if not is_hr_admin(request.user) and not request.user.is_superuser:
        return redirect('applicant_dashboard')

    query = request.GET.get('q', '')
    status_filter = request.GET.get('status', '')
    job_filter = request.GET.get('job_id', '')

    applications = Application.objects.select_related('applicant', 'applicant__profile', 'job', 'resume', 'ranking').all()

    if status_filter:
        applications = applications.filter(status=status_filter)
    else:
        # Exclude already selected candidates from main applicant registry
        applications = applications.exclude(status='Selected')

    if query:
        applications = applications.filter(
            Q(applicant__first_name__icontains=query) |
            Q(applicant__last_name__icontains=query) |
            Q(applicant__email__icontains=query) |
            Q(applicant__profile__skills__icontains=query) |
            Q(resume__extracted_skills__icontains=query)
        )
    if job_filter:
        applications = applications.filter(job_id=job_filter)

    jobs = Job.objects.all()

    context = {
        'applications': applications,
        'query': query,
        'status_filter': status_filter,
        'job_filter': job_filter,
        'jobs': jobs,
    }
    return render(request, 'admin/applicants.html', context)


@login_required
def selected_candidates_list(request):
    if not is_hr_admin(request.user) and not request.user.is_superuser:
        return redirect('applicant_dashboard')

    query = request.GET.get('q', '')
    job_filter = request.GET.get('job_id', '')

    applications = Application.objects.select_related('applicant', 'applicant__profile', 'job', 'resume', 'ranking', 'offer_letter').filter(status='Selected')

    if query:
        applications = applications.filter(
            Q(applicant__first_name__icontains=query) |
            Q(applicant__last_name__icontains=query) |
            Q(applicant__email__icontains=query) |
            Q(applicant__profile__skills__icontains=query) |
            Q(job__title__icontains=query)
        )
    if job_filter:
        applications = applications.filter(job_id=job_filter)

    jobs = Job.objects.all()

    context = {
        'applications': applications,
        'query': query,
        'job_filter': job_filter,
        'jobs': jobs,
    }
    return render(request, 'admin/selected_candidates.html', context)


@login_required
def applicant_detail(request, app_id):
    if not is_hr_admin(request.user) and not request.user.is_superuser:
        return redirect('applicant_dashboard')

    application = get_object_or_404(Application.objects.select_related('applicant', 'applicant__profile', 'job', 'resume', 'ranking'), id=app_id)
    interview_questions = InterviewQuestion.objects.filter(application=application)
    offer_letter = getattr(application, 'offer_letter', None)

    if request.method == 'POST':
        new_status = request.POST.get('status')
        valid_statuses = [s[0] for s in APPLICATION_STATUS_CHOICES]
        if new_status and new_status in valid_statuses:
            application.status = new_status
            application.save()
            messages.success(request, f"Application status updated to '{new_status}' successfully!")
            return redirect('applicant_detail', app_id=application.id)
        else:
            messages.error(request, "Invalid status selected. Please try again.")

    context = {
        'application': application,
        'interview_questions': interview_questions,
        'offer_letter': offer_letter,
        'has_resume_file': bool(application.resume and application.resume.file and application.resume.file.name),
    }
    return render(request, 'admin/applicant_detail.html', context)


@login_required
def resume_ranking_page(request):
    if not is_hr_admin(request.user) and not request.user.is_superuser:
        return redirect('applicant_dashboard')

    job_id = request.GET.get('job_id', '')

    # Exclude already selected candidates from resume ranking matrix
    rankings = ResumeRanking.objects.select_related(
        'application', 'application__applicant', 'application__applicant__profile',
        'application__job', 'application__resume'
    ).exclude(application__status='Selected').order_by('-score')

    if job_id:
        rankings = rankings.filter(application__job_id=job_id)

    top_candidate = rankings.first()

    jobs = Job.objects.all()

    context = {
        'rankings': rankings,
        'top_candidate': top_candidate,
        'jobs': jobs,
        'selected_job_id': job_id,
    }
    return render(request, 'admin/resume_ranking.html', context)


@login_required
def trigger_ai_ranking(request, app_id):
    if not is_hr_admin(request.user) and not request.user.is_superuser:
        return redirect('applicant_dashboard')

    application = get_object_or_404(Application, id=app_id)
    job = application.job
    resume = application.resume

    resume_text = resume.extracted_text if resume else ""
    app_skills = [s.strip() for s in (resume.extracted_skills if resume else "").split(',') if s.strip()]
    app_exp = resume.extracted_experience_years if resume else 1

    ranking_data = rank_resume_against_job(
        resume_text=resume_text,
        applicant_skills=app_skills,
        applicant_exp=app_exp,
        job_title=job.title,
        job_desc=job.description,
        required_skills_list=job.skills_list,
        required_exp_str=job.experience_level
    )

    ranking, created = ResumeRanking.objects.get_or_create(application=application)
    ranking.score = ranking_data['score']
    ranking.skills_score = ranking_data['skills_score']
    ranking.experience_score = ranking_data['experience_score']
    ranking.education_score = ranking_data['education_score']
    ranking.matching_skills = ranking_data['matching_skills']
    ranking.missing_skills = ranking_data['missing_skills']
    ranking.summary_feedback = ranking_data['summary_feedback']
    ranking.save()

    messages.success(request, f"Re-ranked application score for {application.applicant.username}: {ranking.score}/100")
    return redirect('resume_ranking_page')


@login_required
def interview_generator_page(request):
    if not is_hr_admin(request.user) and not request.user.is_superuser:
        return redirect('applicant_dashboard')

    app_id = request.GET.get('app_id', '')
    selected_application = None
    generated_questions = []

    if app_id:
        selected_application = get_object_or_404(
            Application.objects.select_related('applicant', 'applicant__profile', 'job', 'resume'),
            id=app_id
        )

        if request.GET.get('generate') == 'true' or not InterviewQuestion.objects.filter(application=selected_application).exists():
            # Delete old questions if regenerating
            if request.GET.get('regenerate') == 'true':
                InterviewQuestion.objects.filter(application=selected_application).delete()

            # Generate fresh questions
            applicant = selected_application.applicant
            job = selected_application.job
            resume = selected_application.resume

            q_data = generate_interview_questions(
                job_title=job.title,
                job_dept=job.department,
                candidate_name=applicant.get_full_name() or applicant.username,
                candidate_skills=resume.extracted_skills if resume else applicant.profile.skills,
                candidate_exp=resume.extracted_experience_years if resume else applicant.profile.experience_years,
                resume_text=resume.extracted_text if resume else ""
            )

            for item in q_data:
                InterviewQuestion.objects.create(
                    application=selected_application,
                    category=item['category'],
                    question_text=item['question_text'],
                    sample_answer=item['sample_answer']
                )

        generated_questions = InterviewQuestion.objects.filter(application=selected_application)

    all_applications = Application.objects.select_related('applicant', 'job').all()

    context = {
        'all_applications': all_applications,
        'selected_application': selected_application,
        'generated_questions': generated_questions,
    }
    return render(request, 'admin/interview_questions.html', context)


@login_required
def offer_letter_page(request):
    if not is_hr_admin(request.user) and not request.user.is_superuser:
        return redirect('applicant_dashboard')

    app_id = request.GET.get('app_id', '')
    selected_application = None
    offer_letter = None

    if app_id:
        selected_application = get_object_or_404(
            Application.objects.select_related('applicant', 'applicant__profile', 'job', 'resume'),
            id=app_id
        )
        offer_letter = getattr(selected_application, 'offer_letter', None)

        if request.method == 'POST':
            candidate_name = request.POST.get('candidate_name')
            candidate_email = request.POST.get('candidate_email')
            candidate_phone = request.POST.get('candidate_phone')
            job_title = request.POST.get('job_title')
            annual_ctc = request.POST.get('annual_ctc')
            joining_date = request.POST.get('joining_date')
            work_location = request.POST.get('work_location')
            content = request.POST.get('content')

            if not offer_letter:
                offer_letter = OfferLetter(application=selected_application)

            offer_letter.candidate_name = candidate_name
            offer_letter.candidate_email = candidate_email
            offer_letter.candidate_phone = candidate_phone
            offer_letter.job_title = job_title
            offer_letter.annual_ctc = annual_ctc
            if joining_date:
                offer_letter.joining_date = joining_date
            offer_letter.work_location = work_location
            offer_letter.content = content
            offer_letter.status = 'Generated'
            offer_letter.save()

            # Update application status to "Selected"
            selected_application.status = 'Selected'
            selected_application.save()

            messages.success(request, f"Offer letter generated and candidate '{candidate_name}' status updated to 'Selected'!")
            return redirect(f"/offer-letter/?app_id={selected_application.id}")

        elif not offer_letter:
            # Auto-populate preview text
            applicant = selected_application.applicant
            job = selected_application.job
            cand_name = applicant.get_full_name() or applicant.username
            cand_email = applicant.email
            cand_phone = applicant.profile.phone if hasattr(applicant, 'profile') else ''

            auto_content = generate_offer_letter_content(
                candidate_name=cand_name,
                candidate_email=cand_email,
                job_title=job.title,
                annual_ctc=job.salary_range,
                joining_date_str=timezone.now().strftime('%Y-%m-%d'),
                work_location=job.location
            )

            offer_letter = OfferLetter(
                application=selected_application,
                candidate_name=cand_name,
                candidate_email=cand_email,
                candidate_phone=cand_phone,
                job_title=job.title,
                annual_ctc=job.salary_range,
                work_location=job.location,
                content=auto_content,
                status='Draft'
            )

    all_applications = Application.objects.select_related('applicant', 'job').all()

    context = {
        'all_applications': all_applications,
        'selected_application': selected_application,
        'offer_letter': offer_letter,
    }
    return render(request, 'admin/offer_letter.html', context)


@login_required
def export_rankings_csv(request):
    if not is_hr_admin(request.user) and not request.user.is_superuser:
        return redirect('applicant_dashboard')

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="HR_AI_Resume_Rankings.csv"'

    writer = csv.writer(response)
    writer.writerow(['Rank', 'Candidate Name', 'Email', 'Phone', 'Job Title', 'Resume Match Score', 'Skills Score', 'Matching Skills', 'Status'])

    rankings = ResumeRanking.objects.select_related('application', 'application__applicant', 'application__job').order_by('-score')

    for rank, r in enumerate(rankings, start=1):
        app = r.application
        cand = app.applicant
        phone = cand.profile.phone if hasattr(cand, 'profile') else ''
        writer.writerow([
            rank,
            cand.get_full_name() or cand.username,
            cand.email,
            phone,
            app.job.title,
            f"{r.score}/100",
            f"{r.skills_score}%",
            r.matching_skills,
            app.status
        ])

    return response
