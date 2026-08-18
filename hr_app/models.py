from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone

ROLE_CHOICES = (
    ('hr_admin', 'HR Admin'),
    ('applicant', 'Job Applicant'),
)

JOB_TYPE_CHOICES = (
    ('Full-time', 'Full-time'),
    ('Part-time', 'Part-time'),
    ('Contract', 'Contract'),
    ('Remote', 'Remote'),
    ('Internship', 'Internship'),
)

JOB_STATUS_CHOICES = (
    ('Active', 'Active'),
    ('Closed', 'Closed'),
    ('Draft', 'Draft'),
)

APPLICATION_STATUS_CHOICES = (
    ('Pending', 'Pending'),
    ('Under Review', 'Under Review'),
    ('Shortlisted', 'Shortlisted'),
    ('Selected', 'Selected'),
    ('Rejected', 'Rejected'),
)

class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='applicant')
    phone = models.CharField(max_length=20, blank=True, null=True)
    location = models.CharField(max_length=100, blank=True, null=True)
    skills = models.TextField(blank=True, null=True, help_text="Comma separated skills")
    experience_years = models.IntegerField(default=0)
    bio = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.get_full_name() or self.user.username} ({self.get_role_display()})"

    @property
    def skills_list(self):
        if not self.skills:
            return []
        return [s.strip() for s in self.skills.split(',') if s.strip()]


class Job(models.Model):
    title = models.CharField(max_length=200)
    department = models.CharField(max_length=100)
    location = models.CharField(max_length=100, default='Remote')
    job_type = models.CharField(max_length=50, choices=JOB_TYPE_CHOICES, default='Full-time')
    experience_level = models.CharField(max_length=50, default='1-3 years')
    salary_range = models.CharField(max_length=100, default='$70,000 - $90,000')
    description = models.TextField()
    required_skills = models.TextField(help_text="Comma separated skills, e.g. Python, Django, SQL")
    responsibilities = models.TextField(blank=True, null=True)
    status = models.CharField(max_length=20, choices=JOB_STATUS_CHOICES, default='Active')
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='created_jobs')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.title} - {self.department}"

    @property
    def skills_list(self):
        if not self.required_skills:
            return []
        return [s.strip() for s in self.required_skills.split(',') if s.strip()]

    @property
    def applications_count(self):
        return self.applications.count()


class Resume(models.Model):
    applicant = models.ForeignKey(User, on_delete=models.CASCADE, related_name='resumes')
    file = models.FileField(upload_to='resumes/')
    file_name = models.CharField(max_length=255)
    extracted_text = models.TextField(blank=True, null=True)
    extracted_skills = models.TextField(blank=True, null=True)
    extracted_experience_years = models.IntegerField(default=0)
    extracted_education = models.CharField(max_length=255, blank=True, null=True)
    extracted_email = models.CharField(max_length=150, blank=True, null=True)
    extracted_phone = models.CharField(max_length=50, blank=True, null=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Resume: {self.file_name} ({self.applicant.username})"


class Application(models.Model):
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name='applications')
    applicant = models.ForeignKey(User, on_delete=models.CASCADE, related_name='applications')
    resume = models.ForeignKey(Resume, on_delete=models.SET_NULL, null=True, blank=True, related_name='applications')
    status = models.CharField(max_length=20, choices=APPLICATION_STATUS_CHOICES, default='Pending')
    cover_letter = models.TextField(blank=True, null=True)
    applied_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('job', 'applicant')
        ordering = ['-applied_at']

    def __str__(self):
        return f"{self.applicant.get_full_name() or self.applicant.username} - {self.job.title}"


class ResumeRanking(models.Model):
    application = models.OneToOneField(Application, on_delete=models.CASCADE, related_name='ranking')
    score = models.IntegerField(default=0, help_text="Ranking score 0-100")
    skills_score = models.IntegerField(default=0)
    experience_score = models.IntegerField(default=0)
    education_score = models.IntegerField(default=0)
    matching_skills = models.TextField(blank=True, null=True, help_text="Comma separated matched skills")
    missing_skills = models.TextField(blank=True, null=True, help_text="Comma separated missing skills")
    summary_feedback = models.TextField(blank=True, null=True)
    ranked_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-score']

    def __str__(self):
        return f"Score: {self.score} for {self.application}"

    @property
    def matching_skills_list(self):
        if not self.matching_skills:
            return []
        return [s.strip() for s in self.matching_skills.split(',') if s.strip()]

    @property
    def missing_skills_list(self):
        if not self.missing_skills:
            return []
        return [s.strip() for s in self.missing_skills.split(',') if s.strip()]


class InterviewQuestion(models.Model):
    QUESTION_TYPE_CHOICES = (
        ('Technical', 'Technical'),
        ('Behavioral', 'Behavioral'),
        ('HR', 'HR & Culture Fit'),
    )
    application = models.ForeignKey(Application, on_delete=models.CASCADE, related_name='interview_questions')
    category = models.CharField(max_length=30, choices=QUESTION_TYPE_CHOICES, default='Technical')
    question_text = models.TextField()
    sample_answer = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"[{self.category}] {self.question_text[:50]}"


class OfferLetter(models.Model):
    OFFER_STATUS_CHOICES = (
        ('Draft', 'Draft'),
        ('Generated', 'Generated'),
        ('Sent', 'Sent'),
        ('Accepted', 'Accepted'),
    )
    application = models.OneToOneField(Application, on_delete=models.CASCADE, related_name='offer_letter')
    candidate_name = models.CharField(max_length=150)
    candidate_email = models.EmailField()
    candidate_phone = models.CharField(max_length=30, blank=True, null=True)
    job_title = models.CharField(max_length=150)
    annual_ctc = models.CharField(max_length=50)
    joining_date = models.DateField(default=timezone.now)
    work_location = models.CharField(max_length=150, default='Office HQ')
    terms_conditions = models.TextField(blank=True, null=True)
    content = models.TextField()
    status = models.CharField(max_length=20, choices=OFFER_STATUS_CHOICES, default='Generated')
    generated_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Offer Letter: {self.candidate_name} - {self.job_title}"


class ChatMessage(models.Model):
    SENDER_CHOICES = (
        ('user', 'User'),
        ('ai', 'AI Assistant'),
    )
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='chat_messages')
    sender = models.CharField(max_length=10, choices=SENDER_CHOICES)
    message = models.TextField()
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['timestamp']

    def __str__(self):
        return f"{self.user.username} ({self.sender}): {self.message[:30]}"
