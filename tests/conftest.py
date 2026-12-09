import pytest

from app import create_app
from app.models import Course, Student, db

TEST_CONFIG = {
    "TESTING": True,
    "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
    "SECRET_KEY": "test",
    "ADMIN_USERNAME": "admin",
    "ADMIN_PASSWORD": "secret",
    "CSRF_ENABLED": False,
}


@pytest.fixture
def app():
    app = create_app(dict(TEST_CONFIG))
    yield app
    with app.app_context():
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def logged_in(client):
    client.post("/login", data={"username": "admin", "password": "secret"})
    return client


def student_form(**overrides):
    data = {
        "roll_no": "BSCS-2023-001",
        "name": "Ali Raza",
        "email": "ali@example.com",
        "phone": "0300-1234567",
        "program": "BS Computer Science",
        "semester": "5",
    }
    data.update(overrides)
    return data


def make_student(roll="BSCS-2023-001", name="Ali Raza", program="BS Computer Science", semester=5):
    s = Student(roll_no=roll, name=name, email=f"{roll.lower()}@example.com", program=program, semester=semester)
    db.session.add(s)
    db.session.commit()
    return s


def make_course(code="CS-501", credits=3, program="BS Computer Science", semester=5, title="Computer Networks"):
    c = Course(code=code, title=title, credit_hours=credits, program=program, semester=semester)
    db.session.add(c)
    db.session.commit()
    return c
