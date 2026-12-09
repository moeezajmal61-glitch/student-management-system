import csv
import io
from datetime import date
from functools import wraps

from flask import (
    Blueprint,
    Response,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from sqlalchemy import or_, text
from werkzeug.security import check_password_hash

from . import services
from .models import GRADE_SCALE, Course, Result, Student, db
from .services import PROGRAMS

bp = Blueprint("main", __name__)

PAGE_SIZE = 12


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("admin"):
            flash("Please log in first.", "error")
            return redirect(url_for("main.login", next=request.path))
        return view(*args, **kwargs)

    return wrapped


# ================================================================= validation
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
    if data["program"] and data["program"] not in PROGRAMS:
        errors.append("Choose a program from the list.")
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


def validate_course(form, course_id=None):
    data = {
        "code": form.get("code", "").strip().upper(),
        "title": form.get("title", "").strip(),
        "credit_hours": form.get("credit_hours", "").strip(),
        "program": form.get("program", "").strip(),
        "semester": form.get("semester", "").strip(),
    }
    errors = []
    for field, label in [("code", "Course code"), ("title", "Course title"), ("program", "Program")]:
        if not data[field]:
            errors.append(f"{label} is required.")
    if data["program"] and data["program"] not in PROGRAMS:
        errors.append("Choose a program from the list.")
    for field, label, lo, hi in [("credit_hours", "Credit hours", 1, 4), ("semester", "Semester", 1, 8)]:
        try:
            data[field] = int(data[field])
            if not lo <= data[field] <= hi:
                errors.append(f"{label} must be between {lo} and {hi}.")
        except ValueError:
            errors.append(f"{label} must be a number.")
    if data["code"]:
        clash = Course.query.filter(Course.code == data["code"], Course.id != course_id).first()
        if clash:
            errors.append(f"Course code {data['code']} already exists.")
    return data, errors


def csv_response(filename, header, rows):
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(header)
    writer.writerows(rows)
    return Response(
        buffer.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


# ================================================================= auth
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
        ok_user = username == current_app.config["ADMIN_USERNAME"]
        ok_pass = check_password_hash(current_app.config["ADMIN_PASSWORD_HASH"], password)
        if ok_user and ok_pass:
            session.clear()
            session["admin"] = username
            current_app.logger.info("Admin %s logged in", username)
            next_url = request.args.get("next", "")
            if next_url.startswith("/") and not next_url.startswith("//"):
                return redirect(next_url)
            return redirect(url_for("main.dashboard"))
        current_app.logger.warning("Failed login for %r", username)
        flash("Invalid username or password.", "error")
    return render_template("login.html")


@bp.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("main.login"))


# ================================================================= dashboard
@bp.route("/dashboard")
@login_required
def dashboard():
    data = services.dashboard_data()
    return render_template("dashboard.html", data=data, today=date.today())


# ================================================================= students
@bp.route("/students")
@login_required
def list_students():
    q = request.args.get("q", "").strip()
    program = request.args.get("program", "")
    status = request.args.get("status", "")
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
    if program in PROGRAMS:
        query = query.filter(Student.program == program)
    rows = services.student_rows(query.order_by(Student.roll_no).all())
    if status == "low":
        rows = [r for r in rows if r["attendance_state"][0] == "low"]
    elif status in ("honours", "probation"):
        rows = [r for r in rows if r["standing"][0] == status]

    page = max(request.args.get("page", 1, type=int), 1)
    pages = max((len(rows) + PAGE_SIZE - 1) // PAGE_SIZE, 1)
    page = min(page, pages)
    return render_template(
        "students.html",
        rows=rows[(page - 1) * PAGE_SIZE : page * PAGE_SIZE],
        total=len(rows),
        page=page,
        pages=pages,
        q=q,
        program=program,
        status=status,
        programs=PROGRAMS,
    )


@bp.route("/students/<int:student_id>")
@login_required
def student_profile(student_id):
    student = db.get_or_404(Student, student_id)
    row = services.student_rows([student])[0]
    results = (
        Result.query.join(Course)
        .filter(Result.student_id == student.id)
        .order_by(Course.semester, Course.code)
        .all()
    )
    by_semester = {}
    for r in results:
        by_semester.setdefault(r.course.semester, []).append(r)
    return render_template(
        "student_profile.html",
        s=student,
        row=row,
        by_semester=by_semester,
        semester_gpas={sem: (gpa, cr) for sem, gpa, cr in services.semester_gpas(student)},
        course_attendance=services.attendance_by_course(student),
    )


@bp.route("/students/new", methods=["GET", "POST"])
@login_required
def add_student():
    if request.method == "POST":
        data, errors = validate_student(request.form)
        if errors:
            for e in errors:
                flash(e, "error")
            return render_template("student_form.html", student=data, programs=PROGRAMS, mode="add"), 400
        student = Student(**data)
        db.session.add(student)
        db.session.commit()
        flash(f"Student {data['name']} added.", "success")
        return redirect(url_for("main.student_profile", student_id=student.id))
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
        return redirect(url_for("main.student_profile", student_id=student.id))
    return render_template("student_form.html", student=student, programs=PROGRAMS, mode="edit")


@bp.route("/students/<int:student_id>/delete", methods=["POST"])
@login_required
def delete_student(student_id):
    student = db.get_or_404(Student, student_id)
    db.session.delete(student)
    db.session.commit()
    flash(f"Student {student.name} deleted.", "success")
    return redirect(url_for("main.list_students"))


# ================================================================= courses
@bp.route("/courses")
@login_required
def list_courses():
    program = request.args.get("program", "")
    semester = request.args.get("semester", type=int)
    query = Course.query
    if program in PROGRAMS:
        query = query.filter(Course.program == program)
    if semester:
        query = query.filter(Course.semester == semester)
    courses = query.order_by(Course.program, Course.semester, Course.code).all()
    return render_template(
        "courses.html", courses=courses, programs=PROGRAMS, program=program, semester=semester
    )


@bp.route("/courses/new", methods=["GET", "POST"])
@login_required
def add_course():
    if request.method == "POST":
        data, errors = validate_course(request.form)
        if errors:
            for e in errors:
                flash(e, "error")
            return render_template("course_form.html", course=data, programs=PROGRAMS, mode="add"), 400
        db.session.add(Course(**data))
        db.session.commit()
        flash(f"Course {data['code']} added.", "success")
        return redirect(url_for("main.list_courses"))
    return render_template("course_form.html", course={"credit_hours": 3}, programs=PROGRAMS, mode="add")


@bp.route("/courses/<int:course_id>/edit", methods=["GET", "POST"])
@login_required
def edit_course(course_id):
    course = db.get_or_404(Course, course_id)
    if request.method == "POST":
        data, errors = validate_course(request.form, course_id=course.id)
        if errors:
            for e in errors:
                flash(e, "error")
            data["id"] = course.id
            return render_template("course_form.html", course=data, programs=PROGRAMS, mode="edit"), 400
        for key, value in data.items():
            setattr(course, key, value)
        db.session.commit()
        flash(f"Course {course.code} updated.", "success")
        return redirect(url_for("main.list_courses"))
    return render_template("course_form.html", course=course, programs=PROGRAMS, mode="edit")


@bp.route("/courses/<int:course_id>/delete", methods=["POST"])
@login_required
def delete_course(course_id):
    course = db.get_or_404(Course, course_id)
    db.session.delete(course)
    db.session.commit()
    flash(f"Course {course.code} deleted with its marks and attendance.", "success")
    return redirect(url_for("main.list_courses"))


# ================================================================= attendance
def _courses_for_picker():
    return Course.query.order_by(Course.program, Course.semester, Course.code).all()


@bp.route("/attendance", methods=["GET", "POST"])
@login_required
def mark_attendance():
    course = db.session.get(Course, request.values.get("course_id", type=int) or 0)
    day = services.parse_day(request.values.get("date"), date.today())
    if request.method == "POST" and course:
        statuses = {}
        for key, value in request.form.items():
            if key.startswith("status_"):
                try:
                    statuses[int(key[7:])] = value
                except ValueError:
                    continue
        saved = services.save_attendance(course, day, statuses)
        flash(f"Attendance saved for {saved} students in {course.code} on {day.strftime('%d %b %Y')}.", "success")
        return redirect(url_for("main.mark_attendance", course_id=course.id, date=day.isoformat()))

    roster, current, summaries = [], {}, {}
    if course:
        roster = services.attendance_roster(course)
        current = {a.student_id: a.status for a in course.attendance if a.date == day}
        summaries = services.attendance_by_student(course_id=course.id)
    return render_template(
        "attendance_mark.html",
        courses=_courses_for_picker(),
        course=course,
        day=day,
        roster=roster,
        current=current,
        summaries=summaries,
    )


def _attendance_report_rows():
    program = request.args.get("program", "")
    course = db.session.get(Course, request.args.get("course_id", type=int) or 0)
    only_low = request.args.get("only") == "low"
    query = Student.query
    if course:
        query = query.filter_by(program=course.program, semester=course.semester)
    elif program in PROGRAMS:
        query = query.filter_by(program=program)
    students = query.order_by(Student.roll_no).all()
    summaries = services.attendance_by_student(course_id=course.id if course else None)
    rows = []
    for s in students:
        summary = summaries.get(s.id)
        if not summary:
            continue
        state = services.attendance_state(summary["pct"])
        if only_low and state[0] != "low":
            continue
        rows.append({"student": s, "a": summary, "state": state})
    rows.sort(key=lambda r: r["a"]["pct"])
    return rows, program, course, only_low


@bp.route("/attendance/report")
@login_required
def attendance_report():
    rows, program, course, only_low = _attendance_report_rows()
    return render_template(
        "attendance_report.html",
        rows=rows,
        programs=PROGRAMS,
        courses=_courses_for_picker(),
        program=program,
        course=course,
        only_low=only_low,
        low_total=sum(1 for r in rows if r["state"][0] == "low"),
    )


@bp.route("/attendance/report.csv")
@login_required
def attendance_report_csv():
    rows, *_ = _attendance_report_rows()
    return csv_response(
        "attendance-report.csv",
        ["Roll number", "Name", "Program", "Semester", "Classes", "Present", "Late", "Absent", "Attendance %", "Status"],
        [
            [r["student"].roll_no, r["student"].name, r["student"].program, r["student"].semester,
             r["a"]["total"], r["a"]["present"], r["a"]["late"], r["a"]["absent"], r["a"]["pct"], r["state"][1]]
            for r in rows
        ],
    )


# ================================================================= results
@bp.route("/results", methods=["GET", "POST"])
@login_required
def enter_results():
    course = db.session.get(Course, request.values.get("course_id", type=int) or 0)
    if request.method == "POST" and course:
        marks, errors = {}, []
        for key, value in request.form.items():
            if not key.startswith("marks_") or not value.strip():
                continue
            try:
                student_id, number = int(key[6:]), float(value)
            except ValueError:
                errors.append(f"'{value}' is not a number.")
                continue
            if not 0 <= number <= 100:
                errors.append(f"Marks must be between 0 and 100 (got {value}).")
                continue
            marks[student_id] = number
        if errors:
            for e in errors:
                flash(e, "error")
            return redirect(url_for("main.enter_results", course_id=course.id))
        saved = services.save_results(course, marks)
        flash(f"Marks saved for {saved} students in {course.code}. Grades and CGPA are updated.", "success")
        return redirect(url_for("main.enter_results", course_id=course.id))

    roster, existing = [], {}
    if course:
        roster = services.results_roster(course)
        existing = {r.student_id: r for r in course.results}
    return render_template(
        "results_enter.html",
        courses=_courses_for_picker(),
        course=course,
        roster=roster,
        existing=existing,
        scale=GRADE_SCALE,
    )


def _results_report_rows():
    program = request.args.get("program", "")
    query = Student.query
    if program in PROGRAMS:
        query = query.filter_by(program=program)
    rows = services.student_rows(query.all())
    rows.sort(key=lambda r: (r["cgpa"] is None, -(r["cgpa"] or 0), r["student"].roll_no))
    return rows, program


@bp.route("/results/report")
@login_required
def results_report():
    rows, program = _results_report_rows()
    cgpas = [r["cgpa"] for r in rows if r["cgpa"] is not None]
    return render_template(
        "results_report.html",
        rows=rows,
        programs=PROGRAMS,
        program=program,
        avg_cgpa=round(sum(cgpas) / len(cgpas), 2) if cgpas else None,
        highest=max(cgpas) if cgpas else None,
        deans=sum(1 for r in rows if r["standing"][0] == "honours"),
        probation=sum(1 for r in rows if r["standing"][0] == "probation"),
    )


@bp.route("/results/report.csv")
@login_required
def results_report_csv():
    rows, _ = _results_report_rows()
    return csv_response(
        "results-report.csv",
        ["Rank", "Roll number", "Name", "Program", "Semester", "Credits", "CGPA", "Standing"],
        [
            [i + 1 if r["cgpa"] is not None else "", r["student"].roll_no, r["student"].name, r["student"].program,
             r["student"].semester, r["credits"], r["cgpa"] if r["cgpa"] is not None else "", r["standing"][1]]
            for i, r in enumerate(rows)
        ],
    )


# ================================================================= deployment status
@bp.route("/status")
@login_required
def deployment_status():
    from .status import deployment_status as collect

    return render_template("status.html", s=collect())


# ================================================================= health
@bp.route("/health")
def health():
    """Used by the Docker HEALTHCHECK and the deployment smoke test."""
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
