# Database

The SMS Portal stores everything in **PostgreSQL 16**, which runs in its own Docker container (`db`) with its
data in the Docker volume `db_data`, so data survives restarts and redeployments. The backend talks to it
through SQLAlchemy models (`backend/app/models.py`) and creates the tables by itself on first start.

| File | What it is |
|---|---|
| `schema.sql` | The four tables as PostgreSQL DDL (generated from the models) |
| `demo_data.sql` | Fictional demo data: 24 students, 81 courses, 228 results, 889 attendance rows |
| `er-diagram.png` | Entity relationship diagram |

![ER diagram](er-diagram.png)

## Tables

| Table | Columns | Rules |
|---|---|---|
| `students` | id, roll_no, name, email, phone, program, semester, created_at | roll_no and email are unique |
| `courses` | id, code, title, credit_hours, program, semester | code is unique; credit hours 1–4 |
| `results` | id, student_id → students, course_id → courses, marks, updated_at | one result per student per course |
| `attendance` | id, student_id → students, course_id → courses, date, status | one row per student, course and date; status is present, late or absent |

Deleting a student or a course also deletes its results and attendance (`ON DELETE CASCADE`).

## Load the schema and demo data by hand

```bash
psql -U sms -d students -f database/schema.sql
psql -U sms -d students -f database/demo_data.sql
```

With Docker, the app creates the tables itself; load the demo data with
`docker compose exec web python seed.py --reset` instead.

## Open the database

On the server, from the project folder:

```bash
sudo docker compose exec db psql -U sms -d students
```

From a laptop with pgAdmin or DBeaver, open an SSH tunnel first. The database port is bound to the server's
own loopback address only, so it is never reachable from the internet:

```bash
ssh -i sms-key.pem -L 5433:localhost:5432 ubuntu@<EC2-PUBLIC-IP>
```

Then connect to host `localhost`, port `5433`, database `students`, user `sms`. The password is
`DB_PASSWORD` in the server's `.env` file, which is never stored in GitHub.
