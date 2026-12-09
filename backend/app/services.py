"""Business logic: CGPA, attendance, alerts and dashboard figures.

Routes and the JSON API both call these functions, so a number shown on a page
and the same number returned by the API always come from one calculation.
"""
from collections import Counter, defaultdict
from datetime import date

from flask import current_app, session
from sqlalchemy import func

from .models import ATTENDANCE_STATUSES, GRADE_SCALE, Attendance, Course, Result, Student, db, grade_for

PROGRAMS = [
    "BS Computer Science",
    "BS Software Engineering",
    "BS Information Technology",
    "BS Data Science",
    "BS Artificial Intelligence",
    "BBA",
]

CGPA_BANDS = [
    ("Below 2.0", 0.0, 2.0),
    ("2.0 – 2.49", 2.0, 2.5),
    ("2.5 – 2.99", 2.5, 3.0),
    ("3.0 – 3.49", 3.0, 3.5),
    ("3.5 – 4.0", 3.5, 4.01),
]


def threshold():
    return current_app.config["ATTENDANCE_THRESHOLD"]


# ---------------------------------------------------------------- CGPA
def cgpa_by_student(student_ids=None):
    """{student_id: {"cgpa": 3.12, "credits": 54}} — credit-hour weighted average of grade points."""
    query = db.session.query(Result.student_id, Result.marks, Course.credit_hours).join(
        Course, Course.id == Result.course_id
    )
    if student_ids is not None:
        query = query.filter(Result.student_id.in_(student_ids))
    points, credits = defaultdict(float), defaultdict(int)
    for student_id, marks, credit_hours in query:
        points[student_id] += grade_for(marks)[1] * credit_hours
        credits[student_id] += credit_hours
    return {
        sid: {"cgpa": round(points[sid] / credits[sid], 2), "credits": credits[sid]}
        for sid in credits
        if credits[sid]
    }


def standing(cgpa):
    """Academic standing for a CGPA: (key, label)."""
    if cgpa is None:
        return "none", "No results yet"
    if cgpa >= 3.5:
        return "honours", "Dean's list"
    if cgpa >= 2.0:
        return "good", "Good standing"
    return "probation", "On probation"


def semester_gpas(student):
    """[(semester, gpa, credits)] for each semester the student has results in."""
    rows = (
        db.session.query(Course.semester, Result.marks, Course.credit_hours)
        .join(Result, Result.course_id == Course.id)
        .filter(Result.student_id == student.id)
        .all()
    )
    points, credits = defaultdict(float), defaultdict(int)
    for semester, marks, credit_hours in rows:
        points[semester] += grade_for(marks)[1] * credit_hours
        credits[semester] += credit_hours
    return [(s, round(points[s] / credits[s], 2), credits[s]) for s in sorted(credits)]


# ---------------------------------------------------------------- attendance
def _attendance_summary(counts):
    total = sum(counts.values())
    attended = counts.get("present", 0) + counts.get("late", 0)
    return {
        "present": counts.get("present", 0),
        "late": counts.get("late", 0),
        "absent": counts.get("absent", 0),
        "total": total,
        "attended": attended,
        "pct": round(attended * 100 / total, 1) if total else None,
    }


def attendance_by_student(course_id=None, student_ids=None):
    """{student_id: {present, late, absent, total, attended, pct}}. Late counts as attended."""
    query = db.session.query(Attendance.student_id, Attendance.status, func.count(Attendance.id)).group_by(
        Attendance.student_id, Attendance.status
    )
    if course_id is not None:
        query = query.filter(Attendance.course_id == course_id)
    if student_ids is not None:
        query = query.filter(Attendance.student_id.in_(student_ids))
    counts = defaultdict(Counter)
    for student_id, status, n in query:
        counts[student_id][status] += n
    return {sid: _attendance_summary(c) for sid, c in counts.items()}


