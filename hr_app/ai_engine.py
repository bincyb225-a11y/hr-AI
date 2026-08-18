import re
import os
import docx
import pdfplumber
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

# Common Tech & Soft Skill Dictionary for NLP extraction
KNOWN_SKILLS = [
    "Python", "Django", "Flask", "FastAPI", "JavaScript", "React", "Vue", "Angular", "HTML", "CSS",
    "SQL", "SQLite", "PostgreSQL", "MySQL", "MongoDB", "Redis", "Git", "GitHub", "Docker", "Kubernetes",
    "AWS", "Azure", "GCP", "Linux", "REST API", "GraphQL", "Machine Learning", "Data Analysis", "Pandas",
    "NumPy", "Scikit-Learn", "TensorFlow", "PyTorch", "NLP", "C++", "Java", "C#", ".NET", "PHP", "Laravel",
    "Node.js", "Express", "TypeScript", "Tailwind", "Bootstrap", "Agile", "Scrum", "Jira", "Project Management",
    "Communication", "Leadership", "Problem Solving", "Teamwork", "Customer Service", "Sales", "Marketing",
    "Accounting", "Financial Analysis", "HR Management", "Recruitment", "Payroll", "Public Speaking"
]

def extract_text_from_file(file_path):
    """Extract raw text from PDF or DOCX file."""
    ext = os.path.splitext(file_path)[1].lower()
    text = ""

    if ext == '.pdf':
        try:
            with pdfplumber.open(file_path) as pdf:
                for page in pdf.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text + "\n"
        except Exception as e:
            text = f"Error extracting PDF: {str(e)}"
    elif ext in ['.docx', '.doc']:
        try:
            doc = docx.Document(file_path)
            for para in doc.paragraphs:
                text += para.text + "\n"
        except Exception as e:
            text = f"Error extracting DOCX: {str(e)}"
    else:
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                text = f.read()
        except Exception as e:
            text = f"Error reading text file: {str(e)}"

    return text.strip()

def parse_resume_info(text):
    """Extract candidate email, phone, skills, and estimated experience years from resume text."""
    if not text:
        return {
            'email': '',
            'phone': '',
            'skills': [],
            'experience_years': 0,
            'education': 'Bachelor\'s Degree'
        }

    # Extract Email
    email_match = re.search(r'[\w\.-]+@[\w\.-]+\.\w+', text)
    email = email_match.group(0) if email_match else ''

    # Extract Phone
    phone_match = re.search(r'(\+?\d{1,3}[-.\s]?)?(\(?\d{3}\)?[-.\s]?)?\d{3}[-.\s]?\d{4}', text)
    phone = phone_match.group(0) if phone_match else ''

    # Extract Skills
    found_skills = []
    text_lower = text.lower()
    for skill in KNOWN_SKILLS:
        pattern = r'\b' + re.escape(skill.lower()) + r'\b'
        if re.search(pattern, text_lower):
            found_skills.append(skill)

    # Extract Experience Years
    exp_years = 0
    exp_matches = re.findall(r'(\d+)\+?\s*(?:years?|yrs?)\s*(?:of)?\s*(?:experience|exp)?', text_lower)
    if exp_matches:
        try:
            exp_years = max([int(x) for x in exp_matches if int(x) <= 40])
        except ValueError:
            exp_years = 2
    else:
        # Check for year ranges e.g. 2018-2023
        year_ranges = re.findall(r'(20\d{2})\s*[-–]\s*(20\d{2}|present)', text_lower)
        if year_ranges:
            total_dur = 0
            for start, end in year_ranges:
                end_yr = 2026 if end == 'present' else int(end)
                total_dur += max(0, end_yr - int(start))
            exp_years = min(total_dur, 35)

    # Simple education detection
    education = 'Bachelor\'s Degree'
    if 'master' in text_lower or 'm.s' in text_lower or 'm.tech' in text_lower or 'mba' in text_lower:
        education = 'Master\'s Degree'
    elif 'phd' in text_lower or 'doctorate' in text_lower:
        education = 'Ph.D.'
    elif 'diploma' in text_lower or 'associate' in text_lower:
        education = 'Diploma / Associate Degree'

    return {
        'email': email,
        'phone': phone,
        'skills': found_skills,
        'experience_years': exp_years if exp_years > 0 else 1,
        'education': education
    }

