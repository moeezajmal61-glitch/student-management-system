"""Tests for courses, marks, CGPA, attendance, alerts, the REST API and reports."""
from datetime import date, timedelta

from app import create_app
from app.models import Attendance, Course, Result, Student, db, grade_for
from app.services import attendance_by_student, cgpa_by_student, dashboard_data, standing
from tests.conftest import TEST_CONFIG, make_course, make_student


def test_grade_scale():
    assert grade_for(85) == ("A", 4.0)
    assert grade_for(84.5) == ("A-", 3.67)
    assert grade_for(71) == ("B", 3.0)
    assert grade_for(50) == ("D", 1.0)
    assert grade_for(49.9) == ("F", 0.0)


def test_cgpa_is_weighted_by_credit_hours(app):
    with app.app_context():
        s = make_student(semester=6)
        c1 = make_course("CS-101", credits=4, semester=1)
        c2 = make_course("CS-102", credits=3, semester=1)
        db.session.add_all([Result(student_id=s.id, course_id=c1.id, marks=90),   # A, 4.00 x 4
                            Result(student_id=s.id, course_id=c2.id, marks=62)])  # C, 2.00 x 3
        db.session.commit()
        result = cgpa_by_student()[s.id]
        assert result["credits"] == 7
        assert result["cgpa"] == round((4.0 * 4 + 2.0 * 3) / 7, 2)  # 3.14
        assert standing(3.6)[0] == "honours"
        assert standing(1.9)[0] == "probation"


def _add_attendance(student, course, statuses):
    start = date(2026, 11, 2)
    for i, status in enumerate(statuses):
        db.session.add(Attendance(student_id=student.id, course_id=course.id, date=start + timedelta(days=i), status=status))
    db.session.commit()


def test_attendance_percentage_counts_late_as_attended(app):
    with app.app_context():
        s = make_student()
        c = make_course()
        _add_attendance(s, c, ["present", "present", "late", "absent"])
        summary = attendance_by_student()[s.id]
        assert summary["total"] == 4
        assert summary["pct"] == 75.0


def test_low_attendance_alert_on_dashboard_and_api(app, logged_in):
    with app.app_context():
        s = make_student()
        ok = make_student("BSCS-2023-002", "Ayesha Siddiqui")
        c = make_course()
        _add_attendance(s, c, ["present", "absent", "absent", "absent"])  # 25%
        _add_attendance(ok, c, ["present"] * 4)
        data = dashboard_data()
        assert data["kpis"]["low_attendance"] == 1
        assert data["alerts"][0]["name"] == "Ali Raza"
    res = logged_in.get("/dashboard")
    assert b"Low attendance alerts" in res.data
    api = logged_in.get("/api/v1/alerts").get_json()
    assert [a["name"] for a in api["alerts"]] == ["Ali Raza"]
    report = logged_in.get("/attendance/report?only=low")
    assert b"Ali Raza" in report.data and b"Ayesha Siddiqui" not in report.data


def test_mark_attendance_form(app, logged_in):
    with app.app_context():
        s = make_student()
        c = make_course()
        sid, cid = s.id, c.id
    res = logged_in.post(
        "/attendance", data={"course_id": cid, "date": "2026-12-01", f"status_{sid}": "absent"}, follow_redirects=True
    )
    assert b"Attendance saved for 1 students" in res.data
    # Saving again for the same date updates the row instead of adding a second one.
    logged_in.post("/attendance", data={"course_id": cid, "date": "2026-12-01", f"status_{sid}": "late"})
    with app.app_context():
        rows = Attendance.query.all()
        assert len(rows) == 1 and rows[0].status == "late"


def test_api_attendance_json(app, logged_in):
    with app.app_context():
        s = make_student()
        c = make_course()
        sid, cid = s.id, c.id
    body = {"course_id": cid, "date": "2026-12-02", "records": [{"student_id": sid, "status": "present"}]}
    res = logged_in.post("/api/v1/attendance", json=body)
    assert res.status_code == 200
    assert res.get_json()["saved"] == 1
    bad = logged_in.post("/api/v1/attendance", json={**body, "records": [{"student_id": sid, "status": "sleeping"}]})
    assert bad.status_code == 400


def test_api_requires_login(client):
    res = client.get("/api/v1/dashboard")
    assert res.status_code == 401
    assert "error" in res.get_json()


def test_api_dashboard_and_student_detail(app, logged_in):
    with app.app_context():
        s = make_student(semester=6)
        c = make_course("CS-101", semester=1)
        db.session.add(Result(student_id=s.id, course_id=c.id, marks=88))
        db.session.commit()
        sid = s.id
    data = logged_in.get("/api/v1/dashboard").get_json()
    assert data["kpis"]["students"] == 1 and data["kpis"]["avg_cgpa"] == 4.0
    detail = logged_in.get(f"/api/v1/students/{sid}").get_json()
    assert detail["cgpa"] == 4.0 and detail["results"][0]["grade"] == "A"


