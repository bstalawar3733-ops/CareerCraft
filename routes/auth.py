"""Registration, login and logout."""
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy.exc import IntegrityError

from extensions import db
from models import User, UserProfile, log_activity, utcnow
from utils import EMAIL_RE, clean, is_safe_next

auth_bp = Blueprint("auth", __name__)


def home_for(user):
    return url_for("admin.dashboard") if user.role == "admin" else url_for("user.dashboard")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(home_for(current_user))
    form = {"full_name": "", "email": ""}
    if request.method == "POST":
        form["full_name"] = clean(request.form.get("full_name"), 100)
        form["email"] = clean(request.form.get("email"), 120).lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        errors = []
        if len(form["full_name"]) < 2:
            errors.append("Enter your full name (at least 2 characters).")
        if not EMAIL_RE.match(form["email"]):
            errors.append("Enter a valid email address.")
        if len(password) < 8 or not any(c.isalpha() for c in password) or not any(c.isdigit() for c in password):
            errors.append("The password must be at least 8 characters and contain a letter and a number.")
        if password != confirm:
            errors.append("The two passwords do not match.")
        if not errors and User.query.filter_by(email=form["email"]).first():
            errors.append("An account with this email already exists. Try logging in.")

        if errors:
            for message in errors:
                flash(message, "danger")
            return render_template("register.html", form=form), 400

        user = User(full_name=form["full_name"], email=form["email"], role="student")
        user.set_password(password)
        user.profile = UserProfile()
        try:
            db.session.add(user)
            db.session.flush()
            log_activity(user.id, "Registered", "New student account")
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("An account with this email already exists. Try logging in.", "danger")
            return render_template("register.html", form=form), 400
        flash("Account created. You can log in now.", "success")
        return redirect(url_for("auth.login"))
    return render_template("register.html", form=form)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(home_for(current_user))
    email = ""
    if request.method == "POST":
        email = clean(request.form.get("email"), 120).lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()
        if not user or not user.check_password(password):
            flash("Incorrect email or password.", "danger")
            return render_template("login.html", email=email), 401
        if not user.is_active:
            flash("This account has been deactivated. Contact the administrator.", "warning")
            return render_template("login.html", email=email), 403
        login_user(user)
        session.permanent = True
        user.last_login_at = utcnow()
        log_activity(user.id, "Logged in", "")
        db.session.commit()
        target = request.args.get("next")
        if user.role != "admin" and is_safe_next(target):
            return redirect(target)
        flash(f"Welcome back, {user.full_name.split()[0]}.", "success")
        return redirect(home_for(user))
    return render_template("login.html", email=email)


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    log_activity(current_user.id, "Logged out", "")
    db.session.commit()
    logout_user()
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))
