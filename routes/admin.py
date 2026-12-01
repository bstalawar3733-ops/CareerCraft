"""Admin dashboard, user management and job role management."""
from datetime import timedelta

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy import func

from extensions import db
from models import (ActivityLog, JobRequiredSkill, JobRole, Resume, Skill, SkillGapAnalysis,
                    UploadedResume, User, log_activity, utcnow)
from services.skill_analysis import normalize_skill, parse_skill_list
from utils import admin_required, clean

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


# ---------------------------------------------------------------- dashboard
@admin_bp.route("/")
@admin_required
def dashboard():
    stats = {
        "users": User.query.filter_by(role="student").count(),
        "active_users": User.query.filter_by(role="student", is_active=True).count(),
        "admins": User.query.filter_by(role="admin").count(),
        "resumes": Resume.query.count(),
        "uploads": UploadedResume.query.count(),
        "analyses": SkillGapAnalysis.query.count(),
        "roles": JobRole.query.filter_by(is_custom=False).count(),
        "required_skills": JobRequiredSkill.query.join(JobRole).filter(JobRole.is_custom.is_(False)).count(),
    }
    top_roles = (db.session.query(SkillGapAnalysis.role_name, func.count(SkillGapAnalysis.id))
                 .group_by(SkillGapAnalysis.role_name)
                 .order_by(func.count(SkillGapAnalysis.id).desc()).limit(6).all())
    today = utcnow().date()
    days = [today - timedelta(days=i) for i in range(6, -1, -1)]
    recent_signups = User.query.filter(User.role == "student",
                                       User.created_at >= utcnow() - timedelta(days=7)).all()
    per_day = {d: 0 for d in days}
    for u in recent_signups:
        if u.created_at.date() in per_day:
            per_day[u.created_at.date()] += 1
    recent_users = User.query.filter_by(role="student").order_by(User.created_at.desc()).limit(6).all()
    activity = ActivityLog.query.order_by(ActivityLog.created_at.desc()).limit(10).all()
    charts = {"role_labels": [r[0] for r in top_roles], "role_values": [r[1] for r in top_roles],
              "day_labels": [d.strftime("%d %b") for d in days], "day_values": list(per_day.values())}
    return render_template("admin/dashboard.html", stats=stats, top_roles=top_roles,
                           recent_users=recent_users, activity=activity, charts=charts)


# ---------------------------------------------------------------- users
@admin_bp.route("/users")
@admin_required
def users():
    q = clean(request.args.get("q"), 100)
    query = User.query.filter_by(role="student")
    if q:
        like = f"%{q}%"
        query = query.filter(db.or_(User.full_name.like(like), User.email.like(like)))
    page = request.args.get("page", 1, type=int)
    pagination = query.order_by(User.created_at.desc()).paginate(page=page, per_page=15, error_out=False)
    return render_template("admin/users.html", pagination=pagination, q=q)


@admin_bp.route("/users/<int:user_id>")
@admin_required
def user_detail(user_id):
    user = db.get_or_404(User, user_id)
    resumes = Resume.query.filter_by(user_id=user.id).order_by(Resume.updated_at.desc()).all()
    analyses = SkillGapAnalysis.query.filter_by(user_id=user.id).order_by(SkillGapAnalysis.created_at.desc()).limit(5).all()
    activity = ActivityLog.query.filter_by(user_id=user.id).order_by(ActivityLog.created_at.desc()).limit(10).all()
    return render_template("admin/user_detail.html", u=user, resumes=resumes, analyses=analyses,
                           activity=activity)


@admin_bp.route("/users/<int:user_id>/toggle", methods=["POST"])
@admin_required
def toggle_user(user_id):
    user = db.get_or_404(User, user_id)
    if user.id == current_user.id or user.role == "admin":
        flash("Admin accounts cannot be deactivated here.", "danger")
        return redirect(url_for("admin.user_detail", user_id=user.id))
    user.is_active = not user.is_active
    log_activity(current_user.id, "Account " + ("activated" if user.is_active else "deactivated"), user.email)
    db.session.commit()
    flash(f"{user.full_name}'s account is now {'active' if user.is_active else 'deactivated'}.", "success")
    return redirect(request.referrer or url_for("admin.user_detail", user_id=user.id))


