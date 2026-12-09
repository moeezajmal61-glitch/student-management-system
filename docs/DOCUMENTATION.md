# Student Management System: Project Documentation

## 1. Introduction

The **Student Management System (SMS Portal)** is a full-stack web application for a university academic
office. An administrator manages students and courses, marks attendance, enters marks, and sees each
student's grades, semester GPA and CGPA. Students who fall below the 75% attendance requirement are flagged
automatically. A dashboard shows the state of the whole term at a glance.

The project also demonstrates a professional delivery workflow: the code is kept on **GitHub**, the
application and its database run in **Docker** containers, the automated tests run inside the Docker build,
and the system is deployed on an **AWS EC2** cloud server reachable through its public IP address.

## 2. Objectives

- Keep every student's record, attendance and results in one central system.
- Calculate grades, semester GPA and CGPA automatically and correctly.
- Warn the academic office early when a student's attendance falls below the requirement.
- Make daily work fast: one sheet to mark a class, one sheet to enter a course's marks.
- Package the application with Docker and deploy it on the AWS cloud.

## 3. Features

| Module | What it does |
|---|---|
| Login | Admin login and logout. The password is stored only as a hash. Every page and API endpoint needs the session. |
| Dashboard | Total students, average CGPA, average attendance, low-attendance count; attendance trend with the 75% line; CGPA distribution; students per program; top performers; alerts; program overview. |
| Students | Add, edit, delete, search, filter (program, low attendance, Dean's list, probation), pagination. |
| Student profile | CGPA ring and standing, attendance ring, attendance per course, transcript with semester GPA, print-ready transcript. |
| Courses | Course code, title, credit hours, program and semester. |
| Mark attendance | Present / late / absent for every student of a course on a date; saved through the REST API; percentages update live. |
| Attendance report | Classes, present, late, absent and percentage per student, lowest first; filters; CSV download. |
| Low-attendance alerts | Students under 75% are flagged on the dashboard, the bell, the students list, the profile and the report. |
| Enter marks | Marks out of 100 per course; grade and grade points preview while typing; validation 0–100. |
| Results and CGPA | Ranking by CGPA, average and highest CGPA, Dean's list and probation counts, CSV download. |
| REST API | JSON endpoints for the dashboard, students, alerts, courses and saving attendance. |
| Health check | `/health` reports app and database status; Docker uses it to mark the container healthy. |

## 4. Academic rules used

**Grading scale (4.00).** 85+ A 4.00, 80–84 A- 3.67, 75–79 B+ 3.33, 71–74 B 3.00, 68–70 B- 2.67,
64–67 C+ 2.33, 61–63 C 2.00, 58–60 C- 1.67, 54–57 D+ 1.33, 50–53 D 1.00, below 50 F 0.00.

**CGPA** = Σ(grade points × credit hours) ÷ Σ credit hours, over all courses with marks.
**Semester GPA** uses the same formula over one semester's courses.

**Attendance %** = (present + late) ÷ classes held × 100. Below **75%** is low attendance (the threshold is
set by the `ATTENDANCE_THRESHOLD` environment variable).

**Standing.** CGPA 3.50 or higher: Dean's list. Below 2.00: on probation.

## 5. Technology stack

| Layer | Technology | Why |
|---|---|---|
| Frontend | HTML5, CSS3, JavaScript (fetch API, SVG charts), Jinja2 | Server-rendered pages plus live charts and a live attendance sheet, without heavy libraries |
| Backend | Python 3.12, Flask 3 | Routes, forms, sessions and the REST API |
| Business logic | `services.py` | One place for CGPA, attendance and alert calculations, shared by pages and API |
| Database access | Flask-SQLAlchemy (ORM) | Python models instead of raw SQL; the same code runs on PostgreSQL and SQLite |
| Database | PostgreSQL 16 | Relational database in its own container with a persistent volume |
| Web server | Gunicorn | Production server inside the container, with access logs |
| Containers | Docker, Docker Compose | Same environment everywhere; one command starts the app and the database |
| Cloud | AWS EC2 (Ubuntu 24.04, t3.small, Elastic IP) | Hosts the containers on a fixed public IP |
| Version control | Git, GitHub | History of every change; the server pulls the code from GitHub |
| Testing | pytest (31 tests) | Run locally and inside the Docker build |

## 6. Project structure

| Folder | Contents |
|---|---|
| `frontend/` | `templates/` (16 Jinja2 HTML pages) and `static/` (`style.css` design system, `app.js` charts and live attendance sheet) |
| `backend/` | Flask app (`app/`: models, services, routes, REST API), 31 tests, `seed.py`, `wsgi.py`, requirements |
| `database/` | PostgreSQL `schema.sql`, fictional `demo_data.sql`, ER diagram and how to connect |
| `deploy/` | `ec2-setup.sh` for a fresh EC2 server |
| root | `Dockerfile` (base, test, runtime stages) and `docker-compose.yml` (web + db) |

## 7. Architecture

```
  Browser (HTML + CSS + JavaScript)
     │  pages (HTML)              │  fetch() JSON  /api/v1/...
     ▼                            ▼
 ┌──────────────── AWS EC2 · Docker Compose project "sms" ────────────────┐
 │  web container: Gunicorn → Flask                                        │
 │     routes.py (pages)   api.py (REST API)                               │
 │            └──────► services.py (CGPA, attendance, alerts)              │
 │                         └──────► models.py (SQLAlchemy ORM)             │
 │                                       │ SQL                             │
 │  db container: PostgreSQL 16  ◄───────┘   data in volume db_data        │
 └─────────────────────────────────────────────────────────────────────────┘
        ▲ git clone / git pull
   GitHub repository
```

## 8. Database design

| Table | Columns | Relations and rules |
|---|---|---|
| students | id, roll_no (unique), name, email (unique), phone, program, semester, created_at | One student has many results and attendance rows (deleted with the student) |
| courses | id, code (unique), title, credit_hours (1–4), program, semester | One course has many results and attendance rows (deleted with the course) |
| results | id, student_id → students, course_id → courses, marks (0–100), updated_at | One result per student per course (unique pair) |
| attendance | id, student_id → students, course_id → courses, date, status (present / late / absent) | One row per student per course per date (unique) |

## 9. REST API

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/v1/dashboard` | KPIs, attendance trend, CGPA bands, programs, top performers, alerts |
| GET | `/api/v1/students` | Students with CGPA, credits, attendance and status (`q`, `program` filters) |
| GET | `/api/v1/students/<id>` | One student with results, semester GPA and attendance per course |
| GET | `/api/v1/alerts` | Students below the attendance requirement |
| GET | `/api/v1/courses` | All courses |
| POST | `/api/v1/attendance` | Save a class: `{"course_id", "date", "records": [{"student_id", "status"}]}` |

Unauthenticated calls get `401`. Writes need the `X-CSRF-Token` header. Invalid input gets `400` with an
error message.

## 10. Security

- Admin password from the server's `.env`, kept in memory only as a hash.
- CSRF token on every form and on API writes.
- Session cookie is HTTP-only with SameSite=Lax.
- Security headers: `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`.
- Secrets live in `.env` on the server, never in GitHub. SSH is open only to the owner's IP.

## 11. Testing

31 automated tests: login and logout, protected pages, add / edit / delete / search, validation, duplicate
roll numbers, the grading scale, credit-weighted CGPA, attendance percentage, low-attendance alerts on the
dashboard and API, marking attendance by form and by API, CSRF rejection, entering marks and out-of-range marks,
course CRUD, cascading deletes, CSV reports, the demo seed (including that it leaves hand-added students alone), security headers and the 404 page. The Docker build
runs them in its test stage, so an image with a failing test is never produced.

## 12. Deployment on AWS EC2

1. Ubuntu 24.04 EC2 instance (t3.small) in the Mumbai region (ap-south-1), with an Elastic IP (13.207.76.143).
2. Security group: port 80 open to everyone, port 22 only to the owner.
3. `deploy/ec2-setup.sh` installs Docker, clones the code from GitHub, writes `.env` with random secrets and runs
   `docker compose up -d --build`.
4. Updates: `git pull && sudo docker compose up -d --build`; demo data: `docker compose exec web python seed.py`.

## 13. Conclusion

The SMS Portal delivers a complete, tested, containerised full-stack application: a premium dashboard, student
records, attendance with automatic low-attendance alerts, marks with automatic grades and CGPA, reports, and a
REST API, running in Docker on AWS EC2.
