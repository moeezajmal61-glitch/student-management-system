from app.models import Student
from tests.conftest import student_form


def test_health_endpoint(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.get_json()["database"] == "ok"


def test_pages_require_login(client):
    for url in ["/dashboard", "/students", "/students/new", "/attendance", "/attendance/report", "/results", "/results/report", "/courses"]:
        res = client.get(url)
        assert res.status_code == 302
        assert "/login" in res.headers["Location"]


def test_login_wrong_password(client):
    res = client.post("/login", data={"username": "admin", "password": "nope"}, follow_redirects=True)
    assert b"Invalid username or password" in res.data


def test_login_and_logout(client):
    res = client.post("/login", data={"username": "admin", "password": "secret"}, follow_redirects=True)
    assert b"Dashboard" in res.data
    client.get("/logout")
    assert client.get("/dashboard").status_code == 302


def test_add_student(logged_in, app):
    res = logged_in.post("/students/new", data=student_form(), follow_redirects=True)
    assert res.status_code == 200
    assert b"Ali Raza" in res.data
    with app.app_context():
        assert Student.query.count() == 1


def test_add_student_validation(logged_in, app):
    res = logged_in.post("/students/new", data=student_form(name="", email="bad", semester="12"))
    assert res.status_code == 400
    assert b"Name is required" in res.data
    assert b"Email address is not valid" in res.data
    assert b"Semester must be between 1 and 8" in res.data
    with app.app_context():
        assert Student.query.count() == 0


def test_duplicate_roll_number_rejected(logged_in, app):
    logged_in.post("/students/new", data=student_form())
    res = logged_in.post("/students/new", data=student_form(email="other@example.com"))
    assert res.status_code == 400
    assert b"already exists" in res.data
    with app.app_context():
        assert Student.query.count() == 1


def test_search_students(logged_in):
    # follow_redirects so the "added" flash messages are consumed before searching
    logged_in.post("/students/new", data=student_form(), follow_redirects=True)
    logged_in.post(
        "/students/new",
        data=student_form(roll_no="BBA-2022-010", name="Sara Khan", email="sara@example.com", program="BBA"),
        follow_redirects=True,
    )
    res = logged_in.get("/students?q=sara")
    assert b"Sara Khan" in res.data
    assert b"Ali Raza" not in res.data


def test_edit_student(logged_in, app):
    logged_in.post("/students/new", data=student_form())
    with app.app_context():
        sid = Student.query.first().id
    res = logged_in.post(f"/students/{sid}/edit", data=student_form(name="Ali Hassan", semester="6"), follow_redirects=True)
    assert b"Ali Hassan" in res.data
    with app.app_context():
        s = Student.query.first()
        assert s.name == "Ali Hassan"
        assert s.semester == 6


def test_delete_student(logged_in, app):
    logged_in.post("/students/new", data=student_form())
    with app.app_context():
        sid = Student.query.first().id
    res = logged_in.post(f"/students/{sid}/delete", follow_redirects=True)
    assert res.status_code == 200
    with app.app_context():
        assert Student.query.count() == 0


def test_dashboard_counts(logged_in):
    logged_in.post("/students/new", data=student_form())
    res = logged_in.get("/dashboard")
    assert res.status_code == 200
    assert b"Total students" in res.data
    assert b"BS Computer Science" in res.data


def test_root_shows_clean_login_page(client):
    res = client.get("/", follow_redirects=True)
    assert b"Admin login" in res.data
    assert b"Please log in first" not in res.data
