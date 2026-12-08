# Student Management System: Project Documentation

## 1. Introduction

The **Student Management System (SMS)** is a dynamic web application for managing student records.
An administrator logs in and can add, view, search, update and delete students. All data is stored
in a PostgreSQL database.

The project also shows a modern deployment workflow: the source code is kept on **GitHub**, the
application and its database run in **Docker** containers, and the whole system is deployed on an
**AWS EC2** cloud server reachable through its public IP address.

## 2. Purpose

- Replace manual, paper or spreadsheet-based student record keeping with a central web system.
- Let an admin find any student quickly by name, roll number, email or program.
- Keep the data consistent: no duplicate roll numbers or emails, valid semesters and emails.
- Demonstrate how an application is packaged with Docker and deployed to the cloud.

## 3. Services / features provided

| Feature | Description |
|---|---|
| Admin login / logout | Only a logged-in admin can open any page. Wrong credentials show an error. |
| Dashboard | Total students, number of programs, largest program, five most recent students, and a students-per-program chart. |
| Add student | Form with roll number, full name, email, phone, program and semester. |
| Validation | Required fields, valid email format, semester between 1 and 8, unique roll number, unique email. |
| List students | Table of all students sorted by roll number. |
| Search | Search by name, roll number, email or program (case-insensitive). |
| Edit student | Update any field of an existing student, with the same validation. |
| Delete student | Remove a student after a confirmation prompt. |
| Health check | `/health` reports whether the app and database are working; Docker uses it to mark the container healthy. |

## 4. Technology stack

| Layer | Technology | Why |
|---|---|---|
| Frontend | HTML5, CSS3, Jinja2 templates | Pages are rendered on the server with live data from the database |
| Backend | Python 3.12, Flask 3 | Lightweight web framework that handles routes, forms and sessions |
| Database access | Flask-SQLAlchemy (ORM) | Works with Python objects instead of raw SQL; same code runs on PostgreSQL and SQLite |
| Database | PostgreSQL 16 | Reliable relational database, runs in its own container |
| Web server | Gunicorn | Production-grade server that runs the Flask app inside the container |
| Containers | Docker, Docker Compose | Same environment on every machine; one command starts app + database |
| Cloud | AWS EC2 (Ubuntu 24.04) | Virtual server that hosts the containers on a public IP |
| Version control | Git, GitHub | Tracks every change; the server pulls the code from GitHub |
| Testing | pytest | 11 automated tests for login, add, validation, search, edit, delete and health |

## 5. System architecture

```
   Admin's browser
         │  http://<EC2-PUBLIC-IP>  (port 80)
         ▼
 ┌──────────────── AWS EC2 instance (Ubuntu 24.04) ────────────────┐
 │                                                                 │
 │   Docker Compose project "sms"                                  │
 │   ┌──────────────────────────┐      ┌────────────────────────┐  │
 │   │  web container           │      │  db container          │  │
 │   │  Flask app + Gunicorn    │─────▶│  PostgreSQL 16         │  │
 │   │  port 5000 → host 80     │ SQL  │  data in volume db_data│  │
 │   └──────────────────────────┘      └────────────────────────┘  │
 │                                                                 │
 └─────────────────────────────────────────────────────────────────┘
         ▲
         │ git clone / git pull
   GitHub repository (source code)
```

**Request flow:** the browser sends a request to the EC2 public IP on port 80 → Docker forwards it to
the `web` container on port 5000 → Flask runs the matching route → SQLAlchemy reads or writes the
`students` table in the `db` container → Flask renders the HTML page and sends it back.

## 6. Database design

Table **`students`**

| Column | Type | Rules |
|---|---|---|
| id | Integer | Primary key, auto increment |
| roll_no | String(20) | Required, unique, stored in uppercase |
| name | String(100) | Required |
| email | String(120) | Required, unique, stored in lowercase |
| phone | String(20) | Optional |
| program | String(80) | Required (BS CS, BS SE, BS IT, BS DS, BS AI, BBA) |
| semester | Integer | Required, 1–8 |
| created_at | DateTime | Set automatically when the record is created |

