# Student Management System

A dynamic web application where an admin manages student records: **add, list, search, edit and delete**.
Built with **Flask (Python)** and a **PostgreSQL** database, packaged with **Docker**, and deployed on **AWS EC2**.

| | |
|---|---|
| Live demo | **http://13.207.76.143** (AWS EC2, Mumbai region) |
| Login | Local: `admin` / `admin123`. Live server: password generated in the server's `.env` (shared separately) |
| Health check | `GET /health` returns `{"status": "ok", "database": "ok"}` |

## Features

- Admin login and logout (all pages are protected)
- Dashboard: total students, number of programs, recently added students, students per program
- Add a student with validation (required fields, valid email, semester 1–8, unique roll number and email)
- List all students and search by name, roll number, email or program
- Edit and delete a student
- `/health` endpoint, used by the Docker health check

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | HTML, CSS (Jinja2 templates rendered by Flask) |
| Backend | Python 3.12, Flask 3, Flask-SQLAlchemy |
| Database | PostgreSQL 16 in a Docker container (SQLite for local development and tests) |
| Containers | Docker (Dockerfile) + Docker Compose (web + db) |
| Cloud | AWS EC2 (Ubuntu 24.04), opened by its public IP |
| Source control | Git + GitHub |
| Tests | pytest (11 tests) |

## Project structure

```
student-management-system/
├── app/
│   ├── __init__.py        # app factory, configuration, database setup
│   ├── models.py          # Student model (database table)
│   ├── routes.py          # login, dashboard, add/edit/delete, search, /health
│   ├── templates/         # HTML pages
│   └── static/style.css   # styling
├── tests/                 # pytest test suite
├── deploy/ec2-setup.sh    # one-time EC2 setup: installs Docker and starts the app
├── docs/DOCUMENTATION.md  # full project documentation
├── Dockerfile             # how the app image is built
├── docker-compose.yml     # runs the web and database containers together
├── seed.py                # adds sample (fictional) students for the demo
├── wsgi.py                # entry point
└── requirements*.txt      # Python dependencies
```

## Run with Docker (recommended)

```bash
docker compose up -d --build              # build the image and start web + db
docker compose ps                         # both containers should be running
docker compose exec web python seed.py    # optional: add sample students
```

Open `http://localhost` and log in with `admin` / `admin123`.

```bash
docker compose logs -f web                # view app logs
docker compose down                       # stop (data stays in the db_data volume)
```

Run the tests inside Docker: `docker build --target test .`

## Run without Docker

```bash
python -m venv .venv
.venv\Scripts\activate                    # Windows   (Linux/Mac: source .venv/bin/activate)
pip install -r requirements.txt -r requirements-dev.txt
python -m pytest -q                       # run the tests
python seed.py                            # optional: sample students
python wsgi.py                            # open http://localhost:5000
```

## Deploy on AWS EC2

1. Launch an **Ubuntu 24.04** instance (t3.micro or t3.small) with a key pair.
2. Security group inbound rules: **22** (SSH, your IP) and **80** (HTTP, anywhere).
3. Connect (EC2 Instance Connect or SSH) and run:
   ```bash
   git clone https://github.com/<user>/student-management-system.git
   bash student-management-system/deploy/ec2-setup.sh https://github.com/<user>/student-management-system.git
   ```
4. The script prints the website URL (`http://<EC2-PUBLIC-IP>`) and the admin password.

Update after a code change: `cd ~/student-management-system && git pull && sudo docker compose up -d --build`

> The public IP changes when the instance is stopped and started, unless an **Elastic IP** is attached.
> Stop the instance when it is not needed, to save credits.

## Security notes

This is a university demo, not a production system. Before real use: HTTPS with a domain, CSRF protection,
database backups, and SSH restricted to known IPs. Do not store real student data.
