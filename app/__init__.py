import os
import time

from flask import Flask
from sqlalchemy.exc import OperationalError

from .models import db


def create_app(config=None):
    """Application factory: builds the Flask app, its config and the database."""
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-secret-change-me"),
        SQLALCHEMY_DATABASE_URI=os.environ.get("DATABASE_URL", "sqlite:///students.db"),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        ADMIN_USERNAME=os.environ.get("ADMIN_USERNAME", "admin"),
        ADMIN_PASSWORD=os.environ.get("ADMIN_PASSWORD", "admin123"),
        APP_VERSION=os.environ.get("APP_VERSION", "1.0.0"),
    )
    if config:
        app.config.update(config)

    db.init_app(app)

    from .routes import bp

    app.register_blueprint(bp)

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
                time.sleep(3)

    return app
