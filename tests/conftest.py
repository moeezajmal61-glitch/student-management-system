import pytest

from app import create_app
from app.models import db


@pytest.fixture
def app():
    app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "SECRET_KEY": "test",
            "ADMIN_USERNAME": "admin",
            "ADMIN_PASSWORD": "secret",
        }
    )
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
