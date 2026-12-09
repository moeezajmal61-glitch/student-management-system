# Student Management System (SMS Portal)

A full-stack student management portal for a university academic office: **students, courses, attendance,
low-attendance alerts, marks, grades, semester GPA and CGPA**, with a live analytics dashboard and a REST API.
Built with **Flask (Python)** and **PostgreSQL**, packaged with **Docker**, and deployed on **AWS EC2**.

| | |
|---|---|
| Live demo | **http://13.207.76.143** (AWS EC2, Mumbai region) |
| Login | Local: `admin` / `admin123`. Live server: password generated in the server's `.env` (shared separately) |
| Health check | `GET /health` returns `{"status": "ok", "database": "ok"}` |

## Features

**Dashboard.** Total students, average CGPA, average attendance and the number of low-attendance students;
attendance trend chart with the 75% requirement line; CGPA distribution; students per program; top performers;
low-attendance alerts; program overview table. The charts are drawn in the browser from the REST API.

**Students.** Add, edit, delete, search and filter (program, low attendance, Dean's list, probation), with
pagination. Each student has a profile: CGPA ring, attendance ring, attendance per course, a full transcript
with semester GPA, and a print-ready transcript.

**Attendance.** Mark a class in one sheet (present / late / absent, everyone starts as present). The sheet saves
through the REST API and updates each student's percentage live. Attendance report with filters and CSV export.
**Low-attendance alerts**: any student below 75% (configurable) is flagged on the dashboard, the bell in the top
bar, the students list, the profile and the report.

**Results and CGPA.** Enter marks out of 100 per course; grade and grade points are previewed as you type.
CGPA = Σ(grade points × credit hours) ÷ Σ credit hours on the 4.00 scale. Ranking with Dean's list (≥ 3.50) and
probation (< 2.00), average and highest CGPA, CSV export.

**Courses.** Each course belongs to a program and semester; current-semester students attend it, and students in
that semester or later receive marks for it.

**Deployment status.** After login, `/status` shows live proof read from inside the server: the AWS EC2 instance, region and public IP, the Docker container serving the page, the PostgreSQL database and its row counts, the deployed Git commit and the test result from the image build.

**Engineering.** REST API (`/api/v1`), CSRF protection on every form and API write, hashed admin password,
security headers, 404/400/500 pages, request logging, health check, 31 automated tests that run inside the
Docker build.

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | HTML5, CSS3, vanilla JavaScript (fetch API, SVG charts), Jinja2 templates |
| Backend | Python 3.12, Flask 3, REST API (JSON), service layer for CGPA and attendance |
| Database | PostgreSQL 16 via Flask-SQLAlchemy (ORM); SQLite for local development and tests |
| Containers | Docker multi-stage build (tests must pass) + Docker Compose (web + db) |
| Cloud | AWS EC2 (Ubuntu 24.04, t3.small, Elastic IP), opened by its public IP |
| Source control | Git + GitHub |
| Tests | pytest (31 tests) |

## REST API

All endpoints need the admin session; writes also need the `X-CSRF-Token` header.

| Method | Endpoint | Returns |
|---|---|---|
| GET | `/api/v1/dashboard` | KPIs, attendance trend, CGPA bands, programs, top performers, alerts |
| GET | `/api/v1/students?q=&program=` | Students with CGPA, credits, attendance and status |
| GET | `/api/v1/students/<id>` | One student with results, semester GPA and attendance per course |
| GET | `/api/v1/alerts` | Students below the attendance requirement |
| GET | `/api/v1/courses` | All courses |
| POST | `/api/v1/attendance` | Saves a class: `{"course_id", "date", "records": [{"student_id", "status"}]}` |

## Project structure

The code is split into a **frontend**, a **backend** and the **database**, the way full-stack projects are
organised. Docker packages the backend and frontend into one web image; PostgreSQL runs in its own container.

```
student-management-system/
├── frontend/                  # what the browser gets
│   ├── templates/             # 16 Jinja2 HTML pages (dashboard, students, attendance, results, ...)
│   └── static/
│       ├── style.css          # design system: colours, type, layout, charts, print styles
│       └── app.js             # dashboard charts (SVG), live attendance sheet, grade preview, tooltips
├── backend/                   # Python / Flask server
│   ├── app/
│   │   ├── __init__.py        # app factory, config, CSRF, security headers, error pages
│   │   ├── models.py          # Student, Course, Result, Attendance + grading scale
│   │   ├── services.py        # business logic: CGPA, attendance %, alerts, dashboard figures
│   │   ├── routes.py          # pages: login, dashboard, students, courses, attendance, results, reports
│   │   ├── api.py             # REST API (JSON) used by the dashboard and the attendance sheet
│   │   └── filters.py         # number formatting for templates
│   ├── tests/                 # 31 pytest tests
│   ├── seed.py                # fictional demo data (24 students, courses, marks, 6 weeks of attendance)
│   ├── wsgi.py                # entry point (Gunicorn in Docker)
│   └── requirements*.txt      # Python dependencies
├── database/                  # PostgreSQL schema, demo data SQL, ER diagram, how to connect
├── deploy/ec2-setup.sh        # one-time EC2 setup: installs Docker and starts the app
├── docs/                      # documentation and screenshots
├── Dockerfile                 # multi-stage: base -> test -> runtime
└── docker-compose.yml         # web + PostgreSQL with a persistent volume
```

## Run with Docker (recommended)

```bash
docker compose up -d --build                      # tests run during the build; then web + db start
docker compose exec web python seed.py --reset    # optional: fictional demo data
```

Open `http://localhost` and log in with `admin` / `admin123`.

## Run without Docker

```bash
python -m venv .venv
.venv\Scripts\activate                    # Windows   (Linux/Mac: source .venv/bin/activate)
cd backend
pip install -r requirements.txt -r requirements-dev.txt
python -m pytest -q                       # 31 tests
python seed.py --reset                    # demo data
python wsgi.py                            # open http://localhost:5000
```

## Deploy on AWS EC2

1. Launch an **Ubuntu 24.04** instance (t3.small) with a key pair and attach an **Elastic IP**.
2. Security group inbound rules: **22** (SSH, your IP only) and **80** (HTTP, anywhere).
3. On the server:
   ```bash
   git clone https://github.com/<user>/student-management-system.git
   bash student-management-system/deploy/ec2-setup.sh https://github.com/<user>/student-management-system.git
   ```
4. The script prints the website URL and the admin password.

Update after a code change: `bash ~/student-management-system/deploy/update.sh` (pulls from GitHub, rebuilds with the tests, and passes the commit and EC2 details to the **Deployment status** page at `/status`).

## Security notes

University demo with fictional data. Before real use: HTTPS with a domain, regular database backups, and
real student data handled under the institution's privacy rules.
