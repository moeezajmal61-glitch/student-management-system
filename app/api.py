"""REST API (JSON). The dashboard charts and the attendance sheet call these endpoints.

All endpoints need the admin session. Writes also need the X-CSRF-Token header.
"""
from functools import wraps

from flask import Blueprint, jsonify, request, session
from sqlalchemy import or_

from . import services
from .models import ATTENDANCE_STATUSES, Course, Result, Student, db

api = Blueprint("api", __name__, url_prefix="/api/v1")


def api_login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("admin"):
            return jsonify(error="Log in to use the API."), 401
        return view(*args, **kwargs)

    return wrapped


def course_json(c):
    return {
        "id": c.id,
        "code": c.code,
        "title": c.title,
        "credit_hours": c.credit_hours,
        "program": c.program,
        "semester": c.semester,
    }


@api.get("/dashboard")
@api_login_required
def dashboard():
    return jsonify(services.dashboard_data())


@api.get("/students")
@api_login_required
def students():
    query = Student.query
    q = request.args.get("q", "").strip()
    if q:
        like = f"%{q}%"
        query = query.filter(or_(Student.name.ilike(like), Student.roll_no.ilike(like), Student.program.ilike(like)))
    program = request.args.get("program")
    if program:
        query = query.filter(Student.program == program)
    rows = services.student_rows(query.order_by(Student.roll_no).all())
    return jsonify(count=len(rows), students=[services.student_json(r) for r in rows])


@api.get("/students/<int:student_id>")
@api_login_required
def student_detail(student_id):
    student = db.get_or_404(Student, student_id)
    data = services.student_json(services.student_rows([student])[0])
    data["results"] = [
        {
            "course": r.course.code,
            "title": r.course.title,
            "semester": r.course.semester,
            "credit_hours": r.course.credit_hours,
            "marks": r.marks,
            "grade": r.grade,
            "grade_point": r.grade_point,
        }
        for r in Result.query.join(Course).filter(Result.student_id == student.id).order_by(Course.semester, Course.code)
    ]
    data["semester_gpa"] = [
        {"semester": sem, "gpa": gpa, "credits": cr} for sem, gpa, cr in services.semester_gpas(student)
    ]
    data["attendance_by_course"] = [
        {"course": c.code, "title": c.title, **summary} for c, summary in services.attendance_by_course(student)
    ]
    return jsonify(data)


@api.get("/alerts")
@api_login_required
def alerts():
    return jsonify(
        threshold=services.threshold(),
        alerts=[
            {"id": s.id, "roll_no": s.roll_no, "name": s.name, "program": s.program, **summary}
            for s, summary in services.low_attendance()
        ],
    )


@api.get("/courses")
@api_login_required
def courses():
    return jsonify(courses=[course_json(c) for c in Course.query.order_by(Course.program, Course.semester, Course.code)])


@api.post("/attendance")
@api_login_required
def save_attendance():
    """Body: {"course_id": 3, "date": "2026-12-09", "records": [{"student_id": 1, "status": "present"}]}"""
    body = request.get_json(silent=True) or {}
    course = db.session.get(Course, body.get("course_id") or 0)
    if not course:
        return jsonify(error="Unknown course."), 404
    day = services.parse_day(body.get("date"))
    if not day:
        return jsonify(error="Date must be in YYYY-MM-DD format."), 400
    statuses = {}
    for record in body.get("records") or []:
        status = record.get("status")
        if status not in ATTENDANCE_STATUSES:
            return jsonify(error=f"Status must be one of {', '.join(ATTENDANCE_STATUSES)}."), 400
        try:
            statuses[int(record.get("student_id"))] = status
        except (TypeError, ValueError):
            return jsonify(error="Each record needs a numeric student_id."), 400
    saved = services.save_attendance(course, day, statuses)
    summaries = services.attendance_by_student(course_id=course.id)
    return jsonify(
        saved=saved,
        course=course.code,
        date=day.isoformat(),
        summaries={str(k): v for k, v in summaries.items()},
        alerts=services.alert_count(),
    )
