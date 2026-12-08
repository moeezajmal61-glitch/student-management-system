"""Adds sample (fictional) students for the demo. Safe to run more than once."""
from app import create_app
from app.models import Student, db

SAMPLE = [
    ("BSCS-2023-001", "Ali Raza", "ali.raza@example.com", "0300-1111111", "BS Computer Science", 5),
    ("BSCS-2023-002", "Ayesha Siddiqui", "ayesha.s@example.com", "0301-2222222", "BS Computer Science", 5),
    ("BSSE-2022-014", "Hamza Iqbal", "hamza.iqbal@example.com", "0302-3333333", "BS Software Engineering", 7),
    ("BSIT-2024-007", "Fatima Noor", "fatima.noor@example.com", "0303-4444444", "BS Information Technology", 3),
    ("BSDS-2024-011", "Usman Tariq", "usman.tariq@example.com", "0304-5555555", "BS Data Science", 3),
    ("BSAI-2025-003", "Zainab Malik", "zainab.malik@example.com", "0305-6666666", "BS Artificial Intelligence", 1),
    ("BBA-2022-010", "Sara Khan", "sara.khan@example.com", "0306-7777777", "BBA", 7),
]

app = create_app()
with app.app_context():
    added = 0
    for roll, name, email, phone, program, sem in SAMPLE:
        if not Student.query.filter_by(roll_no=roll).first():
            db.session.add(Student(roll_no=roll, name=name, email=email, phone=phone, program=program, semester=sem))
            added += 1
    db.session.commit()
    print(f"Added {added} sample students ({Student.query.count()} total).")
