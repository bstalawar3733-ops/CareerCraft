# CareerCraft – AI Resume Builder & Skill Gap Analyzer

One website, one login, one database. **Flask + MySQL + Bootstrap 5 + Chart.js**.

A student registers once. The **profile** (contact details, education, skills, projects, internships, work experience,
certifications, achievements, languages) is saved in separate MySQL tables and feeds everything else:
* **Resume builder**: forms are pre-filled from the profile; one click generates a resume; 3 templates; several saved
  resumes per student; preview; PDF download.
* **Resume analyzer**: upload a PDF, see extracted sections, missing sections, ATS-style keyword check, spelling and
  wording check, suggestions. Results are saved as history.
* **Skill gap analysis**: pick a role or paste a job description; skills come from the profile; match %, matched and
  missing skills, and learning recommendations (what to learn, why, a beginner project, resources).
* **Admin**: manage students, job roles and required skills, view statistics and analysis records, system status.

To put it online as one public URL, read **DEPLOYMENT.md**.

> **Upgrading from the first version?** The database design changed (profile tables). Drop and recreate the
> `careercraft` database, then run `flask init-db` and `flask create-admin` again.

## Which features need an external AI API key?

| Feature | Without a key | With `ANTHROPIC_API_KEY` |
|---|---|---|
| "Improve wording" on summary and descriptions | built-in rules tidy sentences (clearly labelled) | AI rewrites (only the facts you wrote) |
| Learning recommendations | built-in advice for about 40 common skills, generic advice for others | AI writes advice for your role and skills |
| **AI resume review** on uploads | **not available** (button is disabled) | AI gives written feedback |
| Everything else (accounts, profile, resumes, PDF, skill matching, ATS check, spelling and wording check, admin) | works | works |

The system page for the admin shows whether a key is configured. Nothing is labelled "AI" unless the AI produced it.

## How it is organised

```
CareerCraft/
├── app.py                 start the website; also defines `flask init-db` and `flask create-admin`
├── config.py              reads settings from .env
├── extensions.py          db, login, CSRF objects
├── models.py              MySQL tables (18)
├── wsgi.py, Procfile      entry points for online hosting
├── DEPLOYMENT.md          how to put the site online
├── utils.py               access-control decorators and input checks
├── schema.sql             the same tables as plain SQL (optional)
├── routes/                auth.py  user.py  resume.py  skills.py  admin.py
├── services/              ai_service.py  resume_service.py  pdf_service.py  skill_analysis.py
│                          seed_data.py (starter roles)  recommendation_data.py (rule-based advice)
│                          language_check.py (spelling and wording check)
├── templates/             HTML pages (+ admin/ and resume_templates/)
└── static/                css/  js/  images/
```

## Setup on Windows (VS Code)

### 1. Install the tools (once)
* **Python 3.11 or 3.12** from python.org. Tick **"Add python.exe to PATH"** in the installer.
* **MySQL Community Server 8** (with MySQL Workbench) from dev.mysql.com. Remember the **root password** you set.
* **VS Code** with the *Python* extension.

### 2. Open the project
Copy the `CareerCraft` folder somewhere (for example `C:\Projects\CareerCraft`), then in VS Code use
**File > Open Folder** and choose it. Open the terminal with **Ctrl + `** (PowerShell).

### 3. Create the virtual environment and install packages
```powershell
python -m venv venv
venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```
If PowerShell says scripts are disabled, run once:
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` and try `venv\Scripts\activate` again.
When VS Code asks, select the interpreter from `venv`.

### 4. Create the MySQL database
Open **MySQL Workbench**, connect, and run:
```sql
CREATE DATABASE careercraft CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```
(or in a terminal: `mysql -u root -p` then the same line).

### 5. Configure `.env`
```powershell
copy .env.example .env
```
Open `.env` and fill in:
* `SECRET_KEY` – generate one with `python -c "import secrets; print(secrets.token_hex(32))"` and paste the result.
* `DB_PASSWORD` – your MySQL root password (change `DB_USER` if you use another user).
* `ANTHROPIC_API_KEY` – optional. Leave empty to use the built-in rules (see the table above).
* `CONTACT_EMAIL` – shown in the website footer.

Never share or upload `.env`.

### 6. Create the tables and the admin account
```powershell
flask init-db
flask create-admin
```
`init-db` creates all tables and adds the 3 resume templates and 8 starter job roles (it is safe to run again).
`create-admin` asks for the admin name, email and password. No default admin exists.

### 7. Run
```powershell
python app.py
```
Open **http://127.0.0.1:5000** in your browser. Stop the server with **Ctrl + C**.

* Students: click **Register**, then log in.
* Admin: log in with the account from step 6; you land on the admin dashboard.

## Using the AI features
With `ANTHROPIC_API_KEY` set, "Improve wording" and learning recommendations are written by the AI model
(`AI_MODEL` in `.env`). The AI is instructed to use only the facts you typed. Without a key, or if the request
fails, the site falls back to rule-based processing automatically. The key stays on the server.

## How the skill match is calculated
`Match % = matching required skills ÷ total required skills × 100`.
Skill names are normalised first (`RESTful APIs`, `rest api` and `REST` all mean *REST API*; `JS` = *JavaScript*).
Only skills the role requires can match; extra skills are listed separately and never counted.
Your skills come from your profile, saved resumes and skills you import from an uploaded PDF.

## Security notes
Passwords are hashed (PBKDF2-SHA256); CSRF tokens protect every form and AJAX call; every resume/analysis query is
filtered by the logged-in user; admin pages need the `admin` role; uploads must be real PDFs under 2 MB and are
parsed in memory (only the extracted text is stored); secrets live in `.env`.

## Common errors

| Message | Fix |
|---|---|
| `RuntimeError: SECRET_KEY is missing` | Create `.env` (step 5) and set `SECRET_KEY`. |
| `Can't connect to MySQL server` / `Access denied for user` | Start the MySQL service (Windows *Services* > MySQL80), and check `DB_USER`, `DB_PASSWORD`, `DB_HOST` in `.env`. |
| `Unknown database 'careercraft'` | Run the `CREATE DATABASE` line from step 4. |
| `'flask' is not recognized` | Activate the venv first: `venv\Scripts\activate`. |
| `No module named ...` | The venv is not active, or run `pip install -r requirements.txt` again. |
| `cryptography` / `pymysql` auth error (`caching_sha2_password`) | Make sure `cryptography` is installed (it is in requirements.txt). |
| Page shows no styling or charts | Bootstrap and Chart.js load from a CDN; you need an internet connection. |
| `Address already in use` | Another app uses port 5000. Close it, or change the port at the bottom of `app.py`. |
| Tables missing after changing `models.py` | For a fresh start, drop the database, recreate it (step 4) and run `flask init-db` again. |