# ---------------------------------------------------------------- job roles
def _official_roles():
    return JobRole.query.filter_by(is_custom=False)


@admin_bp.route("/roles")
@admin_required
def roles():
    roles = _official_roles().order_by(JobRole.name).all()
    usage = dict(db.session.query(SkillGapAnalysis.job_role_id, func.count(SkillGapAnalysis.id))
                 .group_by(SkillGapAnalysis.job_role_id).all())
    return render_template("admin/roles.html", roles=roles, usage=usage)


def _add_skills(role, names):
    existing = {s.normalized_name for s in role.required_skills}
    added = 0
    for name in names:
        key = normalize_skill(name)
        if key and key not in existing:
            role.required_skills.append(JobRequiredSkill(skill_name=name[:100], normalized_name=key[:100]))
            existing.add(key)
            added += 1
    return added


@admin_bp.route("/roles/add", methods=["POST"])
@admin_required
def add_role():
    name = clean(request.form.get("name"), 100)
    description = clean(request.form.get("description"), 500)
    if len(name) < 2:
        flash("Enter a job role name.", "danger")
        return redirect(url_for("admin.roles"))
    if _official_roles().filter(func.lower(JobRole.name) == name.lower()).first():
        flash("A job role with this name already exists.", "danger")
        return redirect(url_for("admin.roles"))
    role = JobRole(name=name, description=description, is_custom=False)
    db.session.add(role)
    _add_skills(role, parse_skill_list(request.form.get("skills", "")))
    log_activity(current_user.id, "Job role added", name)
    db.session.commit()
    flash(f"Added the role {name}.", "success")
    return redirect(url_for("admin.role_edit", role_id=role.id))


@admin_bp.route("/roles/<int:role_id>")
@admin_required
def role_edit(role_id):
    role = _official_roles().filter_by(id=role_id).first_or_404()
    return render_template("admin/role_edit.html", role=role)


@admin_bp.route("/roles/<int:role_id>/update", methods=["POST"])
@admin_required
def update_role(role_id):
    role = _official_roles().filter_by(id=role_id).first_or_404()
    name = clean(request.form.get("name"), 100)
    if len(name) < 2:
        flash("Enter a job role name.", "danger")
        return redirect(url_for("admin.role_edit", role_id=role.id))
    clash = _official_roles().filter(func.lower(JobRole.name) == name.lower(), JobRole.id != role.id).first()
    if clash:
        flash("Another job role already has this name.", "danger")
        return redirect(url_for("admin.role_edit", role_id=role.id))
    role.name = name
    role.description = clean(request.form.get("description"), 500)
    log_activity(current_user.id, "Job role updated", name)
    db.session.commit()
    flash("Job role updated.", "success")
    return redirect(url_for("admin.role_edit", role_id=role.id))


@admin_bp.route("/roles/<int:role_id>/delete", methods=["POST"])
@admin_required
def delete_role(role_id):
    role = _official_roles().filter_by(id=role_id).first_or_404()
    name = role.name
    db.session.delete(role)
    log_activity(current_user.id, "Job role deleted", name)
    db.session.commit()
    flash(f"Deleted the role {name}.", "success")
    return redirect(url_for("admin.roles"))


@admin_bp.route("/roles/<int:role_id>/skills", methods=["POST"])
@admin_required
def add_skills(role_id):
    role = _official_roles().filter_by(id=role_id).first_or_404()
    names = parse_skill_list(request.form.get("skills", ""))
    if not names:
        flash("Enter at least one skill.", "danger")
    else:
        added = _add_skills(role, names)
        log_activity(current_user.id, "Required skills added", f"{role.name}: {added}")
        db.session.commit()
        flash(f"Added {added} skill{'s' if added != 1 else ''}." if added else "Those skills are already listed.",
              "success" if added else "info")
    return redirect(url_for("admin.role_edit", role_id=role.id))


