from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.utils import timezone
import os

from hr_app.models import (
    UserProfile, Job, Resume, Application, ResumeRanking,
    InterviewQuestion, OfferLetter, ChatMessage
)
from hr_app.ai_engine import (
    rank_resume_against_job, generate_interview_questions, generate_offer_letter_content
)

class Command(BaseCommand):
    help = 'Seeds initial demo data for HR Assistant AI application.'

    def handle(self, *args, **kwargs):
        self.stdout.write("Seeding HR Assistant AI database...")

        # 1. Create HR Admin User
        admin_user, created = User.objects.get_or_create(username='admin')
        if created:
            admin_user.set_password('admin')
            admin_user.email = 'admin@hrai.company'
            admin_user.first_name = 'HR'
            admin_user.last_name = 'Administrator'
            admin_user.is_staff = True
            admin_user.is_superuser = True
            admin_user.save()

        admin_profile, _ = UserProfile.objects.get_or_create(user=admin_user)
        admin_profile.role = 'hr_admin'
        admin_profile.phone = '+1 (555) 019-9000'
        admin_profile.save()

        self.stdout.write(self.style.SUCCESS("[OK] HR Admin created (Username: 'admin', Password: 'admin')"))

        # 2. Create Sample Jobs
        jobs_data = [
            {
                'title': 'Senior Full Stack Developer',
                'department': 'Engineering',
                'location': 'New York / Remote',
                'job_type': 'Full-time',
                'experience_level': '3-5 years',
                'salary_range': '$110,000 - $140,000',
                'required_skills': 'Python, Django, React, JavaScript, SQL, Docker, REST API',
                'description': 'We are looking for an experienced Full Stack Developer to lead development on our AI HR platforms. You will design web APIs, build intuitive React interfaces, and optimize SQLite/PostgreSQL databases.',
                'responsibilities': '- Architect and implement scalable web applications using Django and modern JavaScript frameworks.\n- Collaborate with AI engineers to integrate ML model outputs into real-time UI components.\n- Write clean, well-tested Python backend code and optimize database queries.'
            },
            {
                'title': 'Lead AI Data Scientist',
                'department': 'Artificial Intelligence',
                'location': 'San Francisco / Remote',
                'job_type': 'Full-time',
                'experience_level': '5+ years',
                'salary_range': '$140,000 - $175,000',
                'required_skills': 'Python, Machine Learning, NLP, TensorFlow, PyTorch, Scikit-Learn, Pandas, NumPy, SQL',
                'description': 'Drive innovation across our AI Resume Parsing, Skill Extraction, and Candidate Matching algorithms. You will build NLP models to analyze resume text and predict job fit.',
                'responsibilities': '- Develop TF-IDF, BERT, and custom NLP models for resume text analysis and skill extraction.\n- Fine-tune ranking heuristics and feature engineering pipelines.\n- Benchmark model accuracy and feature importance.'
            },
            {
                'title': 'Technical Product Manager',
                'department': 'Product & Operations',
                'location': 'Austin, TX',
                'job_type': 'Full-time',
                'experience_level': '2-4 years',
                'salary_range': '$95,000 - $120,000',
                'required_skills': 'Agile, Scrum, Project Management, Communication, Problem Solving, Jira, Product Roadmap',
                'description': 'Oversee product roadmaps for enterprise HR software. Work closely with software engineers, designers, and corporate HR clients to deliver feature enhancements.',
                'responsibilities': '- Translate business requirements into clear technical user stories.\n- Run sprint planning, daily standups, and product demonstrations.\n- Gather feedback from HR administrators and job applicants.'
            }
        ]

        created_jobs = []
        for jdata in jobs_data:
            job, _ = Job.objects.get_or_create(
                title=jdata['title'],
                defaults={
                    'department': jdata['department'],
                    'location': jdata['location'],
                    'job_type': jdata['job_type'],
                    'experience_level': jdata['experience_level'],
                    'salary_range': jdata['salary_range'],
                    'required_skills': jdata['required_skills'],
                    'description': jdata['description'],
                    'responsibilities': jdata['responsibilities'],
                    'status': 'Active',
                    'created_by': admin_user
                }
            )
            created_jobs.append(job)

        self.stdout.write(self.style.SUCCESS(f"[OK] Created {len(created_jobs)} Job Postings"))

        # 3. Create Applicants & Resumes
        applicants_data = [
            {
                'username': 'alex_dev',
                'password': 'password123',
                'first_name': 'Alex',
                'last_name': 'Rivers',
                'email': 'alex.rivers@example.com',
                'phone': '+1 (555) 234-5678',
                'skills': 'Python, Django, React, JavaScript, SQL, REST API, Git, Docker',
                'exp_years': 4,
                'resume_text': """ALEX RIVERS - Senior Full Stack Software Engineer
Email: alex.rivers@example.com | Phone: +1 (555) 234-5678 | New York, NY

SUMMARY:
Results-driven Software Engineer with 4+ years of experience building high-performance web applications using Python, Django, React, and REST APIs. Passionate about web optimization, database design, and cloud deployments.

TECHNICAL SKILLS:
- Languages: Python, JavaScript, TypeScript, SQL, HTML, CSS
- Frameworks: Django, Flask, React, Node.js, Express
- Databases & Tools: SQLite, PostgreSQL, Redis, Docker, Git, REST API

WORK EXPERIENCE:
Senior Software Developer | TechCorp Solutions (2022 - Present)
- Designed and maintained microservices architecture using Django REST framework and React.
- Optimized complex SQL queries, improving overall API response times by 40%.
- Integrated automated testing pipelines with Docker and GitHub Actions.

EDUCATION:
B.S. in Computer Science | Columbia University (2020)"""
            },
            {
                'username': 'sarah_data',
                'password': 'password123',
                'first_name': 'Sarah',
                'last_name': 'Chen',
                'email': 'sarah.chen@example.com',
                'phone': '+1 (555) 876-5432',
                'skills': 'Python, Machine Learning, NLP, TensorFlow, PyTorch, Pandas, Scikit-Learn, SQL',
                'exp_years': 6,
                'resume_text': """SARAH CHEN - Lead Data Scientist & AI Engineer
Email: sarah.chen@example.com | Phone: +1 (555) 876-5432 | San Francisco, CA

SUMMARY:
Accomplished Data Scientist with 6 years of experience building machine learning models, NLP pipelines, and data analytics tools in Python and PyTorch.

TECHNICAL SKILLS:
- AI & Data: Machine Learning, Deep Learning, NLP, TensorFlow, PyTorch, Scikit-Learn, Pandas, NumPy
- Programming: Python, SQL, C++, R
- Cloud: AWS, GCP, Docker, Git

WORK EXPERIENCE:
Lead AI Engineer | DataAI Systems (2021 - Present)
- Built enterprise NLP models for automated document classification and entity extraction.
- Developed recommendation algorithms that boosted user engagement by 28%.

EDUCATION:
M.S. in Artificial Intelligence | Stanford University (2019)"""
            },
            {
                'username': 'michael_pm',
                'password': 'password123',
                'first_name': 'Michael',
                'last_name': 'Ross',
                'email': 'michael.ross@example.com',
                'phone': '+1 (555) 456-7890',
                'skills': 'Agile, Scrum, Project Management, Communication, Problem Solving, Jira',
                'exp_years': 3,
                'resume_text': """MICHAEL ROSS - Technical Product Manager
Email: michael.ross@example.com | Phone: +1 (555) 456-7890 | Austin, TX

SUMMARY:
Customer-obsessed Product Manager with 3 years of experience delivering SaaS products, leading cross-functional teams, and managing Agile sprint backlogs.

SKILLS:
- Product Strategy, Agile, Scrum, Jira, Roadmap Planning, Wireframing, Communication, Leadership

WORK EXPERIENCE:
Product Manager | ProductiveHQ (2022 - Present)
- Led team of 8 software engineers through 25+ successful release cycles.

EDUCATION:
B.B.A. in Information Systems | UT Austin (2021)"""
            }
        ]

        for app_info in applicants_data:
            user, u_created = User.objects.get_or_create(username=app_info['username'])
            if u_created:
                user.set_password(app_info['password'])
                user.first_name = app_info['first_name']
                user.last_name = app_info['last_name']
                user.email = app_info['email']
                user.save()

            profile, _ = UserProfile.objects.get_or_create(user=user)
            profile.role = 'applicant'
            profile.phone = app_info['phone']
            profile.skills = app_info['skills']
            profile.experience_years = app_info['exp_years']
            profile.save()

            # Create Resume
            resume, r_created = Resume.objects.get_or_create(
                applicant=user,
                file_name=f"{user.username}_resume.pdf",
                defaults={
                    'extracted_text': app_info['resume_text'],
                    'extracted_skills': app_info['skills'],
                    'extracted_experience_years': app_info['exp_years'],
                    'extracted_education': "Bachelor's / Master's Degree",
                    'extracted_email': app_info['email'],
                    'extracted_phone': app_info['phone']
                }
            )

            # Create Applications for Matching Jobs
            if app_info['username'] == 'alex_dev':
                target_job = created_jobs[0] # Full Stack
                status = 'Shortlisted'
            elif app_info['username'] == 'sarah_data':
                target_job = created_jobs[1] # AI Data Scientist
                status = 'Selected'
            else:
                target_job = created_jobs[2] # Product Manager
                status = 'Under Review'

            application, a_created = Application.objects.get_or_create(
                job=target_job,
                applicant=user,
                defaults={
                    'resume': resume,
                    'cover_letter': f"Dear Hiring Team, I am excited to submit my application for the {target_job.title} position.",
                    'status': status
                }
            )

            # Generate AI Resume Ranking
            ranking_data = rank_resume_against_job(
                resume_text=app_info['resume_text'],
                applicant_skills=[s.strip() for s in app_info['skills'].split(',')],
                applicant_exp=app_info['exp_years'],
                job_title=target_job.title,
                job_desc=target_job.description,
                required_skills_list=target_job.skills_list,
                required_exp_str=target_job.experience_level
            )

            ResumeRanking.objects.update_or_create(
                application=application,
                defaults={
                    'score': ranking_data['score'],
                    'skills_score': ranking_data['skills_score'],
                    'experience_score': ranking_data['experience_score'],
                    'education_score': ranking_data['education_score'],
                    'matching_skills': ranking_data['matching_skills'],
                    'missing_skills': ranking_data['missing_skills'],
                    'summary_feedback': ranking_data['summary_feedback']
                }
            )

            # Generate Interview Questions
            q_data = generate_interview_questions(
                job_title=target_job.title,
                job_dept=target_job.department,
                candidate_name=user.get_full_name(),
                candidate_skills=app_info['skills'],
                candidate_exp=app_info['exp_years']
            )

            for q in q_data:
                InterviewQuestion.objects.get_or_create(
                    application=application,
                    question_text=q['question_text'],
                    defaults={
                        'category': q['category'],
                        'sample_answer': q['sample_answer']
                    }
                )

            # Generate Offer Letter for Selected Candidate (Sarah Chen)
            if status == 'Selected':
                offer_content = generate_offer_letter_content(
                    candidate_name=user.get_full_name(),
                    candidate_email=user.email,
                    job_title=target_job.title,
                    annual_ctc=target_job.salary_range,
                    joining_date_str=timezone.now().strftime('%Y-%m-%d'),
                    work_location=target_job.location
                )

                OfferLetter.objects.update_or_create(
                    application=application,
                    defaults={
                        'candidate_name': user.get_full_name(),
                        'candidate_email': user.email,
                        'candidate_phone': app_info['phone'],
                        'job_title': target_job.title,
                        'annual_ctc': target_job.salary_range,
                        'work_location': target_job.location,
                        'content': offer_content,
                        'status': 'Generated'
                    }
                )

            # Add Chat Message sample
            ChatMessage.objects.get_or_create(
                user=user,
                sender='user',
                message="Hi AI Assistant, how does my resume score look for this role?",
                defaults={'timestamp': timezone.now()}
            )
            ChatMessage.objects.get_or_create(
                user=user,
                sender='ai',
                message=f"Hello {user.first_name}! Your resume match score for {target_job.title} is currently strong. Keep your technical skills updated!",
                defaults={'timestamp': timezone.now()}
            )

        self.stdout.write(self.style.SUCCESS("[OK] Seeded sample candidates, resumes, applications, AI rankings, interview questions, and offer letters."))
        self.stdout.write(self.style.SUCCESS("HR Assistant AI Database seeding complete!"))
