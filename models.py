"""Database models (one class = one MySQL table)."""
from datetime import datetime, timezone

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from extensions import db


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class TimestampMixin:
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow, nullable=False)


class User(UserMixin, TimestampMixin, db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="student")  # student | admin
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    last_login_at = db.Column(db.DateTime)

    profile = db.relationship("UserProfile", back_populates="user", uselist=False,
                              cascade="all, delete-orphan")
    resumes = db.relationship("Resume", back_populates="user", cascade="all, delete-orphan",
                              order_by="Resume.updated_at.desc()")
    skills = db.relationship("Skill", back_populates="user", cascade="all, delete-orphan",
                             order_by="Skill.id")
    analyses = db.relationship("SkillGapAnalysis", back_populates="user",
                               cascade="all, delete-orphan",
                               order_by="SkillGapAnalysis.created_at.desc()")
    uploads = db.relationship("UploadedResume", back_populates="user",
                              cascade="all, delete-orphan",
                              order_by="UploadedResume.created_at.desc()")
    education = db.relationship("Education", back_populates="user", cascade="all, delete-orphan", order_by="Education.id")
    projects = db.relationship("Project", back_populates="user", cascade="all, delete-orphan", order_by="Project.id")
    internships = db.relationship("Internship", back_populates="user", cascade="all, delete-orphan", order_by="Internship.id")
    experiences = db.relationship("WorkExperience", back_populates="user", cascade="all, delete-orphan", order_by="WorkExperience.id")
    certifications = db.relationship("Certification", back_populates="user", cascade="all, delete-orphan", order_by="Certification.id")
    achievements = db.relationship("Achievement", back_populates="user", cascade="all, delete-orphan", order_by="Achievement.id")
    languages = db.relationship("Language", back_populates="user", cascade="all, delete-orphan", order_by="Language.id")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password, method="pbkdf2:sha256")

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class UserProfile(TimestampMixin, db.Model):
    __tablename__ = "user_profiles"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"),
                        unique=True, nullable=False)
    phone = db.Column(db.String(20))
    location = db.Column(db.String(120))
    linkedin_url = db.Column(db.String(255))
    github_url = db.Column(db.String(255))
    summary = db.Column(db.Text)
    selected_job_role_id = db.Column(db.Integer, db.ForeignKey("job_roles.id", ondelete="SET NULL"))

    user = db.relationship("User", back_populates="profile")
    selected_job_role = db.relationship("JobRole")


class Skill(TimestampMixin, db.Model):
    """A skill the student has (from profile, resume or an uploaded PDF)."""
    __tablename__ = "skills"
    __table_args__ = (db.UniqueConstraint("user_id", "normalized_name", "category",
                                          name="uq_user_skill"),)
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    normalized_name = db.Column(db.String(100), nullable=False)
    category = db.Column(db.String(20), nullable=False, default="technical")  # technical | soft

    user = db.relationship("User", back_populates="skills")


class ResumeTemplate(db.Model):
    __tablename__ = "resume_templates"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(60), nullable=False)
    slug = db.Column(db.String(30), unique=True, nullable=False)
    description = db.Column(db.String(255))


class Resume(TimestampMixin, db.Model):
    """A saved resume: a template choice plus a snapshot of the content (editable per resume)."""
    __tablename__ = "resumes"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"),
                        nullable=False, index=True)
    template_id = db.Column(db.Integer, db.ForeignKey("resume_templates.id"), nullable=False)
    title = db.Column(db.String(120), nullable=False)
    content = db.Column(db.JSON, nullable=False)

    user = db.relationship("User", back_populates="resumes")
    template = db.relationship("ResumeTemplate")


class Education(TimestampMixin, db.Model):
    __tablename__ = "education"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    institution = db.Column(db.String(150), nullable=False)
    degree = db.Column(db.String(150), nullable=False)
    field_of_study = db.Column(db.String(150))
    start_year = db.Column(db.String(10))
    end_year = db.Column(db.String(10))
    grade = db.Column(db.String(30))
    user = db.relationship("User", back_populates="education")


class Project(TimestampMixin, db.Model):
    __tablename__ = "projects"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = db.Column(db.String(150), nullable=False)
    tech_stack = db.Column(db.String(255))
    description = db.Column(db.Text)
    link = db.Column(db.String(255))
    user = db.relationship("User", back_populates="projects")


class Internship(TimestampMixin, db.Model):
    __tablename__ = "internships"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    company = db.Column(db.String(150), nullable=False)
    role = db.Column(db.String(150), nullable=False)
    duration = db.Column(db.String(60))
    description = db.Column(db.Text)
    user = db.relationship("User", back_populates="internships")