@admin_bp.route("/skills/<int:skill_id>/edit", methods=["POST"])
@admin_required
def edit_skill(skill_id):
    skill = db.get_or_404(JobRequiredSkill, skill_id)
    name = clean(request.form.get("skill_name"), 100)
    key = normalize_skill(name)
    if not key:
        flash("Skill name cannot be empty.", "danger")
    elif JobRequiredSkill.query.filter(JobRequiredSkill.job_role_id == skill.job_role_id,
                                       JobRequiredSkill.normalized_name == key,
                                       JobRequiredSkill.id != skill.id).first():
        flash("That skill is already listed for this role.", "danger")
    else:
        skill.skill_name, skill.normalized_name = name, key
        db.session.commit()
        flash("Skill updated.", "success")
    return redirect(url_for("admin.role_edit", role_id=skill.job_role_id))


@admin_bp.route("/skills/<int:skill_id>/delete", methods=["POST"])
@admin_required
def delete_skill(skill_id):
    skill = db.get_or_404(JobRequiredSkill, skill_id)
    role_id = skill.job_role_id
    db.session.delete(skill)
    db.session.commit()
    flash("Skill removed.", "success")
    return redirect(url_for("admin.role_edit", role_id=role_id))


# ---------------------------------------------------------------- delete student
@admin_bp.route("/users/<int:user_id>/delete", methods=["POST"])
@admin_required
def delete_user(user_id):
    user = db.get_or_404(User, user_id)
    if user.role != "student":
        flash("Admin accounts cannot be deleted here.", "danger")
        return redirect(url_for("admin.users"))
    name, email = user.full_name, user.email
    db.session.delete(user)          # removes the student's profile, resumes, skills, analyses...
    log_activity(current_user.id, "Student account deleted", email)
    db.session.commit()
    flash(f"Deleted {name} and all of their data.", "success")
    return redirect(url_for("admin.users"))


# ---------------------------------------------------------------- analysis records
@admin_bp.route("/analyses")
@admin_required
def analyses():
    page = request.args.get("page", 1, type=int)
    skill = (SkillGapAnalysis.query.join(User, SkillGapAnalysis.user_id == User.id)
             .order_by(SkillGapAnalysis.created_at.desc()).paginate(page=page, per_page=20, error_out=False))
    uploads = (UploadedResume.query.join(User, UploadedResume.user_id == User.id)
               .order_by(UploadedResume.created_at.desc()).limit(20).all())
    return render_template("admin/analyses.html", skill=skill, uploads=uploads)


# ---------------------------------------------------------------- system
@admin_bp.route("/system")
@admin_required
def system():
    from flask import current_app
    from models import (Achievement, Certification, Education, Internship, Language, LearningRecommendation,
                        Project, WorkExperience)
    counts = [("Students", User.query.filter_by(role="student").count()),
              ("Administrators", User.query.filter_by(role="admin").count()),
              ("Resumes", Resume.query.count()), ("Uploaded resume analyses", UploadedResume.query.count()),
              ("Skill analyses", SkillGapAnalysis.query.count()),
              ("Learning recommendations", LearningRecommendation.query.count()),
              ("Skills saved", Skill.query.count()), ("Education records", Education.query.count()),
              ("Projects", Project.query.count()), ("Internships", Internship.query.count()),
              ("Work experience records", WorkExperience.query.count()),
              ("Certifications", Certification.query.count()), ("Achievements", Achievement.query.count()),
              ("Languages", Language.query.count()), ("Activity log entries", ActivityLog.query.count())]
    info = {"ai": bool(current_app.config.get("ANTHROPIC_API_KEY")), "model": current_app.config["AI_MODEL"],
            "database": db.engine.dialect.name, "production": current_app.config["PRODUCTION"],
            "db_host": db.engine.url.host or "-", "db_name": db.engine.url.database}
    return render_template("admin/system.html", counts=counts, info=info)
