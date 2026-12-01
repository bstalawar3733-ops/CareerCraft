"""Small helpers: access-control decorators and input checks."""
import re
from functools import wraps
from urllib.parse import urlparse

from flask import abort, redirect, url_for
from flask_login import current_user

from extensions import login_manager

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^[0-9+\-\s()]{7,20}$")


def admin_required(view):
    """Only logged-in admins may open the page. Everyone else gets 403/login."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated:
            return login_manager.unauthorized()
        if current_user.role != "admin":
            abort(403)
        return view(*args, **kwargs)
    return wrapped


def student_required(view):
    """Only logged-in students may open the page (admins go to the admin area)."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated:
            return login_manager.unauthorized()
        if current_user.role == "admin":
            return redirect(url_for("admin.dashboard"))
        return view(*args, **kwargs)
    return wrapped


def clean(value, max_len=255):
    """Trim whitespace and limit length."""
    return (value or "").strip()[:max_len]


def normalize_url(value, domain=None):
    """Return a safe https URL or '' (optionally requiring a domain such as github.com)."""
    value = clean(value, 255)
    if not value:
        return ""
    if not re.match(r"^https?://", value, re.I):
        value = "https://" + value
    parsed = urlparse(value)
    if not parsed.netloc or "." not in parsed.netloc:
        return None
    if domain and domain not in parsed.netloc.lower():
        return None
    return value


def is_safe_next(target):
    """Only allow redirects to paths inside this website."""
    if not target:
        return False
    parsed = urlparse(target)
    return not parsed.netloc and not parsed.scheme and target.startswith("/") and not target.startswith("//")
