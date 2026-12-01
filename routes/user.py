"""Landing page, student dashboard and profile."""
from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy import text

from extensions import db
from models import ActivityLog, Resume, Skill, SkillGapAnalysis, User, log_activity
from services.resume_service import (parse_profile_form, profile_completeness, profile_to_dict,
                                     add_text_fields, save_profile)
from utils import student_required

user_bp = Blueprint("user", __name__)


@user_bp.route("/")
def index():
    return render_template("index.html")


@user_bp.route("/healthz")
def healthz():
    """Used by hosting services to check that the site and database are up."""
    try:
        db.session.execute(text("SELECT 1"))
        return jsonify(status="ok")
    except Exception:
        return jsonify(status="database unavailable"), 503


@user_bp.route("/dashboard")
@student_required
def dashboard():
    uid = current_user.id
    resume_count = Resume.query.filter_by(user_id=uid).count()
    latest_resume = Resume.query.filter_by(user_id=uid).order_by(Resume.updated_at.desc()).first()
    profile = current_user.profile
    latest = (SkillGapAnalysis.query.filter_by(user_id=uid)
              .order_by(SkillGapAnalysis.created_at.desc()).first())
    history = (SkillGapAnalysis.query.filter_by(user_id=uid)
               .order_by(SkillGapAnalysis.created_at.desc()).limit(8).all())[::-1]
    activity = (ActivityLog.query.filter_by(user_id=uid)
                .order_by(ActivityLog.created_at.desc()).limit(8).all())
    skill_count = Skill.query.filter_by(user_id=uid).count()
    completeness, missing_parts = profile_completeness(current_user)
    chart = None
    if latest:
        chart = {"matched": len(latest.matched_skills), "missing": len(latest.missing_skills),
                 "history_labels": [f"{a.role_name} ({a.created_at.strftime('%d %b')})" for a in history],
                 "history_values": [a.match_percentage for a in history]}
    return render_template("dashboard.html", resume_count=resume_count, latest_resume=latest_resume,
                           selected_role=profile.selected_job_role if profile else None,
                           latest=latest, activity=activity, skill_count=skill_count, chart=chart,
                           completeness=completeness, missing_parts=missing_parts)


@user_bp.route("/profile", methods=["GET", "POST"])
@student_required
def profile():
    if request.method == "POST":
        data, errors = parse_profile_form(request.form)
        if not errors and User.query.filter(User.email == data["email"], User.id != current_user.id).first():
            errors.append("Another account already uses this email.")
        if errors:
            for message in errors:
                flash(message, "danger")
            return render_template("profile.html", r=add_text_fields(data)), 400
        save_profile(current_user, data)
        log_activity(current_user.id, "Profile updated", "")
        db.session.commit()
        flash("Profile saved. It is now available in the resume builder and skill analysis.", "success")
        return redirect(url_for("user.profile"))
    return render_template("profile.html", r=profile_to_dict(current_user))