def attendance_by_course(student):
    """[(course, summary)] for every course the student has attendance in."""
    rows = (
        db.session.query(Attendance.course_id, Attendance.status, func.count(Attendance.id))
        .filter(Attendance.student_id == student.id)
        .group_by(Attendance.course_id, Attendance.status)
        .all()
    )
    counts = defaultdict(Counter)
    for course_id, status, n in rows:
        counts[course_id][status] += n
    courses = {c.id: c for c in Course.query.filter(Course.id.in_(counts)).all()} if counts else {}
    out = [(courses[cid], _attendance_summary(c)) for cid, c in counts.items() if cid in courses]
    return sorted(out, key=lambda item: item[0].code)


def attendance_state(pct):
    """(key, label) for an attendance percentage."""
    if pct is None:
        return "none", "No classes yet"
    if pct < threshold():
        return "low", "Low attendance"
    if pct < threshold() + 5:
        return "watch", "Close to limit"
    return "ok", "Regular"


def low_attendance(limit=None):
    """Students below the attendance threshold, lowest first: [(student, summary)]."""
    summaries = attendance_by_student()
    low = [(sid, s) for sid, s in summaries.items() if s["pct"] is not None and s["pct"] < threshold()]
    low.sort(key=lambda item: item[1]["pct"])
    if limit:
        low = low[:limit]
    students = {s.id: s for s in Student.query.filter(Student.id.in_([sid for sid, _ in low])).all()} if low else {}
    return [(students[sid], s) for sid, s in low if sid in students]


def alert_count():
    """Number of low-attendance alerts, shown on the bell in the top bar (cached per request)."""
    from flask import g

    if not session.get("admin"):
        return 0
    if "alert_count" not in g:
        g.alert_count = len(low_attendance())
    return g.alert_count


# ---------------------------------------------------------------- rows used by lists and reports
def student_rows(students):
    """Attach CGPA, attendance and status to each student, for tables and the API."""
    ids = [s.id for s in students]
    cg = cgpa_by_student(ids)
    att = attendance_by_student(student_ids=ids)
    rows = []
    for s in students:
        cgpa = cg.get(s.id, {}).get("cgpa")
        summary = att.get(s.id, _attendance_summary(Counter()))
        rows.append(
            {
                "student": s,
                "cgpa": cgpa,
                "credits": cg.get(s.id, {}).get("credits", 0),
                "attendance": summary,
                "standing": standing(cgpa),
                "attendance_state": attendance_state(summary["pct"]),
            }
        )
    return rows


def student_json(row):
    s = row["student"]
    return {
        "id": s.id,
        "roll_no": s.roll_no,
        "name": s.name,
        "email": s.email,
        "phone": s.phone,
        "program": s.program,
        "semester": s.semester,
        "cgpa": row["cgpa"],
        "credits_completed": row["credits"],
        "standing": row["standing"][1],
        "attendance": row["attendance"],
        "attendance_status": row["attendance_state"][1],
    }