The table is created automatically when the application starts.

## 7. How it was built

### 7.1 Application (Flask)
- `app/__init__.py`: the *application factory* reads configuration from environment variables
  (database URL, secret key, admin credentials) and creates the database tables. It retries the
  database connection for a few seconds, because the database container may start slower than the app.
- `app/models.py`: defines the `Student` model (the table above).
- `app/routes.py`: all pages: login, logout, dashboard, list and search, add, edit, delete, health.
  A `login_required` decorator protects every admin page. Form data is cleaned and validated before saving.
- `app/templates/`: HTML pages that extend one base layout (sidebar + content).
- `app/static/style.css`: responsive styling that also works on mobile screens.

### 7.2 Version control (Git & GitHub)
The project is a Git repository. Code is committed and pushed to GitHub. The EC2 server clones the
repository from GitHub, and later updates only need `git pull`.

### 7.3 Containerization (Docker)
- **Dockerfile** (multi-stage):
  - `base`: starts from `python:3.12-slim`, installs the dependencies, copies the code.
  - `test`: runs the pytest suite; `docker build --target test .` fails if any test fails.
  - `runtime`: the image that is deployed. It runs as a non-root user, exposes port 5000, has a
    `HEALTHCHECK` on `/health`, and starts Gunicorn.
- **docker-compose.yml** runs two services:
  - `db`: the official `postgres:16-alpine` image with a named volume `db_data`, so data survives
    container restarts and redeploys, and a health check (`pg_isready`).
  - `web`: built from the Dockerfile. It waits until the database is healthy, maps host port 80 to
    container port 5000, and reads its secrets from a `.env` file that is not stored in GitHub.

### 7.4 Cloud deployment (AWS EC2)
1. An Ubuntu 24.04 EC2 instance (t3.small, Mumbai region `ap-south-1`) was launched and an Elastic IP was attached.
2. The security group allows SSH (22) from the admin's IP and HTTP (80) from anywhere.
3. `deploy/ec2-setup.sh` was run on the instance. It:
   - adds 2 GB of swap so the image build fits on a small instance,
   - installs Docker Engine and the Compose plugin,
   - clones the GitHub repository,
   - generates a `.env` file with random secrets and an admin password,
   - runs `docker compose up -d --build`.
4. The website opens at **http://13.207.76.143** (an Elastic IP, so it stays the same if the instance is stopped and started).

### 7.5 Testing
11 automated tests (`tests/test_app.py`) use an in-memory SQLite database and check:
health endpoint, pages blocked without login, wrong password, login/logout, adding a student,
validation errors, duplicate roll number, search, edit, delete and dashboard counts.

## 8. How to run

See `README.md` for exact commands: with Docker (`docker compose up -d --build`), without Docker
(`python wsgi.py`), and on AWS EC2 (`deploy/ec2-setup.sh`).

## 9. Screenshots

1. Login page
2. Dashboard
3. Student list
4. Search result
5. Add student form (with a validation error)
6. Edit student
7. `docker compose ps` showing the `web` and `db` containers running
8. `docker images` showing the built image
9. EC2 instance in the AWS console with its public IP
10. The website opened at `http://<EC2-PUBLIC-IP>`
11. GitHub repository page

## 10. Cost and security notes

- No domain was purchased; the EC2 public IP is used. An Elastic IP is attached, so the address
  stays the same when the instance is stopped and started.
- AWS usage is covered by the free-plan credits of a new account. Only the EC2 instance is used;
  other services are left off. The instance should be stopped when not needed.
- Secrets (database password, admin password, Flask secret key) are kept in `.env` on the server,
  never in GitHub.
- This is a demo system. Before real use it would need HTTPS, CSRF protection, database backups and
  stricter access rules, and real student data should not be stored in it.

## 11. Conclusion

The project delivers a working, database-backed Student Management System with full CRUD and search.
Docker makes it run the same way on a laptop and on the cloud, and AWS EC2 makes it reachable on
the internet through a public IP.
