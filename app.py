"""CareerCraft - application entry point.

Run the website:      python app.py
Create the tables:    flask init-db
Create an admin:      flask create-admin
"""
import os
from datetime import datetime

import click
from flask import Flask, flash, redirect, render_template, request, url_for
from flask_login import current_user

from config import Config
from extensions import csrf, db, login_manager
from models import JobRequiredSkill, JobRole, ResumeTemplate, User, UserProfile, log_activity
from services.resume_service import bullets
from services.seed_data import RESUME_TEMPLATES, ROLE_DESCRIPTIONS, ROLE_SKILLS
from services.skill_analysis import normalize_skill
from utils import EMAIL_RE


def seed_database():
    """Insert the resume templates and starter job roles (safe to run many times)."""
    for slug, name, description in RESUME_TEMPLATES:
        if not ResumeTemplate.query.filter_by(slug=slug).first():
            db.session.add(ResumeTemplate(slug=slug, name=name, description=description))
    for role_name, skills in ROLE_SKILLS.items():
        if JobRole.query.filter_by(name=role_name, is_custom=False).first():
            continue
        role = JobRole(name=role_name, description=ROLE_DESCRIPTIONS.get(role_name), is_custom=False)
        db.session.add(role)
        db.session.flush()
        for skill in skills:
            db.session.add(JobRequiredSkill(job_role_id=role.id, skill_name=skill,
                                            normalized_name=normalize_skill(skill)))
    db.session.commit()


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    print("CareerCraft DATABASE_URL present:", bool(os.getenv("DATABASE_URL")))
    print("CareerCraft DB target:", app.config["SQLALCHEMY_DATABASE_URI"].rsplit("@", 1)[-1])
    if not app.config["SECRET_KEY"]:
        raise RuntimeError("SECRET_KEY is missing. Copy .env.example to .env and set SECRET_KEY "
                           "(see README, step 5).")

    if app.config["PRODUCTION"]:
        from werkzeug.middleware.proxy_fix import ProxyFix
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    from routes.admin import admin_bp
    from routes.auth import auth_bp
    from routes.resume import resume_bp
    from routes.skills import skills_bp
    from routes.user import user_bp
    for blueprint in (auth_bp, user_bp, resume_bp, skills_bp, admin_bp):
        app.register_blueprint(blueprint)

    @login_manager.user_loader
    def load_user(user_id):
        user = db.session.get(User, int(user_id))
        # A deactivated account is logged out on its very next request.
        return user if user and user.is_active else None

    @app.template_filter("bullets")
    def bullets_filter(text):
        return bullets(text)

    @app.template_filter("dt")
    def format_datetime(value, fmt="%d %b %Y"):
        return value.strftime(fmt) if value else "-"

    @app.context_processor
    def inject_globals():
        from services.ai_service import ai_enabled
        return {"app_name": "CareerCraft", "ai_enabled": ai_enabled(),
                "contact_email": app.config["CONTACT_EMAIL"], "year": datetime.now().year}

    @app.after_request
    def security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        if request.endpoint and request.endpoint != "static" and current_user.is_authenticated:
            response.headers["Cache-Control"] = "no-store"  # private pages are not cached
        return response

    @app.errorhandler(403)
    def forbidden(error):
        return render_template("error.html", code=403, title="Access denied",
                               message="You do not have permission to open this page."), 403

    @app.errorhandler(404)
    def not_found(error):
        return render_template("error.html", code=404, title="Page not found",
                               message="The page you are looking for does not exist, "
                                       "or it does not belong to your account."), 404

    @app.errorhandler(413)
    def too_large(error):
        flash("That file is too large. The maximum PDF size is 2 MB.", "danger")
        return redirect(url_for("resume.upload"))

    @app.errorhandler(500)
    def server_error(error):
        db.session.rollback()
        return render_template("error.html", code=500, title="Something went wrong",
                               message="An unexpected error occurred. Please try again."), 500

    register_cli(app)
    return app


def register_cli(app):
    @app.cli.command("init-db")
    def init_db():
        """Create all tables and insert starter data."""
        db.create_all()
        seed_database()
        click.echo("Database tables created and starter data added.")

    @app.cli.command("create-admin")
    def create_admin():
        """Create the first admin account (asks for the details)."""
        name = os.getenv("ADMIN_NAME") or click.prompt("Admin full name")
        email = (os.getenv("ADMIN_EMAIL") or click.prompt("Admin email")).strip().lower()
        password = os.getenv("ADMIN_PASSWORD") or click.prompt(
            "Admin password (min 8 characters)", hide_input=True, confirmation_prompt=True)
        if len(name.strip()) < 2 or not EMAIL_RE.match(email):
            raise click.ClickException("Please enter a valid name and email address.")
        if len(password) < 8:
            raise click.ClickException("The password must be at least 8 characters long.")
        if User.query.filter_by(email=email).first():
            raise click.ClickException("An account with this email already exists.")
        admin = User(full_name=name.strip(), email=email, role="admin")
        admin.set_password(password)
        admin.profile = UserProfile()
        db.session.add(admin)
        db.session.flush()
        log_activity(admin.id, "Admin created", "Created from the command line")
        db.session.commit()
        click.echo(f"Admin account created for {email}.")


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=os.getenv("FLASK_DEBUG", "0") == "1" and not Config.PRODUCTION)
