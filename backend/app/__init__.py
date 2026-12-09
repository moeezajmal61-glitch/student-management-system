import hmac
import logging
import os
import secrets
import time
from datetime import datetime, timezone

from flask import Flask, abort, jsonify, render_template, request, session
from sqlalchemy.exc import OperationalError
from werkzeug.security import generate_password_hash

from .models import db

# The frontend (HTML templates, CSS, JavaScript) lives in its own top-level folder:
#   backend/app/__init__.py  ->  ../../frontend
FRONTEND_DIR = os.environ.get(
    "FRONTEND_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "frontend")
)


def create_app(config=None):
    """Application factory: builds the Flask app, its config and the database."""
    frontend = os.path.normpath(FRONTEND_DIR)
    app = Flask(
        __name__,
        template_folder=os.path.join(frontend, "templates"),
        static_folder=os.path.join(frontend, "static"),
    )
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-secret-change-me"),
        SQLALCHEMY_DATABASE_URI=os.environ.get("DATABASE_URL", "sqlite:///students.db"),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        ADMIN_USERNAME=os.environ.get("ADMIN_USERNAME", "admin"),
        ADMIN_PASSWORD=os.environ.get("ADMIN_PASSWORD", "admin123"),
        APP_VERSION=os.environ.get("APP_VERSION", "2.0.0"),
        # Universities in Pakistan usually require 75% attendance to sit the final exam.
        ATTENDANCE_THRESHOLD=float(os.environ.get("ATTENDANCE_THRESHOLD", "75")),
        TERM_NAME=os.environ.get("TERM_NAME", "Fall 2026"),
        CSRF_ENABLED=True,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )
    if config:
        app.config.update(config)
    app.config["STARTED_AT"] = datetime.now(timezone.utc)

    # Only a hash of the admin password is kept in memory for the login check.
    app.config["ADMIN_PASSWORD_HASH"] = generate_password_hash(app.config.pop("ADMIN_PASSWORD"))

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    db.init_app(app)

    from . import filters
    from .api import api
    from .routes import bp

    filters.register(app)
    app.register_blueprint(bp)
    app.register_blueprint(api)

    _register_security(app)
    _register_errors(app)

    # The database container can take a few seconds to accept connections,
    # so retry table creation instead of crashing on the first attempt.
    with app.app_context():
        for attempt in range(10):
            try:
                db.create_all()
                break
            except OperationalError:
                if attempt == 9:
                    raise
                app.logger.warning("Database not ready, retrying in 3 seconds")
                time.sleep(3)

    return app


def _register_security(app):
    def csrf_token():
        if "_csrf" not in session:
            session["_csrf"] = secrets.token_urlsafe(32)
        return session["_csrf"]

    app.jinja_env.globals["csrf_token"] = csrf_token

    @app.before_request
    def csrf_protect():
        # Every form post and API write must carry the token stored in the user's session.
        if request.method != "POST" or not app.config.get("CSRF_ENABLED", True):
            return None
        expected = session.get("_csrf")
        sent = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")
        if expected and sent and hmac.compare_digest(expected, sent):
            return None
        if request.path.startswith("/api/"):
            return jsonify(error="Missing or invalid CSRF token."), 400
        abort(400, description="Your session expired. Reload the page and try again.")

    @app.after_request
    def security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        return response


def _register_errors(app):
    def page(code, title, message):
        if request.path.startswith("/api/"):
            return jsonify(error=message), code
        return render_template("error.html", code=code, title=title, message=message), code

    @app.errorhandler(400)
    def bad_request(err):
        return page(400, "Request not accepted", getattr(err, "description", None) or "Check the form and try again.")

    @app.errorhandler(404)
    def not_found(err):
        return page(404, "Page not found", "The page or record you asked for does not exist.")

    @app.errorhandler(500)
    def server_error(err):
        db.session.rollback()
        return page(500, "Something went wrong", "The server hit an error. Try again in a moment.")
