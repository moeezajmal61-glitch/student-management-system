import hmac
from functools import wraps

from flask import (
    Blueprint,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from sqlalchemy import func, or_, text

from .models import Student, db

bp = Blueprint("main", __name__)

PROGRAMS = [
    "BS Computer Science",
    "BS Software Engineering",
    "BS Information Technology",
    "BS Data Science",
    "BS Artificial Intelligence",
    "BBA",
]


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("admin"):
            flash("Please log in first.", "error")
            return redirect(url_for("main.login", next=request.path))
        return view(*args, **kwargs)

    return wrapped


def validate_student(form, student_id=None):
    """Return (data, errors). data holds cleaned values ready to save."""
    data = {
        "roll_no": form.get("roll_no", "").strip().upper(),
        "name": form.get("name", "").strip(),
        "email": form.get("email", "").strip().lower(),
        "phone": form.get("phone", "").strip(),
        "program": form.get("program", "").strip(),
        "semester": form.get("semester", "").strip(),
    }
    errors = []

    for field, label in [
        ("roll_no", "Roll number"),
        ("name", "Name"),
        ("email", "Email"),
        ("program", "Program"),
        ("semester", "Semester"),
    ]:
        if not data[field]:
            errors.append(f"{label} is required.")

    if data["email"] and ("@" not in data["email"] or "." not in data["email"].split("@")[-1]):
        errors.append("Email address is not valid.")

    if data["semester"]:
        try:
            data["semester"] = int(data["semester"])
            if not 1 <= data["semester"] <= 8:
                errors.append("Semester must be between 1 and 8.")
        except ValueError:
            errors.append("Semester must be a number.")

    if data["roll_no"]:
        clash = Student.query.filter(Student.roll_no == data["roll_no"], Student.id != student_id).first()
        if clash:
            errors.append(f"Roll number {data['roll_no']} already exists.")
    if data["email"]:
        clash = Student.query.filter(Student.email == data["email"], Student.id != student_id).first()
        if clash:
            errors.append(f"Email {data['email']} is already registered.")

    return data, errors


@bp.route("/")
def index():
    # Visiting the bare address should show a clean login page, not a "please log in" error.
    if not session.get("admin"):
        return redirect(url_for("main.login"))
    return redirect(url_for("main.dashboard"))


@bp.route("/login", methods=["GET", "POST"])
def login():
    if session.get("admin"):
        return redirect(url_for("main.dashboard"))
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        ok_user = hmac.compare_digest(username, current_app.config["ADMIN_USERNAME"])
        ok_pass = hmac.compare_digest(password, current_app.config["ADMIN_PASSWORD"])
        if ok_user and ok_pass:
            session.clear()
            session["admin"] = username
            flash("Welcome back!", "success")
            next_url = request.args.get("next", "")
            if next_url.startswith("/") and not next_url.startswith("//"):
                return redirect(next_url)
            return redirect(url_for("main.dashboard"))
        flash("Invalid username or password.", "error")
    return render_template("login.html")


@bp.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("main.login"))


@bp.route("/dashboard")
@login_required
def dashboard():
    total = Student.query.count()
    by_program = (
        db.session.query(Student.program, func.count(Student.id))
        .group_by(Student.program)
        .order_by(func.count(Student.id).desc())
        .all()
    )
    recent = Student.query.order_by(Student.created_at.desc(), Student.id.desc()).limit(5).all()
    return render_template(
        "dashboard.html",
        total=total,
        by_program=by_program,
        program_count=len(by_program),
        recent=recent,
    )


@bp.route("/students")
@login_required
def list_students():
    q = request.args.get("q", "").strip()
    query = Student.query
    if q:
        like = f"%{q}%"
        query = query.filter(
            or_(
                Student.name.ilike(like),
                Student.roll_no.ilike(like),
                Student.email.ilike(like),
                Student.program.ilike(like),
            )
        )
    students = query.order_by(Student.roll_no).all()
    return render_template("students.html", students=students, q=q)


@bp.route("/students/new", methods=["GET", "POST"])
@login_required
def add_student():
    if request.method == "POST":
        data, errors = validate_student(request.form)
        if errors:
            for e in errors:
                flash(e, "error")
            return render_template("student_form.html", student=data, programs=PROGRAMS, mode="add"), 400
        db.session.add(Student(**data))
        db.session.commit()
        flash(f"Student {data['name']} added.", "success")
        return redirect(url_for("main.list_students"))
    return render_template("student_form.html", student={}, programs=PROGRAMS, mode="add")


@bp.route("/students/<int:student_id>/edit", methods=["GET", "POST"])
@login_required
def edit_student(student_id):
    student = db.get_or_404(Student, student_id)
    if request.method == "POST":
        data, errors = validate_student(request.form, student_id=student.id)
        if errors:
            for e in errors:
                flash(e, "error")
            data["id"] = student.id
            return render_template("student_form.html", student=data, programs=PROGRAMS, mode="edit"), 400
        for key, value in data.items():
            setattr(student, key, value)
        db.session.commit()
        flash(f"Student {student.name} updated.", "success")
        return redirect(url_for("main.list_students"))
    return render_template("student_form.html", student=student, programs=PROGRAMS, mode="edit")


@bp.route("/students/<int:student_id>/delete", methods=["POST"])
@login_required
def delete_student(student_id):
    student = db.get_or_404(Student, student_id)
    db.session.delete(student)
    db.session.commit()
    flash(f"Student {student.name} deleted.", "success")
    return redirect(url_for("main.list_students"))


@bp.route("/health")
def health():
    """Used by Docker HEALTHCHECK and the Jenkins smoke test."""
    try:
        db.session.execute(text("SELECT 1"))
        db_status = "ok"
    except Exception:  # noqa: BLE001 - report any DB failure as unhealthy
        db_status = "error"
    status = 200 if db_status == "ok" else 503
    return (
        jsonify(
            status="ok" if status == 200 else "degraded",
            database=db_status,
            version=current_app.config["APP_VERSION"],
        ),
        status,
    )