class WorkExperience(TimestampMixin, db.Model):
    __tablename__ = "work_experience"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    company = db.Column(db.String(150), nullable=False)
    role = db.Column(db.String(150), nullable=False)
    duration = db.Column(db.String(60))
    description = db.Column(db.Text)
    user = db.relationship("User", back_populates="experiences")


class Certification(TimestampMixin, db.Model):
    __tablename__ = "certifications"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = db.Column(db.String(150), nullable=False)
    issuer = db.Column(db.String(150))
    year = db.Column(db.String(10))
    user = db.relationship("User", back_populates="certifications")


class Achievement(TimestampMixin, db.Model):
    __tablename__ = "achievements"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    text = db.Column(db.String(300), nullable=False)
    user = db.relationship("User", back_populates="achievements")


class Language(TimestampMixin, db.Model):
    __tablename__ = "languages"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = db.Column(db.String(60), nullable=False)
    user = db.relationship("User", back_populates="languages")


class UploadedResume(db.Model):
    """Result of analysing an uploaded PDF. Only the extracted text is stored."""
    __tablename__ = "uploaded_resumes"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"),
                        nullable=False, index=True)
    filename = db.Column(db.String(200), nullable=False)
    extracted_text = db.Column(db.Text, nullable=False)
    analysis = db.Column(db.JSON, nullable=False)
    ats_score = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    user = db.relationship("User", back_populates="uploads")


class JobRole(TimestampMixin, db.Model):
    __tablename__ = "job_roles"
    __table_args__ = (db.UniqueConstraint("name", "created_by_id", name="uq_role_name_owner"),)
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.String(500))
    is_custom = db.Column(db.Boolean, nullable=False, default=False)  # True = created by a student
    created_by_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"))

    required_skills = db.relationship("JobRequiredSkill", back_populates="role",
                                      cascade="all, delete-orphan",
                                      order_by="JobRequiredSkill.skill_name")


class JobRequiredSkill(TimestampMixin, db.Model):
    __tablename__ = "job_required_skills"
    __table_args__ = (db.UniqueConstraint("job_role_id", "normalized_name", name="uq_role_skill"),)
    id = db.Column(db.Integer, primary_key=True)
    job_role_id = db.Column(db.Integer, db.ForeignKey("job_roles.id", ondelete="CASCADE"),
                            nullable=False)
    skill_name = db.Column(db.String(100), nullable=False)
    normalized_name = db.Column(db.String(100), nullable=False)
    role = db.relationship("JobRole", back_populates="required_skills")


class SkillGapAnalysis(db.Model):
    __tablename__ = "skill_gap_analyses"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"),
                        nullable=False, index=True)
    job_role_id = db.Column(db.Integer, db.ForeignKey("job_roles.id", ondelete="SET NULL"))
    role_name = db.Column(db.String(100), nullable=False)   # kept even if the role is deleted
    match_percentage = db.Column(db.Float, nullable=False, default=0)
    total_required = db.Column(db.Integer, nullable=False, default=0)
    matched_skills = db.Column(db.JSON, nullable=False)
    missing_skills = db.Column(db.JSON, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    user = db.relationship("User", back_populates="analyses")
    recommendations = db.relationship("LearningRecommendation", back_populates="analysis",
                                      cascade="all, delete-orphan",
                                      order_by="LearningRecommendation.id")


class LearningRecommendation(db.Model):
    __tablename__ = "learning_recommendations"
    id = db.Column(db.Integer, primary_key=True)
    analysis_id = db.Column(db.Integer, db.ForeignKey("skill_gap_analyses.id", ondelete="CASCADE"),
                            nullable=False, index=True)
    skill_name = db.Column(db.String(100), nullable=False)
    why_important = db.Column(db.Text, nullable=False)
    what_to_learn = db.Column(db.Text, nullable=False)
    project_idea = db.Column(db.Text, nullable=False)
    resources = db.Column(db.JSON, nullable=False)           # [{"title": ..., "url": ...}]
    source = db.Column(db.String(20), nullable=False, default="rule-based")  # ai | rule-based
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    analysis = db.relationship("SkillGapAnalysis", back_populates="recommendations")


class ActivityLog(db.Model):
    __tablename__ = "activity_logs"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), index=True)
    action = db.Column(db.String(60), nullable=False)
    details = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    user = db.relationship("User")


def log_activity(user_id, action, details=""):
    """Add an activity row. The caller commits the session."""
    db.session.add(ActivityLog(user_id=user_id, action=action, details=(details or "")[:255]))
