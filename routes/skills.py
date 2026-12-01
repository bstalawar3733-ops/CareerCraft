"""Job role selection, skill gap analysis and learning recommendations."""
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy import or_

from extensions import db
from models import (JobRequiredSkill, JobRole, LearningRecommendation, SkillGapAnalysis,
                    log_activity)
from services.ai_service import build_recommendations
from services.seed_data import COMMON_SKILLS
from services.skill_analysis import (extract_skills_from_text, normalize_skill, parse_skill_list,
                                     run_analysis)
from utils import clean, student_required

skills_bp = Blueprint("skills", __name__)


def own_analysis_or_404(analysis_id):
    return SkillGapAnalysis.query.filter_by(id=analysis_id, user_id=current_user.id).first_or_404()


def visible_roles():
    """Official roles plus the student's own custom roles."""
    return (JobRole.query.filter(or_(JobRole.is_custom.is_(False), JobRole.created_by_id == current_user.id))
            .order_by(JobRole.is_custom, JobRole.name).all())


@skills_bp.route("/job-roles")
@student_required
def job_roles():
    selected = current_user.profile.selected_job_role if current_user.profile else None
    return render_template("job_roles.html", roles=visible_roles(), selected=selected,
                           skill_count=len(current_user.skills))


def _vocabulary():
    extra = [r[0] for r in db.session.query(JobRequiredSkill.skill_name).distinct()]
    return list(dict.fromkeys(COMMON_SKILLS + extra))


@skills_bp.route("/job-roles/select", methods=["POST"])
@student_required
def select_role():
    role = None
    role_id = request.form.get("role_id", "")
    custom_name = clean(request.form.get("custom_name"), 100)
    custom_text = clean(request.form.get("custom_text"), 6000)

    if custom_name or custom_text:
        if len(custom_name) < 2:
            flash("Enter a name for your custom job role.", "danger")
            return redirect(url_for("skills.job_roles"))
        skills = extract_skills_from_text(custom_text, _vocabulary())
        if not skills and "\n" not in custom_text.strip() and len(custom_text) < 1500:
            skills = parse_skill_list(custom_text)   # a plain comma-separated list
        if not skills:
            flash("No skills could be found. Paste the job description, or type the required "
                  "skills separated by commas.", "danger")
            return redirect(url_for("skills.job_roles"))
        role = JobRole.query.filter_by(name=custom_name, created_by_id=current_user.id).first()
        if role:
            role.required_skills = []
            db.session.flush()
        else:
            role = JobRole(name=custom_name, is_custom=True, created_by_id=current_user.id,
                           description="Custom role created by you.")
            db.session.add(role)
            db.session.flush()
        for skill in skills[:40]:
            role.required_skills.append(JobRequiredSkill(skill_name=skill, normalized_name=normalize_skill(skill)))
    elif role_id.isdigit():
        role = JobRole.query.filter(JobRole.id == int(role_id),
                                    or_(JobRole.is_custom.is_(False),
                                        JobRole.created_by_id == current_user.id)).first()
    if role is None:
        flash("Choose a job role or enter a custom one.", "danger")
        return redirect(url_for("skills.job_roles"))
    if not role.required_skills:
        flash("This role has no required skills yet. Please choose another role.", "warning")
        return redirect(url_for("skills.job_roles"))

    current_user.profile.selected_job_role_id = role.id
    log_activity(current_user.id, "Job role selected", role.name)
    analysis = run_analysis(current_user, role)
    db.session.commit()
    if analysis is None:
        flash(f"Role saved: {role.name}. Add your skills in your profile, then run the analysis.", "warning")
        return redirect(url_for("user.profile"))
    flash(f"Skill analysis for {role.name} is ready.", "success")
    return redirect(url_for("skills.analysis_view", analysis_id=analysis.id))


@skills_bp.route("/skill-analysis/run", methods=["POST"])
@student_required
def run():
    role = current_user.profile.selected_job_role if current_user.profile else None
    if role is None:
        flash("Select a job role first.", "warning")
        return redirect(url_for("skills.job_roles"))
    analysis = run_analysis(current_user, role)
    if analysis is None:
        flash("Add your skills in your profile first.", "warning")
        return redirect(url_for("user.profile"))
    db.session.commit()
    flash("Analysis updated with your current skills.", "success")
    return redirect(url_for("skills.analysis_view", analysis_id=analysis.id))


@skills_bp.route("/skill-analysis")
@student_required
def analysis():
    latest = (SkillGapAnalysis.query.filter_by(user_id=current_user.id)
              .order_by(SkillGapAnalysis.created_at.desc()).first())
    if latest:
        return redirect(url_for("skills.analysis_view", analysis_id=latest.id))
    return render_template("skill_analysis.html", analysis=None, history=[])


@skills_bp.route("/skill-analysis/<int:analysis_id>")
@student_required
def analysis_view(analysis_id):
    record = own_analysis_or_404(analysis_id)
    history = (SkillGapAnalysis.query.filter_by(user_id=current_user.id)
               .order_by(SkillGapAnalysis.created_at.desc()).limit(10).all())
    extra = [s.name for s in current_user.skills
             if normalize_skill(s.name) not in {normalize_skill(m) for m in record.matched_skills}]
    return render_template("skill_analysis.html", analysis=record, history=history, extra=extra)


@skills_bp.route("/skill-analysis/<int:analysis_id>/recommendations", methods=["POST"])
@student_required
def generate_recs(analysis_id):
    record = own_analysis_or_404(analysis_id)
    if not record.missing_skills:
        flash("You already match every required skill for this role.", "success")
        return redirect(url_for("skills.analysis_view", analysis_id=record.id))
    existing = [s.name for s in current_user.skills]
    items = build_recommendations(record.role_name, record.missing_skills, existing)
    record.recommendations = [LearningRecommendation(**item) for item in items]
    log_activity(current_user.id, "Recommendations generated", record.role_name)
    db.session.commit()
    flash("Learning recommendations are ready.", "success")
    return redirect(url_for("skills.recommendations_view", analysis_id=record.id))


@skills_bp.route("/recommendations")
@student_required
def recommendations():
    latest = (SkillGapAnalysis.query.filter_by(user_id=current_user.id)
              .order_by(SkillGapAnalysis.created_at.desc()).first())
    if latest is None:
        return render_template("recommendations.html", analysis=None)
    return redirect(url_for("skills.recommendations_view", analysis_id=latest.id))


@skills_bp.route("/recommendations/<int:analysis_id>")
@student_required
def recommendations_view(analysis_id):
    return render_template("recommendations.html", analysis=own_analysis_or_404(analysis_id))
