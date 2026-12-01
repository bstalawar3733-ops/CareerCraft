"""Resume builder, preview, PDF download, AI wording help and PDF upload analysis."""
import re
from datetime import datetime
from io import BytesIO

from flask import (Blueprint, current_app, flash, jsonify, redirect, render_template, request,
                   send_file, url_for)
from flask_login import current_user

from extensions import db
from models import (JobRequiredSkill, JobRole, Resume, ResumeTemplate, Skill, UploadedResume, User,
                    log_activity)
from services import ai_service
from services.pdf_service import build_pdf
from services.resume_service import (add_text_fields, analyze_resume_text, extract_pdf_text,
                                     parse_resume_form, profile_to_dict, resume_to_dict, save_profile,
                                     save_resume, summary_context)
from services.seed_data import COMMON_SKILLS
from services.skill_analysis import normalize_skill
from utils import clean, student_required

resume_bp = Blueprint("resume", __name__)


def own_resume_or_404(resume_id):
    """Every resume lookup is filtered by the logged-in user, so nobody can open another user's resume."""
    return Resume.query.filter_by(id=resume_id, user_id=current_user.id).first_or_404()


def own_upload_or_404(upload_id):
    return UploadedResume.query.filter_by(id=upload_id, user_id=current_user.id).first_or_404()


def all_templates():
    return ResumeTemplate.query.order_by(ResumeTemplate.id).all()


def skill_vocabulary():
    extra = [r[0] for r in db.session.query(JobRequiredSkill.skill_name).distinct()]
    return list(dict.fromkeys(COMMON_SKILLS + extra))


# ---------------------------------------------------------------- list
@resume_bp.route("/my-resumes")
@student_required
def my_resumes():
    return render_template("my_resumes.html", resumes=current_user.resumes)


# ---------------------------------------------------------------- create / edit
def _email_taken(email):
    return User.query.filter(User.email == email, User.id != current_user.id).first() is not None


def _builder(resume=None):
    if request.method == "POST":
        data, errors = parse_resume_form(request.form)
        update_profile = request.form.get("update_profile") == "1"
        if update_profile and not errors and _email_taken(data["email"]):
            errors.append("Another account already uses this email, so your profile was not updated.")
        if errors:
            for message in errors:
                flash(message, "danger")
            form = add_text_fields({**data, "id": resume.id if resume else None})
            return render_template("resume_builder.html", r=form, templates=all_templates()), 400
        creating = resume is None
        resume = save_resume(current_user, resume, data)
        if update_profile:
            save_profile(current_user, data)
        db.session.flush()
        log_activity(current_user.id, "Resume created" if creating else "Resume updated", resume.title)
        db.session.commit()
        flash("Resume saved." + (" Your profile was updated too." if update_profile else ""), "success")
        return redirect(url_for("resume.preview", resume_id=resume.id))

    if resume is not None and not request.args.get("from_profile"):
        r = resume_to_dict(resume)
    else:
        r = profile_to_dict(current_user)
        r.update(id=resume.id if resume else None, title=resume.title if resume else "",
                 template=resume.template.slug if resume else "classic")
        if not r["summary"] and r["education"]:
            r["summary"] = ai_service.improve_text("summary", "", summary_context(r))[0]
            flash("Your profile has no summary, so a short draft was written from your education and "
                  "skills. Please read and edit it.", "info")
        if resume is not None:
            flash("Loaded the latest details from your profile. Nothing changes until you press Save.", "info")
        elif not r["education"]:
            flash("Your profile is still empty. Fill it in once on the Profile page and it will appear "
                  "here automatically.", "warning")
    return render_template("resume_builder.html", r=r, templates=all_templates())


@resume_bp.route("/resume/new", methods=["GET", "POST"])
@student_required
def new():
    return _builder()


@resume_bp.route("/resume/<int:resume_id>/edit", methods=["GET", "POST"])
@student_required
def edit(resume_id):
    return _builder(own_resume_or_404(resume_id))


