"""Loads fictional demo data: students, courses, marks and six weeks of attendance.

    python seed.py          # adds whatever is missing; safe to run more than once
    python seed.py --reset  # deletes ALL data first, then loads the demo set

All names, emails and phone numbers are invented for the demo.
"""
import random
import sys
from datetime import date, timedelta

from app import create_app
from app.models import Attendance, Course, Result, Student, db

STUDENTS = [
    # roll number, name, email, phone, program, semester
    ("BSCS-2023-001", "Ali Raza", "ali.raza@example.com", "0300-1111111", "BS Computer Science", 5),
    ("BSCS-2023-002", "Ayesha Siddiqui", "ayesha.s@example.com", "0301-2222222", "BS Computer Science", 5),
    ("BSCS-2023-003", "Bilal Ahmed", "bilal.ahmed@example.com", "0300-1212121", "BS Computer Science", 5),
    ("BSCS-2023-004", "Hira Shah", "hira.shah@example.com", "0321-3434343", "BS Computer Science", 5),
    ("BSCS-2024-012", "Daniyal Qureshi", "daniyal.q@example.com", "0333-5656565", "BS Computer Science", 3),
    ("BSCS-2024-015", "Maryam Javed", "maryam.javed@example.com", "0345-7878787", "BS Computer Science", 3),
    ("BSSE-2022-014", "Hamza Iqbal", "hamza.iqbal@example.com", "0302-3333333", "BS Software Engineering", 7),
    ("BSSE-2022-021", "Areeba Farooq", "areeba.farooq@example.com", "0312-9090909", "BS Software Engineering", 7),
    ("BSSE-2023-008", "Taha Mirza", "taha.mirza@example.com", "0301-4545454", "BS Software Engineering", 5),
    ("BSSE-2023-019", "Laiba Anwar", "laiba.anwar@example.com", "0322-6767676", "BS Software Engineering", 5),
    ("BSIT-2024-007", "Fatima Noor", "fatima.noor@example.com", "0303-4444444", "BS Information Technology", 3),
    ("BSIT-2024-002", "Saad Hussain", "saad.hussain@example.com", "0304-1313131", "BS Information Technology", 3),
    ("BSIT-2024-018", "Iqra Nadeem", "iqra.nadeem@example.com", "0315-2424242", "BS Information Technology", 3),
    ("BSDS-2024-011", "Usman Tariq", "usman.tariq@example.com", "0304-5555555", "BS Data Science", 3),
    ("BSDS-2024-004", "Ahmed Nawaz", "ahmed.nawaz@example.com", "0336-8989898", "BS Data Science", 3),
    ("BSDS-2024-009", "Mahnoor Ali", "mahnoor.ali@example.com", "0300-9191919", "BS Data Science", 3),
    ("BSAI-2025-003", "Zainab Malik", "zainab.malik@example.com", "0305-6666666", "BS Artificial Intelligence", 1),
    ("BSAI-2024-006", "Rayyan Sheikh", "rayyan.sheikh@example.com", "0311-2323232", "BS Artificial Intelligence", 2),
    ("BSAI-2024-010", "Eman Rashid", "eman.rashid@example.com", "0342-4646464", "BS Artificial Intelligence", 2),
    ("BBA-2022-010", "Sara Khan", "sara.khan@example.com", "0306-7777777", "BBA", 7),
    ("BBA-2022-004", "Omer Khalid", "omer.khalid@example.com", "0307-5858585", "BBA", 7),
    ("BBA-2023-013", "Anaya Butt", "anaya.butt@example.com", "0308-6969696", "BBA", 5),
    ("BBA-2023-017", "Hassan Raza", "hassan.raza@example.com", "0309-7171717", "BBA", 5),
    ("BSIT-2024-021", "Zoya Imran", "zoya.imran@example.com", "0310-8282828", "BS Information Technology", 3),
]

# Fictional ability (typical marks) and attendance habit for a realistic spread.
PROFILE = {
    "BSCS-2023-001": (82, 0.93), "BSCS-2023-002": (90, 0.97), "BSCS-2023-003": (65, 0.66),
    "BSCS-2023-004": (77, 0.90), "BSCS-2024-012": (62, 0.62), "BSCS-2024-015": (86, 0.95),
    "BSSE-2022-014": (74, 0.88), "BSSE-2022-021": (88, 0.96), "BSSE-2023-008": (69, 0.80),
    "BSSE-2023-019": (80, 0.92), "BSIT-2024-007": (84, 0.94), "BSIT-2024-002": (64, 0.80),
    "BSIT-2024-018": (72, 0.86), "BSDS-2024-011": (79, 0.89), "BSDS-2024-004": (68, 0.83),
    "BSDS-2024-009": (91, 0.98), "BSAI-2025-003": (80, 0.92), "BSAI-2024-006": (64, 0.68),
    "BSAI-2024-010": (83, 0.91), "BBA-2022-010": (85, 0.93), "BBA-2022-004": (60, 0.71),
    "BBA-2023-013": (76, 0.87), "BBA-2023-017": (70, 0.85), "BSIT-2024-021": (88, 0.95),
}

