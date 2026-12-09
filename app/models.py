from datetime import datetime, timezone

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

# 4.0 grading scale used by most Pakistani universities (HEC model).
# Each row: (minimum marks out of 100, letter grade, grade point).
GRADE_SCALE = [
    (85, "A", 4.00),
    (80, "A-", 3.67),
    (75, "B+", 3.33),
    (71, "B", 3.00),
    (68, "B-", 2.67),
    (64, "C+", 2.33),
    (61, "C", 2.00),
    (58, "C-", 1.67),
    (54, "D+", 1.33),
    (50, "D", 1.00),
    (0, "F", 0.00),
]

ATTENDANCE_STATUSES = ("present", "late", "absent")


def grade_for(marks):
    """Return (letter, grade_point) for marks out of 100."""
    for minimum, letter, point in GRADE_SCALE:
        if marks >= minimum:
            return letter, point
    return "F", 0.0


class Student(db.Model):
    __tablename__ = "students"

    id = db.Column(db.Integer, primary_key=True)
    roll_no = db.Column(db.String(20), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    phone = db.Column(db.String(20))
    program = db.Column(db.String(80), nullable=False)
    semester = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    results = db.relationship("Result", backref="student", cascade="all, delete-orphan", lazy=True)
    attendance = db.relationship("Attendance", backref="student", cascade="all, delete-orphan", lazy=True)

    @property
    def initials(self):
        parts = [p for p in self.name.split() if p]
        return "".join(p[0] for p in parts[:2]).upper() or "?"

    def __repr__(self):
        return f"<Student {self.roll_no} {self.name}>"


class Course(db.Model):
    """A course taught to one program in one semester, e.g. CS-301 Data Structures."""

    __tablename__ = "courses"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False)
    title = db.Column(db.String(120), nullable=False)
    credit_hours = db.Column(db.Integer, nullable=False, default=3)
    program = db.Column(db.String(80), nullable=False)
    semester = db.Column(db.Integer, nullable=False)

    results = db.relationship("Result", backref="course", cascade="all, delete-orphan", lazy=True)
    attendance = db.relationship("Attendance", backref="course", cascade="all, delete-orphan", lazy=True)

    def __repr__(self):
        return f"<Course {self.code}>"


class Result(db.Model):
    """Final marks (out of 100) of one student in one course."""

    __tablename__ = "results"
    __table_args__ = (db.UniqueConstraint("student_id", "course_id", name="uq_result_student_course"),)

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    course_id = db.Column(db.Integer, db.ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)
    marks = db.Column(db.Float, nullable=False)
    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    @property
    def grade(self):
        return grade_for(self.marks)[0]

    @property
    def grade_point(self):
        return grade_for(self.marks)[1]


class Attendance(db.Model):
    """One student's attendance in one class of a course on one date."""

    __tablename__ = "attendance"
    __table_args__ = (
        db.UniqueConstraint("student_id", "course_id", "date", name="uq_attendance_student_course_date"),
    )

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    course_id = db.Column(db.Integer, db.ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)
    date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(10), nullable=False, default="present")