@resume_bp.route("/resume/generate", methods=["POST"])
@student_required
def generate():
    """One click: build a complete resume from the saved profile."""
    d = profile_to_dict(current_user)
    problems = []
    if not d["education"]:
        problems.append("add at least one education record")
    if not (d["technical_skills"] or d["projects"]):
        problems.append("add skills or a project")
    if problems:
        flash("Before generating a resume, " + " and ".join(problems) + " on your Profile page.", "warning")
        return redirect(url_for("user.profile"))
    if not d["summary"]:
        d["summary"] = ai_service.improve_text("summary", "", summary_context(d))[0]
    template = ResumeTemplate.query.filter_by(slug=request.form.get("template", "classic")).first() \
        or ResumeTemplate.query.order_by(ResumeTemplate.id).first()
    d.update(title=f"{current_user.full_name} - generated {datetime.now().strftime('%d %b %Y')}",
             template_id=template.id)
    resume = save_resume(current_user, None, d)
    db.session.flush()
    log_activity(current_user.id, "Resume generated", resume.title)
    db.session.commit()
    flash("Resume generated from your profile. Review it, change the template or edit it.", "success")
    return redirect(url_for("resume.preview", resume_id=resume.id))


# ---------------------------------------------------------------- preview / pdf / delete
def _chosen_template(resume):
    slug = request.args.get("template", "")
    if slug and ResumeTemplate.query.filter_by(slug=slug).first():
        return slug
    return resume.template.slug


@resume_bp.route("/resume/<int:resume_id>/preview")
@student_required
def preview(resume_id):
    resume = own_resume_or_404(resume_id)
    return render_template("resume_preview.html", r=resume_to_dict(resume),
                           slug=_chosen_template(resume), templates=all_templates())


@resume_bp.route("/resume/<int:resume_id>/pdf")
@student_required
def pdf(resume_id):
    resume = own_resume_or_404(resume_id)
    data = resume_to_dict(resume)
    pdf_bytes = build_pdf(data, _chosen_template(resume))
    log_activity(current_user.id, "PDF downloaded", resume.title)
    db.session.commit()
    filename = re.sub(r"[^A-Za-z0-9_-]+", "_", data["full_name"]).strip("_") or "resume"
    return send_file(BytesIO(pdf_bytes), mimetype="application/pdf", as_attachment=True,
                     download_name=f"{filename}_Resume.pdf")


@resume_bp.route("/resume/<int:resume_id>/delete", methods=["POST"])
@student_required
def delete(resume_id):
    resume = own_resume_or_404(resume_id)
    title = resume.title
    db.session.delete(resume)
    log_activity(current_user.id, "Resume deleted", title)
    db.session.commit()
    flash(f"Deleted \u201c{title}\u201d.", "success")
    return redirect(url_for("resume.my_resumes"))


# ---------------------------------------------------------------- AI wording help
@resume_bp.route("/resume/ai-improve", methods=["POST"])
@student_required
def ai_improve():
    payload = request.get_json(silent=True) or {}
    section = "summary" if payload.get("section") == "summary" else "bullets"
    text = clean(payload.get("text"), 3000)
    context = payload.get("context") if isinstance(payload.get("context"), dict) else {}
    context = {"degree": clean(context.get("degree"), 150), "institution": clean(context.get("institution"), 150),
               "skills": [clean(s, 60) for s in (context.get("skills") or [])[:10] if isinstance(s, str)],
               "projects": [clean(s, 100) for s in (context.get("projects") or [])[:5] if isinstance(s, str)]}
    if not text and section != "summary":
        return jsonify(error="Write a few words first, then ask for an improvement."), 400
    improved, source = ai_service.improve_text(section, text, context)
    if not improved:
        return jsonify(error="Add some details (education or skills) so there is something to work with."), 400
    return jsonify(improved=improved, source=source)


