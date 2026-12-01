-- CareerCraft database schema (MySQL 8). Generated from models.py.
-- You normally do NOT need this file: 'flask init-db' creates the same tables and the starter data.

CREATE DATABASE IF NOT EXISTS careercraft CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE careercraft;

CREATE TABLE resume_templates (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	name VARCHAR(60) NOT NULL, 
	slug VARCHAR(30) NOT NULL, 
	description VARCHAR(255), 
	PRIMARY KEY (id), 
	UNIQUE (slug)
);

CREATE TABLE users (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	full_name VARCHAR(100) NOT NULL, 
	email VARCHAR(120) NOT NULL, 
	password_hash VARCHAR(255) NOT NULL, 
	`role` VARCHAR(20) NOT NULL, 
	is_active BOOL NOT NULL, 
	last_login_at DATETIME, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE achievements (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	user_id INTEGER NOT NULL, 
	text VARCHAR(300) NOT NULL, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE activity_logs (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	user_id INTEGER, 
	action VARCHAR(60) NOT NULL, 
	details VARCHAR(255), 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE TABLE certifications (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	user_id INTEGER NOT NULL, 
	name VARCHAR(150) NOT NULL, 
	issuer VARCHAR(150), 
	year VARCHAR(10), 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE education (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	user_id INTEGER NOT NULL, 
	institution VARCHAR(150) NOT NULL, 
	degree VARCHAR(150) NOT NULL, 
	field_of_study VARCHAR(150), 
	start_year VARCHAR(10), 
	end_year VARCHAR(10), 
	grade VARCHAR(30), 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE internships (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	user_id INTEGER NOT NULL, 
	company VARCHAR(150) NOT NULL, 
	`role` VARCHAR(150) NOT NULL, 
	duration VARCHAR(60), 
	description TEXT, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE job_roles (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	name VARCHAR(100) NOT NULL, 
	description VARCHAR(500), 
	is_custom BOOL NOT NULL, 
	created_by_id INTEGER, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_role_name_owner UNIQUE (name, created_by_id), 
	FOREIGN KEY(created_by_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE languages (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	user_id INTEGER NOT NULL, 
	name VARCHAR(60) NOT NULL, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE projects (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	user_id INTEGER NOT NULL, 
	title VARCHAR(150) NOT NULL, 
	tech_stack VARCHAR(255), 
	description TEXT, 
	link VARCHAR(255), 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE resumes (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	user_id INTEGER NOT NULL, 
	template_id INTEGER NOT NULL, 
	title VARCHAR(120) NOT NULL, 
	content JSON NOT NULL, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(template_id) REFERENCES resume_templates (id)
);

CREATE TABLE skills (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	user_id INTEGER NOT NULL, 
	name VARCHAR(100) NOT NULL, 
	normalized_name VARCHAR(100) NOT NULL, 
	category VARCHAR(20) NOT NULL, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_user_skill UNIQUE (user_id, normalized_name, category), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE uploaded_resumes (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	user_id INTEGER NOT NULL, 
	filename VARCHAR(200) NOT NULL, 
	extracted_text TEXT NOT NULL, 
	analysis JSON NOT NULL, 
	ats_score INTEGER NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE work_experience (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	user_id INTEGER NOT NULL, 
	company VARCHAR(150) NOT NULL, 
	`role` VARCHAR(150) NOT NULL, 
	duration VARCHAR(60), 
	description TEXT, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE job_required_skills (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	job_role_id INTEGER NOT NULL, 
	skill_name VARCHAR(100) NOT NULL, 
	normalized_name VARCHAR(100) NOT NULL, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_role_skill UNIQUE (job_role_id, normalized_name), 
	FOREIGN KEY(job_role_id) REFERENCES job_roles (id) ON DELETE CASCADE
);

CREATE TABLE skill_gap_analyses (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	user_id INTEGER NOT NULL, 
	job_role_id INTEGER, 
	role_name VARCHAR(100) NOT NULL, 
	match_percentage FLOAT NOT NULL, 
	total_required INTEGER NOT NULL, 
	matched_skills JSON NOT NULL, 
	missing_skills JSON NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(job_role_id) REFERENCES job_roles (id) ON DELETE SET NULL
);

CREATE TABLE user_profiles (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	user_id INTEGER NOT NULL, 
	phone VARCHAR(20), 
	location VARCHAR(120), 
	linkedin_url VARCHAR(255), 
	github_url VARCHAR(255), 
	summary TEXT, 
	selected_job_role_id INTEGER, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (user_id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(selected_job_role_id) REFERENCES job_roles (id) ON DELETE SET NULL
);

CREATE TABLE learning_recommendations (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	analysis_id INTEGER NOT NULL, 
	skill_name VARCHAR(100) NOT NULL, 
	why_important TEXT NOT NULL, 
	what_to_learn TEXT NOT NULL, 
	project_idea TEXT NOT NULL, 
	resources JSON NOT NULL, 
	source VARCHAR(20) NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(analysis_id) REFERENCES skill_gap_analyses (id) ON DELETE CASCADE
);
