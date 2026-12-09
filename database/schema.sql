-- Student Management System (SMS Portal): PostgreSQL schema
-- Generated from backend/app/models.py. The app creates these tables by itself on start;
-- this file documents them and can create them by hand:  psql -U sms -d students -f schema.sql

CREATE TABLE courses (
	id SERIAL NOT NULL, 
	code VARCHAR(20) NOT NULL, 
	title VARCHAR(120) NOT NULL, 
	credit_hours INTEGER NOT NULL, 
	program VARCHAR(80) NOT NULL, 
	semester INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (code)
);

CREATE TABLE students (
	id SERIAL NOT NULL, 
	roll_no VARCHAR(20) NOT NULL, 
	name VARCHAR(100) NOT NULL, 
	email VARCHAR(120) NOT NULL, 
	phone VARCHAR(20), 
	program VARCHAR(80) NOT NULL, 
	semester INTEGER NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE, 
	PRIMARY KEY (id), 
	UNIQUE (roll_no), 
	UNIQUE (email)
);

CREATE TABLE attendance (
	id SERIAL NOT NULL, 
	student_id INTEGER NOT NULL, 
	course_id INTEGER NOT NULL, 
	date DATE NOT NULL, 
	status VARCHAR(10) NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_attendance_student_course_date UNIQUE (student_id, course_id, date), 
	FOREIGN KEY(student_id) REFERENCES students (id) ON DELETE CASCADE, 
	FOREIGN KEY(course_id) REFERENCES courses (id) ON DELETE CASCADE
);

CREATE TABLE results (
	id SERIAL NOT NULL, 
	student_id INTEGER NOT NULL, 
	course_id INTEGER NOT NULL, 
	marks FLOAT NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_result_student_course UNIQUE (student_id, course_id), 
	FOREIGN KEY(student_id) REFERENCES students (id) ON DELETE CASCADE, 
	FOREIGN KEY(course_id) REFERENCES courses (id) ON DELETE CASCADE
);