# ---------------------------------------------------------------- upload + analysis
@resume_bp.route("/resume/upload", methods=["GET", "POST"])
@student_required
def upload():
    if request.method == "POST":
        file = request.files.get("resume_pdf")
        if not file or not file.filename:
            flash("Choose a PDF file to upload.", "danger")
            return redirect(url_for("resume.upload"))
        if not file.filename.lower().endswith(".pdf") or file.mimetype not in ("application/pdf", "application/x-pdf"):
            flash("Only PDF files are accepted.", "danger")
            return redirect(url_for("resume.upload"))
        data = file.read(current_app.config["MAX_PDF_BYTES"] + 1)
        if len(data) > current_app.config["MAX_PDF_BYTES"]:
            flash("That file is too large. The maximum PDF size is 2 MB.", "danger")
            return redirect(url_for("resume.upload"))
        try:
            text = extract_pdf_text(data, current_app.config["MAX_PDF_PAGES"])
        except ValueError as exc:
            flash(str(exc), "danger")
            return redirect(url_for("resume.upload"))

        profile = current_user.profile
        role = profile.selected_job_role if profile else None
        role_skills = [s.skill_name for s in role.required_skills] if role else None
        analysis = analyze_resume_text(text, skill_vocabulary(), role.name if role else None, role_skills)
        filename = re.sub(r"[^A-Za-z0-9._ -]", "_", file.filename)[:200]
        record = UploadedResume(user_id=current_user.id, filename=filename,
                                extracted_text=text[:20000], analysis=analysis, ats_score=analysis["score"])
        db.session.add(record)
        db.session.flush()
        log_activity(current_user.id, "Resume uploaded", f"{filename}: score {analysis['score']}")
        db.session.commit()
        flash("Resume analysed.", "success")
        return redirect(url_for("resume.upload_view", upload_id=record.id))
    return render_template("upload_resume.html", upload=None, uploads=current_user.uploads[:8])


@resume_bp.route("/resume/upload/<int:upload_id>")
@student_required
def upload_view(upload_id):
    record = own_upload_or_404(upload_id)
    return render_template("upload_resume.html", upload=record, uploads=current_user.uploads[:8])


@resume_bp.route("/resume/upload/<int:upload_id>/delete", methods=["POST"])
@student_required
def upload_delete(upload_id):
    record = own_upload_or_404(upload_id)
    db.session.delete(record)
    db.session.commit()
    flash("Analysis deleted.", "success")
    return redirect(url_for("resume.upload"))


@resume_bp.route("/resume/upload/<int:upload_id>/add-skills", methods=["POST"])
@student_required
def upload_add_skills(upload_id):
    record = own_upload_or_404(upload_id)
    existing = {(s.normalized_name, s.category) for s in current_user.skills}
    added = 0
    for name in record.analysis.get("skills_found", []):
        key = normalize_skill(name)
        if (key, "technical") not in existing:
            db.session.add(Skill(user_id=current_user.id, name=name[:100],
                                 normalized_name=key[:100], category="technical"))
            added += 1
    log_activity(current_user.id, "Skills imported", f"{added} skills from uploaded resume")
    db.session.commit()
    flash(f"Added {added} new skill{'s' if added != 1 else ''} to your profile." if added
          else "All detected skills are already in your profile.", "success" if added else "info")
    return redirect(url_for("resume.upload_view", upload_id=record.id))


@resume_bp.route("/resume/upload/<int:upload_id>/ai-review", methods=["POST"])
@student_required
def upload_ai_review(upload_id):
    """Written feedback from the AI. Needs ANTHROPIC_API_KEY."""
    record = own_upload_or_404(upload_id)
    if not ai_service.ai_enabled():
        flash("AI review needs an AI API key, which has not been set up on this website.", "warning")
        return redirect(url_for("resume.upload_view", upload_id=record.id))
    review = ai_service.review_resume(record.extracted_text)
    if not review:
        flash("The AI service did not return a review. Please try again in a moment.", "danger")
        return redirect(url_for("resume.upload_view", upload_id=record.id))
    record.analysis = {**record.analysis, "ai_review": review}
    log_activity(current_user.id, "AI resume review", record.filename)
    db.session.commit()
    flash("AI review added.", "success")
    return redirect(url_for("resume.upload_view", upload_id=record.id))