CS_CORE = {
    1: [("Programming Fundamentals", 4), ("Calculus and Analytic Geometry", 3), ("Functional English", 3)],
    2: [("Object Oriented Programming", 4), ("Discrete Structures", 3), ("Digital Logic Design", 3)],
    3: [("Data Structures and Algorithms", 4), ("Linear Algebra", 3), ("Computer Organization and Assembly", 3)],
    4: [("Database Systems", 4), ("Operating Systems", 3), ("Probability and Statistics", 3)],
    5: [("Computer Networks", 3), ("Software Engineering", 3), ("Design and Analysis of Algorithms", 3)],
    6: [("Artificial Intelligence", 3), ("Web Engineering", 3), ("Theory of Automata", 3)],
    7: [("Information Security", 3), ("Cloud Computing", 3), ("Final Year Project I", 3)],
}
# The third course of some semesters is specific to the program.
SPECIAL = {
    "BS Software Engineering": {5: "Software Requirements Engineering", 6: "Software Design and Architecture",
                                7: "Software Quality Engineering"},
    "BS Information Technology": {3: "Web Technologies"},
    "BS Data Science": {3: "Introduction to Data Science"},
    "BS Artificial Intelligence": {2: "Introduction to Artificial Intelligence"},
}
BBA_CORE = {
    1: [("Principles of Management", 3), ("Business Mathematics", 3), ("Financial Accounting I", 3)],
    2: [("Microeconomics", 3), ("Business Communication", 3), ("Financial Accounting II", 3)],
    3: [("Principles of Marketing", 3), ("Macroeconomics", 3), ("Business Statistics", 3)],
    4: [("Organizational Behaviour", 3), ("Cost Accounting", 3), ("Business Law", 3)],
    5: [("Financial Management", 3), ("Human Resource Management", 3), ("Marketing Management", 3)],
    6: [("Operations Management", 3), ("Entrepreneurship", 3), ("Corporate Finance", 3)],
    7: [("Strategic Management", 3), ("Business Research Methods", 3), ("Supply Chain Management", 3)],
}
PREFIX = {
    "BS Computer Science": "CS", "BS Software Engineering": "SE", "BS Information Technology": "IT",
    "BS Data Science": "DS", "BS Artificial Intelligence": "AI", "BBA": "BA",
}


def curriculum(program, semester):
    if program == "BBA":
        return BBA_CORE[semester]
    courses = list(CS_CORE[semester])
    special = SPECIAL.get(program, {}).get(semester)
    if special:
        courses[2] = (special, 3)
    return courses


def class_days(course_index, weeks=6, today=None):
    """Each course meets on two fixed weekdays; returns its class dates of the last few weeks."""
    today = today or date.today()
    days_of_week = {course_index % 5, (course_index + 2) % 5}
    start = today - timedelta(weeks=weeks)
    return [start + timedelta(d) for d in range((today - start).days + 1)
            if (start + timedelta(d)).weekday() in days_of_week]


def run(reset=False):
    rng = random.Random(2026)
    if reset:
        for model in (Attendance, Result, Course, Student):
            model.query.delete()
        db.session.commit()

    added = {"students": 0, "courses": 0, "results": 0, "attendance": 0}
    for roll, name, email, phone, program, sem in STUDENTS:
        if not Student.query.filter((Student.roll_no == roll) | (Student.email == email)).first():
            db.session.add(Student(roll_no=roll, name=name, email=email, phone=phone, program=program, semester=sem))
            added["students"] += 1
    db.session.commit()

    # Courses, marks and attendance are generated only for the demo students above,
    # never for records someone added by hand.
    max_sem = {}
    for _, _, _, _, program, sem in STUDENTS:
        max_sem[program] = max(max_sem.get(program, 0), sem)
    for program, top in max_sem.items():
        for sem in range(1, min(top, 7) + 1):
            for i, (title, credits) in enumerate(curriculum(program, sem), start=1):
                code = f"{PREFIX[program]}-{sem}0{i}"
                if not Course.query.filter_by(code=code).first():
                    db.session.add(Course(code=code, title=title, credit_hours=credits, program=program, semester=sem))
                    added["courses"] += 1
    db.session.commit()

    courses = Course.query.order_by(Course.code).all()
    have_result = {(r.student_id, r.course_id) for r in Result.query.all()}
    have_attendance = {cid for (cid,) in db.session.query(Attendance.course_id).distinct()}
    for s in Student.query.filter(Student.roll_no.in_(PROFILE)).order_by(Student.roll_no).all():
        ability, habit = PROFILE[s.roll_no]
        for c in courses:
            if c.program != s.program:
                continue
            if c.semester < s.semester and (s.id, c.id) not in have_result:
                marks = max(40, min(99, round(rng.gauss(ability, 6))))
                db.session.add(Result(student_id=s.id, course_id=c.id, marks=marks))
                added["results"] += 1
            if c.semester == s.semester and c.id not in have_attendance:
                for day in class_days(c.id):
                    roll = rng.random()
                    status = "absent" if roll > habit else ("late" if roll > habit - 0.07 else "present")
                    db.session.add(Attendance(student_id=s.id, course_id=c.id, date=day, status=status))
                    added["attendance"] += 1
    db.session.commit()
    return added


if __name__ == "__main__":
    app = create_app()
    with app.app_context():
        added = run(reset="--reset" in sys.argv)
        print(
            "Demo data loaded: "
            + ", ".join(f"{n} {k}" for k, n in added.items())
            + f" added ({Student.query.count()} students, {Course.query.count()} courses in total)."
        )
