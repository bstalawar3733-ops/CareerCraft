# Putting CareerCraft online (one public URL)

The website, the login system and the database all live online. Students open **one link** on a laptop or phone.
I could not deploy this for you (it needs your own hosting account), so these steps are written for you to follow.
Hosting websites change their screens now and then, so if a button has moved, check the provider's own help pages.

You need three things online: **the Flask app**, **a MySQL database** and **HTTPS** (a padlock in the browser).
Both options below give you all three.

## Settings every live site must have (in `.env` or the host's "environment variables")

| Setting | Value |
|---|---|
| `SECRET_KEY` | a new long random value: `python -c "import secrets; print(secrets.token_hex(32))"` |
| `PRODUCTION` | `1` (turns on HTTPS-only cookies and proxy support, switches debug off) |
| `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` | from your cloud database (or one `DATABASE_URL`) |
| `DB_SSL_CA` | only if the database provider requires an encrypted connection: path of their CA certificate file |
| `ANTHROPIC_API_KEY` | optional, see "AI features" in README.md |
| `CONTACT_EMAIL` | shown in the footer |

Never put `.env` in GitHub or share it. Use a different `SECRET_KEY` and database password from your laptop.

---

## Option A: PythonAnywhere (simplest, has MySQL included)

1. Create an account at pythonanywhere.com. Your site will be `https://YOURUSERNAME.pythonanywhere.com`.
2. **Files** tab: upload `CareerCraft.zip` to your home folder. Open a **Bash console** and run:
   ```bash
   unzip CareerCraft.zip
   cd CareerCraft
   mkvirtualenv --python=python3.12 careercraft-env      # use the newest Python 3 version offered if 3.12 is missing
   pip install -r requirements.txt
   ```
3. **Databases** tab: set a MySQL password, then create a database called `careercraft`.
   The real database name will be `YOURUSERNAME$careercraft` and the host `YOURUSERNAME.mysql.pythonanywhere-services.com`
   (PythonAnywhere shows both on that tab).
4. In the Bash console create the settings file: `nano .env` and paste (edit the values):
   ```
   SECRET_KEY=<paste a new random value>
   PRODUCTION=1
   DB_HOST=YOURUSERNAME.mysql.pythonanywhere-services.com
   DB_USER=YOURUSERNAME
   DB_PASSWORD=<your MySQL password>
   DB_NAME=YOURUSERNAME$careercraft
   CONTACT_EMAIL=you@example.com
   ```
   Save with Ctrl+O, Enter, Ctrl+X.
5. Create the tables and the admin account:
   ```bash
   flask --app app init-db
   flask --app app create-admin
   ```
6. **Web** tab: *Add a new web app* > *Manual configuration* > pick the same Python version as step 2.
   * **Virtualenv** box: `/home/YOURUSERNAME/.virtualenvs/careercraft-env`
   * Click the **WSGI configuration file** link and replace everything in it with:
     ```python
     import sys
     path = "/home/YOURUSERNAME/CareerCraft"
     if path not in sys.path:
         sys.path.insert(0, path)
     from wsgi import application
     ```
   * Press the green **Reload** button.
7. Open `https://YOURUSERNAME.pythonanywhere.com`, register a student, and log in as the admin you created.
   Also open `/healthz`; it should show `{"status":"ok"}`.

Notes: free accounts limit database size and outgoing internet access. If the AI service's address is not allowed
on your plan, the AI features simply use the built-in rules (the site shows this). Free sites usually need to be
renewed from the dashboard from time to time, so check your plan's rules.

---

## Option B: Render (or Railway) for the app + a cloud MySQL service

1. Put the project in a **private** GitHub repository (the included `.gitignore` already keeps `.env` out).
2. Create a cloud MySQL database with a provider such as Aiven, TiDB Cloud or Railway (free allowances change, so check
   each one). Copy the host, port, user, password, database name and, if given, download the **CA certificate**.
3. Create a **Web Service** on Render from your repository:
   * Build command: `pip install -r requirements.txt`
   * Start command: `gunicorn wsgi:app --bind 0.0.0.0:$PORT --workers 2`
   * Environment variables: the table above (`PRODUCTION=1`, `SECRET_KEY`, `DB_*`, and `DB_SSL_CA` if needed,
     for example by committing the certificate file inside a `certs/` folder and setting `DB_SSL_CA=certs/ca.pem`).
   * Health check path: `/healthz`
4. Create the tables and admin once, from your own laptop (easiest) with the cloud settings in your local `.env`:
   ```powershell
   flask init-db
   flask create-admin
   ```
   or from the host's shell/console if it offers one.
5. Open the URL Render gives you. Free web services on some hosts go to sleep when idle, so the first visit can be slow.

---

## Before you share the link

* Register a test student and walk through: profile, resume, PDF, upload, role, analysis, recommendations.
* Log in as admin and check Users, Job roles, Analysis records and System.
* Confirm the address starts with **https://** and that `/healthz` says `ok`.
* Keep a backup of the database (your provider's backup button, or MySQL Workbench > Data Export) before big changes.
* Tell students what is stored (their own profile data) and who can see it (only them and the administrator's
  statistics pages; resume text is never shown to the admin).