def rank_resume_against_job(resume_text, applicant_skills, applicant_exp, job_title, job_desc, required_skills_list, required_exp_str="1-3 years"):
    """
    Perform AI Ranking of resume against job description.
    Returns dict with overall score (0-100), skills_score, experience_score, matching_skills, missing_skills, feedback.
    """
    # 1. Skills Matching Score (45% weight)
    req_skills_clean = [s.strip().lower() for s in required_skills_list if s.strip()]
    app_skills_clean = [s.strip().lower() for s in applicant_skills if s.strip()]

    # Also parse skills from raw text if applicant skills is empty
    if not app_skills_clean and resume_text:
        text_lower = resume_text.lower()
        for skill in KNOWN_SKILLS:
            if re.search(r'\b' + re.escape(skill.lower()) + r'\b', text_lower):
                app_skills_clean.append(skill.lower())

    matching_skills = []
    missing_skills = []

    if req_skills_clean:
        for req in req_skills_clean:
            # check exact or partial match
            match = False
            for app_s in app_skills_clean:
                if req in app_s or app_s in req:
                    match = True
                    break
            if not match and resume_text and req in resume_text.lower():
                match = True

            if match:
                # Find capitalized skill name for display
                matching_skills.append(req.title())
            else:
                missing_skills.append(req.title())

        skill_ratio = len(matching_skills) / len(req_skills_clean)
        skills_score = int(skill_ratio * 100)
    else:
        skills_score = 80
        matching_skills = [s.title() for s in app_skills_clean[:5]]

    # 2. Text Similarity via TF-IDF (35% weight)
    combined_job_text = f"{job_title} {job_desc} {' '.join(required_skills_list)}"
    combined_resume = f"{resume_text} {' '.join(applicant_skills)}"

    try:
        vectorizer = TfidfVectorizer(stop_words='english')
        tfidf_matrix = vectorizer.fit_transform([combined_job_text, combined_resume])
        cosine_sim = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])[0][0]
        tfidf_score = int(min(1.0, max(0.0, cosine_sim * 1.8)) * 100)
    except Exception:
        tfidf_score = 70

    # 3. Experience Match Score (20% weight)
    req_exp = 2
    if '5' in required_exp_str or 'senior' in job_title.lower() or 'lead' in job_title.lower():
        req_exp = 5
    elif '3' in required_exp_str:
        req_exp = 3

    if applicant_exp >= req_exp:
        experience_score = 95
    else:
        diff = req_exp - applicant_exp
        experience_score = max(40, 90 - (diff * 20))

    # Overall Score Calculation (0-100)
    total_score = int((skills_score * 0.45) + (tfidf_score * 0.35) + (experience_score * 0.20))
    total_score = min(98, max(35, total_score))

    # Generate Feedback Summary
    if total_score >= 85:
        feedback = f"Outstanding match for {job_title}! Candidate demonstrates strong expertise in key required skills ({', '.join(matching_skills[:4])}) and aligns exceptionally well with job requirements."
    elif total_score >= 70:
        feedback = f"Strong candidate for {job_title}. Possesses core competencies in {', '.join(matching_skills[:3]) if matching_skills else 'relevant technical areas'}. Minor skill gaps in {', '.join(missing_skills[:2]) if missing_skills else 'specialized tools'} can be developed."
    elif total_score >= 50:
        feedback = f"Moderate fit for {job_title}. Candidate meets basic qualifications but lacks key required skills ({', '.join(missing_skills[:3]) if missing_skills else 'specific tools'}). Recommended for initial screening."
    else:
        feedback = f"Low match score. Candidate lacks significant required technical skills ({', '.join(missing_skills[:4])}) and experience depth for this position."

    return {
        'score': total_score,
        'skills_score': skills_score,
        'experience_score': experience_score,
        'education_score': 85 if applicant_exp >= 1 else 70,
        'matching_skills': ', '.join(list(set(matching_skills))),
        'missing_skills': ', '.join(list(set(missing_skills))),
        'summary_feedback': feedback
    }

def generate_interview_questions(job_title, job_dept, candidate_name, candidate_skills, candidate_exp, resume_text=""):
    """Generate dynamic Technical, Behavioral, and HR interview questions based on candidate profile."""
    skills_list = [s.strip() for s in candidate_skills.split(',') if s.strip()] if candidate_skills else ["Software Engineering", "Problem Solving"]
    primary_skill = skills_list[0] if skills_list else "Software Engineering"
    secondary_skill = skills_list[1] if len(skills_list) > 1 else "Database Design"

    questions = [
        # Technical Questions
        {
            'category': 'Technical',
            'question_text': f"Given your experience with {primary_skill}, how would you architect a scalable module for {job_title} at {job_dept}?",
            'sample_answer': f"Candidate should discuss modular architecture, error handling, performance optimization, and best practices in {primary_skill}."
        },
        {
            'category': 'Technical',
            'question_text': f"Can you explain a complex project where you integrated {secondary_skill}? What technical challenges did you encounter and resolve?",
            'sample_answer': f"Candidate should outline project architecture, trade-offs, debugging strategy, and outcome metrics."
        },
        {
            'category': 'Technical',
            'question_text': f"With {candidate_exp} years of experience, how do you handle performance bottlenecks, database query optimizations, and code refactoring?",
            'sample_answer': f"Look for structured profiling techniques, indexing, caching strategies, and code review practices."
        },

        # Behavioral Questions
        {
            'category': 'Behavioral',
            'question_text': f"Describe a situation where a critical feature deadline was approaching and requirements changed. How did you prioritize tasks?",
            'sample_answer': f"Look for STAR method (Situation, Task, Action, Result), effective communication with stakeholders, and adaptability."
        },
        {
            'category': 'Behavioral',
            'question_text': f"Can you share an instance where you disagreed with a technical design proposed by a teammate? How did you reach a consensus?",
            'sample_answer': f"Candidate should demonstrate constructive discussion, data-driven decisions, and collaboration skills."
        },

        # HR & Culture Fit Questions
        {
            'category': 'HR',
            'question_text': f"What specifically attracts you to the {job_title} role within our {job_dept} team, and where do you see your professional growth in the next 2-3 years?",
            'sample_answer': f"Candidate should articulate career goals aligning with department growth and company vision."
        },
        {
            'category': 'HR',
            'question_text': f"How do you ensure maintainable code standards and foster a collaborative environment when working with cross-functional teams?",
            'sample_answer': f"Candidate should emphasize peer reviews, thorough documentation, mentorship, and clear communication."
        }
    ]

    return questions

