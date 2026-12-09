"""Live deployment facts for the Deployment status page.

Everything here is read at request time from inside the running app: the container,
the kernel it shares with the server, the database it is connected to, and the build
that produced the image. Host facts (instance id, type, region, public IP) are passed
in as environment variables by deploy/update.sh, which reads them from the EC2
instance metadata service on the server.
"""
import os
import platform
import socket
import sys
from datetime import datetime, timezone
from urllib.parse import urlparse

from flask import current_app, request
from sqlalchemy import func, text

from .models import Attendance, Course, Result, Student, db

TESTS_MARKER = "/tmp/tests-passed"
REGIONS = {
    "ap-south-1": "Asia Pacific (Mumbai)",
    "us-east-1": "US East (N. Virginia)",
    "eu-west-1": "Europe (Ireland)",
}
GITHUB = "https://github.com/moeezajmal61-glitch/student-management-system"


def _read(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read().strip()
    except OSError:
        return None


def _duration(delta):
    minutes = int(delta.total_seconds() // 60)
    days, minutes = divmod(minutes, 1440)
    hours, minutes = divmod(minutes, 60)
    parts = [f"{days} d" if days else "", f"{hours} h" if hours else "", f"{minutes} min"]
    return " ".join(p for p in parts if p)


def deployment_status():
    cfg = current_app.config
    env = os.environ
    now = datetime.now(timezone.utc)

    # ---- hosting
    region = env.get("CLOUD_REGION", "")
    kernel = platform.release()
    hosting = {
        "provider": "Amazon Web Services (EC2)" if (env.get("INSTANCE_ID") or "aws" in kernel) else "Local computer",
        "instance_id": env.get("INSTANCE_ID") or None,
        "instance_type": env.get("INSTANCE_TYPE") or None,
        "region": f"{REGIONS.get(region, region)} ({region})" if region else None,
        "public_ip": env.get("PUBLIC_IP") or None,
        "address": request.host,
        "kernel": kernel,
    }

    # ---- container
    in_docker = os.path.exists("/.dockerenv")
    started = cfg.get("STARTED_AT", now)
    container = {
        "in_docker": in_docker,
        "container_id": socket.gethostname() if in_docker else None,
        "image": f"{env.get('IMAGE_NAME', 'student-management-system')}:{cfg.get('APP_VERSION', 'latest')}" if in_docker else None,
        "server": "Gunicorn" if "gunicorn" in sys.argv[0] else "Flask development server",
        "python": platform.python_version(),
        "started_at": started,
        "uptime": _duration(now - started),
    }

    # ---- database
    url = urlparse(cfg["SQLALCHEMY_DATABASE_URI"])
    engine = url.scheme.split("+")[0]
    database = {"engine": engine, "host": url.hostname or "local file", "ok": True}
    try:
        if engine == "postgresql":
            database["version"] = db.session.execute(text("SELECT version()")).scalar().split(" on ")[0]
            database["name"] = db.session.execute(text("SELECT current_database()")).scalar()
            database["size"] = db.session.execute(
                text("SELECT pg_size_pretty(pg_database_size(current_database()))")
            ).scalar()
        else:
            database["version"] = "SQLite " + db.session.execute(text("SELECT sqlite_version()")).scalar()
            database["name"] = url.path.lstrip("/") or "in memory"
            database["size"] = None
        database["rows"] = [
            (label, db.session.query(func.count(model.id)).scalar())
            for label, model in [("students", Student), ("courses", Course), ("results", Result), ("attendance", Attendance)]
        ]
    except Exception:  # noqa: BLE001 - shown on the page as a failed check
        db.session.rollback()
        database.update(ok=False, version=None, name=None, size=None, rows=[])

    # ---- build
    tests = _read(TESTS_MARKER)
    commit = env.get("GIT_COMMIT") or None
    build = {
        "commit": commit,
        "commit_url": f"{GITHUB}/commit/{commit}" if commit else None,
        "tests": tests,
        "built_at": datetime.fromtimestamp(os.path.getmtime(TESTS_MARKER), timezone.utc) if tests else None,
    }

    checks = [
        ("Browser", "Your request reached the server", True),
        ("AWS EC2", hosting["public_ip"] or hosting["address"], hosting["provider"].startswith("Amazon")),
        ("Docker", f"container {container['container_id']}" if in_docker else "not in a container", in_docker),
        ("Flask + Gunicorn", container["server"], True),
        ("PostgreSQL", f"service \"{database['host']}\"" if engine == "postgresql" else database["version"] or "", database["ok"] and engine == "postgresql"),
    ]
    return {"hosting": hosting, "container": container, "database": database, "build": build, "checks": checks,
            "checked_at": now, "github": GITHUB}
