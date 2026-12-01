"""Entry point for production servers (gunicorn, PythonAnywhere, ...)."""
from app import app as application  # noqa: F401
app = application