def test_csrf_blocks_posts_without_token():
    app = create_app({**TEST_CONFIG, "CSRF_ENABLED": True})
    client = app.test_client()
    assert client.post("/login", data={"username": "admin", "password": "secret"}).status_code == 400
    # The token from the login page lets the same request through.
    client.get("/login")
    with client.session_transaction() as sess:
        token = sess["_csrf"]
    res = client.post("/login", data={"username": "admin", "password": "secret", "csrf_token": token})
    assert res.status_code == 302
    assert client.post("/api/v1/attendance", json={}).status_code == 400
    with app.app_context():
        db.drop_all()


def test_enter_results_updates_cgpa(app, logged_in):
    with app.app_context():
        s = make_student(semester=6)
        c = make_course("CS-101", credits=4, semester=1)
        sid, cid = s.id, c.id
    res = logged_in.post("/results", data={"course_id": cid, f"marks_{sid}": "88"}, follow_redirects=True)
    assert b"Marks saved for 1 students" in res.data
    profile = logged_in.get(f"/students/{sid}")
    assert b"4.00" in profile.data and b"CS-101" in profile.data


def test_results_reject_out_of_range_marks(app, logged_in):
    with app.app_context():
        s = make_student(semester=6)
        c = make_course("CS-101", semester=1)
        sid, cid = s.id, c.id
    res = logged_in.post("/results", data={"course_id": cid, f"marks_{sid}": "120"}, follow_redirects=True)
    assert b"Marks must be between 0 and 100" in res.data
    with app.app_context():
        assert Result.query.count() == 0


def test_course_crud_and_duplicate_code(app, logged_in):
    form = {"code": "CS-301", "title": "Data Structures", "credit_hours": "4", "program": "BS Computer Science", "semester": "3"}
    res = logged_in.post("/courses/new", data=form, follow_redirects=True)
    assert b"Course CS-301 added" in res.data
    dup = logged_in.post("/courses/new", data=form)
    assert dup.status_code == 400 and b"already exists" in dup.data
    with app.app_context():
        cid = Course.query.first().id
    logged_in.post(f"/courses/{cid}/delete")
    with app.app_context():
        assert Course.query.count() == 0


def test_delete_student_removes_marks_and_attendance(app, logged_in):
    with app.app_context():
        s = make_student(semester=6)
        c = make_course("CS-501", semester=6)
        db.session.add(Result(student_id=s.id, course_id=c.id, marks=70))
        db.session.add(Attendance(student_id=s.id, course_id=c.id, date=date(2026, 12, 1), status="present"))
        db.session.commit()
        sid = s.id
    logged_in.post(f"/students/{sid}/delete")
    with app.app_context():
        assert Student.query.count() == 0 and Result.query.count() == 0 and Attendance.query.count() == 0


def test_reports_download_as_csv(app, logged_in):
    with app.app_context():
        s = make_student()
        c = make_course()
        _add_attendance(s, c, ["present", "absent"])
    att = logged_in.get("/attendance/report.csv")
    assert att.mimetype == "text/csv"
    assert att.data.decode().splitlines()[0].startswith("Roll number,Name")
    res = logged_in.get("/results/report.csv")
    assert res.mimetype == "text/csv" and b"CGPA" in res.data


def test_seed_loads_demo_data_once(app):
    import seed

    with app.app_context():
        first = seed.run()
        assert first["students"] == 24 and first["courses"] > 0 and first["results"] > 0 and first["attendance"] > 0
        second = seed.run()
        assert sum(second.values()) == 0
        assert dashboard_data()["kpis"]["low_attendance"] >= 1


def test_security_headers_and_404(client):
    res = client.get("/login")
    assert res.headers["X-Frame-Options"] == "DENY"
    assert res.headers["X-Content-Type-Options"] == "nosniff"
    missing = client.get("/no-such-page")
    assert missing.status_code == 404 and b"Page not found" in missing.data


def test_seed_leaves_hand_added_students_alone(app):
    import seed

    with app.app_context():
        own = make_student("70000001", "Hand Added", program="BS Artificial Intelligence", semester=3)
        seed.run()
        assert Result.query.filter_by(student_id=own.id).count() == 0
        assert Attendance.query.filter_by(student_id=own.id).count() == 0


def test_deployment_status_page(app, client, logged_in):
    assert client.application  # same app
    res = logged_in.get("/status")
    assert res.status_code == 200
    assert b"Deployment status" in res.data and b"Request path" in res.data
    assert b"Connected" in res.data  # database check passed


def test_deployment_status_requires_login(app):
    fresh = app.test_client()
    assert fresh.get("/status").status_code == 302