def generate_offer_letter_content(candidate_name, candidate_email, job_title, annual_ctc, joining_date_str, work_location):
    """Generate structured offer letter text."""
    content = f"""CONFIDENTIAL EMPLOYMENT OFFER LETTER

Date: {joining_date_str}

Dear {candidate_name},

We are thrilled to extend an offer of employment for the position of {job_title} at our organization. Following our recent interview process, we are impressed by your qualifications, skills, and experience.

OFFER DETAILS:
--------------------------------------------------
Position:           {job_title}
Annual Compensation:{annual_ctc}
Target Start Date:  {joining_date_str}
Work Location:      {work_location}
Status:             Full-Time, Permanent
--------------------------------------------------

TERMS & CONDITIONS:
1. Duties & Responsibilities: You will report to the Department Lead and fulfill all duties associated with the role of {job_title}.
2. Confidentiality: You will be required to execute standard company confidentiality and non-disclosure agreements.
3. Probation Period: Standard 90-day introductory evaluation period applies.
4. Benefits: Health insurance, retirement contribution matching, paid time off (PTO), and professional development allowances.

Please signify your acceptance of this offer by signing and returning a copy of this letter within 5 business days.

We look forward to welcoming you to the team!

Warm regards,

HR Management Team
HR Assistant AI Inc.
Contact Email: hr@company.com
"""
    return content

def chatbot_ai_response(user_query, user_name="Applicant", application_status=None, applied_jobs=None):
    """Provide intelligent HR Assistant AI responses to applicant queries."""
    query_lower = user_query.lower()

    if any(k in query_lower for k in ['status', 'my application', 'applied', 'progress']):
        if applied_jobs:
            job_info = []
            for app in applied_jobs:
                job_info.append(f"• **{app['job_title']}**: Status is currently `{app['status']}` (Applied on {app['applied_at']})")
            return f"Hello {user_name}! Here is the current status of your job applications:\n\n" + "\n".join(job_info) + "\n\nOur HR team regularly updates application statuses. If you have questions about specific requirements, let me know!"
        else:
            return f"Hello {user_name}! You haven't submitted any job applications yet. You can browse open positions on the 'Browse Jobs' page and submit your resume!"

    elif any(k in query_lower for k in ['resume', 'cv', 'score', 'improve']):
        return f"To boost your AI Resume Score and stand out to our HR recruiters:\n\n1. **Highlight Relevant Technical Skills**: Make sure key keywords matching the job description (e.g. Python, SQL, React) are explicitly listed in your skills section.\n2. **Quantify Achievements**: Include metrics (e.g., 'Improved database speed by 35%').\n3. **Clear Format**: Upload resumes in standard PDF or DOCX format with clear section headings."

    elif any(k in query_lower for k in ['interview', 'prepare', 'questions', 'tips']):
        return f"Here are key interview preparation tips for candidates:\n\n1. **Technical Domain**: Be ready to discuss real-world architectural design, trade-offs, and system scalability.\n2. **Behavioral STAR Method**: Frame your project experiences using Situation, Task, Action, and Result.\n3. **Company Knowledge**: Review our open positions and company culture before your interview."

    elif any(k in query_lower for k in ['salary', 'pay', 'compensation', 'offer']):
        return "Salary packages are competitive and based on your interview performance, skill match score, and years of experience. Official details will be provided in your Offer Letter upon final selection."

    elif any(k in query_lower for k in ['hello', 'hi', 'hey', 'greetings']):
        return f"Hello {user_name}! 👋 I'm your AI HR Assistant. I can help you check application statuses, give resume optimization tips, provide interview preparation advice, or guide you through available job opportunities. How can I assist you today?"

    else:
        return f"Thank you for your question, {user_name}! As your AI HR Assistant, I'm here to support your career journey with us. You can ask me about your application status, resume scoring criteria, interview preparation tips, or available job roles!"