# ---------------------------------------------------------------- dashboard
def dashboard_data():
    students = Student.query.all()
    rows = student_rows(students)
    cgpas = [r["cgpa"] for r in rows if r["cgpa"] is not None]

    totals = dict(db.session.query(Attendance.status, func.count(Attendance.id)).group_by(Attendance.status).all())
    overall = _attendance_summary(Counter(totals))

    # Attendance per class day, for the trend chart (last 20 days that had classes).
    per_day = defaultdict(Counter)
    for day, status, n in (
        db.session.query(Attendance.date, Attendance.status, func.count(Attendance.id))
        .group_by(Attendance.date, Attendance.status)
        .all()
    ):
        per_day[day][status] += n
    trend = []
    for day in sorted(per_day)[-20:]:
        s = _attendance_summary(per_day[day])
        trend.append({"date": day.isoformat(), "label": day.strftime("%d %b"), "pct": s["pct"], "classes": s["total"]})

    bands = [
        {"label": label, "count": sum(1 for c in cgpas if lo <= c < hi)} for label, lo, hi in CGPA_BANDS
    ]

    by_program = []
    for program in PROGRAMS:
        prog_rows = [r for r in rows if r["student"].program == program]
        if not prog_rows:
            continue
        prog_cgpa = [r["cgpa"] for r in prog_rows if r["cgpa"] is not None]
        prog_att = [r["attendance"]["pct"] for r in prog_rows if r["attendance"]["pct"] is not None]
        by_program.append(
            {
                "program": program,
                "students": len(prog_rows),
                "avg_cgpa": round(sum(prog_cgpa) / len(prog_cgpa), 2) if prog_cgpa else None,
                "avg_attendance": round(sum(prog_att) / len(prog_att), 1) if prog_att else None,
                "low_attendance": sum(1 for r in prog_rows if r["attendance_state"][0] == "low"),
            }
        )

    grade_counts = Counter(grade_for(m)[0] for (m,) in db.session.query(Result.marks).all())
    grades = [{"grade": letter, "count": grade_counts.get(letter, 0)} for _, letter, _ in GRADE_SCALE]

    ranked = sorted((r for r in rows if r["cgpa"] is not None), key=lambda r: (-r["cgpa"], r["student"].name))
    alerts = sorted(
        (r for r in rows if r["attendance_state"][0] == "low"), key=lambda r: r["attendance"]["pct"]
    )

    return {
        "term": current_app.config["TERM_NAME"],
        "threshold": threshold(),
        "kpis": {
            "students": len(students),
            "programs": len(by_program),
            "courses": Course.query.count(),
            "avg_cgpa": round(sum(cgpas) / len(cgpas), 2) if cgpas else None,
            "avg_attendance": overall["pct"],
            "classes_recorded": overall["total"],
            "low_attendance": len(alerts),
            "deans_list": sum(1 for r in rows if r["standing"][0] == "honours"),
            "probation": sum(1 for r in rows if r["standing"][0] == "probation"),
        },
        "attendance_trend": trend,
        "cgpa_bands": bands,
        "programs": by_program,
        "grades": grades,
        "top_performers": [student_json(r) for r in ranked[:5]],
        "alerts": [student_json(r) for r in alerts],
    }


# ---------------------------------------------------------------- rosters and saving
def attendance_roster(course):
    """Students who attend this course now: same program, same current semester."""
    return (
        Student.query.filter_by(program=course.program, semester=course.semester).order_by(Student.roll_no).all()
    )


def results_roster(course):
    """Students who have taken this course: same program, in its semester or later."""
    return (
        Student.query.filter(Student.program == course.program, Student.semester >= course.semester)
        .order_by(Student.roll_no)
        .all()
    )


def save_attendance(course, day, statuses):
    """Insert or update attendance for one class. statuses: {student_id: status}. Returns rows saved."""
    allowed = {s.id for s in attendance_roster(course)}
    existing = {
        a.student_id: a for a in Attendance.query.filter_by(course_id=course.id, date=day).all()
    }
    saved = 0
    for student_id, status in statuses.items():
        if student_id not in allowed or status not in ATTENDANCE_STATUSES:
            continue
        record = existing.get(student_id)
        if record:
            record.status = status
        else:
            db.session.add(Attendance(student_id=student_id, course_id=course.id, date=day, status=status))
        saved += 1
    db.session.commit()
    return saved


def save_results(course, marks):
    """Insert or update marks for a course. marks: {student_id: float 0-100}. Returns rows saved."""
    allowed = {s.id for s in results_roster(course)}
    existing = {r.student_id: r for r in Result.query.filter_by(course_id=course.id).all()}
    saved = 0
    for student_id, value in marks.items():
        if student_id not in allowed:
            continue
        record = existing.get(student_id)
        if record:
            record.marks = value
        else:
            db.session.add(Result(student_id=student_id, course_id=course.id, marks=value))
        saved += 1
    db.session.commit()
    return saved


def parse_day(value, default=None):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return default
