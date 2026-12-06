# Student Support Case Management System (SSCMS)

COM7033 Secure Software Development, Assessment 1

- **Student:** NENAVATH NITHIN CHANDRA PRASAD
- **Student ID:** 2612567

A secure Flask web application that lets university students ask for support (academic, financial,
wellbeing, disability, accommodation or other) and lets the Student Support Service manage those cases
safely. It replaces a process based on email and spreadsheets that had weak security, poor auditing and
inconsistent case handling.

Results at release: **220 automated tests passing** (unit, integration, STRIDE security and end-to-end
browser tests), **99 percent** branch-weighted coverage, **no Bandit findings** and **no known vulnerable
dependencies** (pip-audit). See `docs/05_Test_Report.md`.

![Architecture](docs/diagrams/architecture_diagram.png)

## 1. Features by role

| Student | Support staff (caseworker) | Administrator |
|---|---|---|
| Register with university email, Student ID and course | See only the cases assigned to them, with counts by status | Overview of workload, unassigned cases, locked accounts, failed logins and access denials |
| Submit a request (category, subject, description) with explicit consent | Open a case with full history and student details | View, filter and search all cases |
| Track own requests: status, caseworker, dates, messages | Change status (New, In Progress, Awaiting Student, Closed) with a message to the student | Assign and reassign cases to active caseworkers |
| Reply to the support team (a reply to an Awaiting Student case moves it back to In Progress) | Add internal staff notes that students never see | Archive closed cases (read-only, kept for the retention period) |
| "My data" page and JSON download (UK GDPR right of access) | | Create accounts (one-time password, forced change), change staff/admin roles, deactivate, unlock, reset passwords |
| Change own password | Change own password | Review the audit log and verify its integrity |

Every important action (login, failed login, lockout, case created, viewed, updated, assigned, archived,
note added, role changed, access denied and more) is written to a tamper-evident audit log.

## 2. Security considerations

| Threat (STRIDE) | Control | Where |
|---|---|---|
| Password guessing (S) | bcrypt (cost 12), password policy (12 to 64 characters, block list, no personal details), lockout after 5 failures for 15 minutes, rate limiting, one generic error message, equal timing for unknown emails | `app/security/passwords.py`, `app/auth/routes.py` |
| Session hijacking or fixation (S) | Session cleared and renewed at login, 15 minute idle and 8 hour absolute timeout, HttpOnly + Secure + SameSite=Lax cookies, `session_version` ends old sessions after password/role/status changes | `app/__init__.py`, `app/models/users.py`, `app/config.py` |
| CSRF (S, T) | CSRF token on every POST form (Flask-WTF), logout by POST | `app/extensions.py`, templates |
| SQL injection (T) | Only parameterised queries in the repository layer | `app/models/`, `app/audit.py` |
| Parameter tampering (T) | Owner, timestamps and status rules set on the server; allow-lists for status, category and role | `app/models/cases.py`, `app/forms/` |
| Repudiation and log tampering (R) | Separate `audit.db`, append-only triggers, HMAC-SHA256 hash chain, integrity check | `app/audit.py`, `app/schema/audit.sql` |
| IDOR, students reading other cases (I) | Object-level check on every case route; students get 404, staff get 403; attempts audited | `app/security/permissions.py` |
| Internal notes leaking (I) | Notes stored in a separate table and loaded only by staff/admin code | `app/views.py`, `app/models/cases.py` |
| Stolen database file (I) | Fernet (MultiFernet) encryption of subjects, descriptions, messages and notes; keys from the environment; key rotation command; three separate databases | `app/security/crypto.py`, `app/db.py` |
| Stored XSS and clickjacking (I, E) | Jinja2 auto-escaping, Content Security Policy with no inline scripts, X-Frame-Options DENY, nosniff, Referrer-Policy, Permissions-Policy, HSTS in production (flask-talisman) | `app/extensions.py` |
| Information leakage (I) | Generic error pages, debug always off, `Cache-Control: no-store` on private pages | `app/__init__.py` |
| Flooding (D) | Flask-Limiter on login and registration, 64 KB request limit, pagination | `app/auth/routes.py`, `app/config.py` |
| Privilege escalation (E) | `@role_required` on every route, role never taken from the request, admins cannot change or deactivate themselves, last admin protected | `app/security/decorators.py`, `app/admin/routes.py` |
| Secrets exposure | Secrets only in environment variables or a git-ignored `.env`; the app refuses to start with missing or weak secrets | `app/config.py`, `scripts/generate_keys.py` |

Known limitations and residual risks (for example no multi-factor authentication yet) are discussed
openly in `docs/07_Evaluation_Report.md`.

## 3. Quick start (local, for marking)

Requirements: Python 3.12. Commands are the same on Windows (use `.venv\Scripts\activate`) and Linux/macOS.

```bash
python -m venv .venv
.venv\Scripts\activate                      # Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt
python scripts/generate_keys.py             # creates .env with fresh random keys
flask --app wsgi init-db                    # creates instance/identity.db, cases.db, audit.db
flask --app wsgi seed-demo                  # loads synthetic demo users and cases
flask --app wsgi run                        # open http://127.0.0.1:5000
```

### Demo accounts (synthetic data, development only)

| Role | Email | Password |
|---|---|---|
| Administrator | `admin@example.ac.uk` | `Harbour-Lantern-Seven-42` |
| Support staff | `kiran.rao@example.ac.uk` | `Orchard-Copper-Violin-18` |
| Support staff | `lee.park@example.ac.uk` | `Orchard-Copper-Violin-18` |
| Student | `asha.verma@student.example.ac.uk` | `Meadow-River-Pencil-93` |
| Student | `ben.cole@student.example.ac.uk` | `Meadow-River-Pencil-93` |
| Student | `chen.wei@student.example.ac.uk` | `Meadow-River-Pencil-93` |

All names, emails, Student IDs and case stories are invented. `seed-demo` refuses to run with the
production configuration, so these passwords can never exist on a live system.

Things to try: log in as Asha and change the case number in the address bar to `3` (Ben's case) to see
the "Page not found" response; enter a wrong password five times for Lee to see the lockout; log in as
the administrator and use **Audit log > Verify integrity**.

## 4. Running the tests and scans

```bash
python -m playwright install chromium                      # once, for the browser tests
python -m pytest                                            # all 220 tests
python -m pytest -m "not e2e"                               # skip the browser tests
python -m pytest --cov=app --cov-branch --cov-report=term-missing
bandit -r app scripts serve.py wsgi.py
pip-audit -r requirements.txt
python scripts/capture_screenshots.py                       # regenerates docs/screenshots
```

| Folder | Tests |
|---|---|
| `tests/unit/` | 91 unit tests (hashing, policy, encryption, audit chain, workflow rules, permissions, forms, configuration, repositories) |
| `tests/integration/` | 34 tests of routes, workflows, admin tools and CLI with real temporary databases |
| `tests/security/` | 88 STRIDE tests, one file per category |
| `tests/e2e/` | 7 Playwright journeys in headless Chromium with CSRF switched on |

## 5. Administration commands

| Command | Purpose |
|---|---|
| `flask --app wsgi init-db` | Create the three databases (safe to repeat) |
| `flask --app wsgi create-admin` | Create the first administrator (hidden password prompt) |
| `flask --app wsgi seed-demo` | Load synthetic demo data (not allowed in production) |
| `flask --app wsgi rotate-key` | Re-encrypt all encrypted fields with the first key in `FIELD_ENCRYPTION_KEYS` |
| `flask --app wsgi verify-audit` | Check the audit hash chain (exit code 1 if broken) |
| `flask --app wsgi purge-archived [--days N]` | Delete archived cases older than the retention period (audited) |

Production deployment (Waitress behind an HTTPS reverse proxy, secrets, backups, scheduled jobs) is
described in `docs/06_Deployment_Guide.md`.

## 6. Project structure

```
app/
  __init__.py        application factory, session hooks, error pages
  config.py          production / development / testing settings and start-up checks
  extensions.py      Flask-Login, CSRFProtect, Flask-Limiter, CSP and other header settings
  constants.py       allow-lists: roles, categories, statuses, audit actions
  db.py              connections to the three databases
  audit.py           append-only HMAC-chained audit service
  cli.py             administration commands
  views.py           shared data for the staff/admin case page
  security/          passwords, crypto, decorators (RBAC), permissions (IDOR), redirects
  models/            users.py and cases.py repositories (the only place with SQL)
  forms/             WTForms classes
  auth/ main/ student/ staff/ casework/ admin/   blueprints
  schema/            identity.sql, cases.sql, audit.sql
  templates/ static/ Jinja2 templates and the stylesheet (no JavaScript)
tests/               unit, integration, security (STRIDE) and e2e tests
scripts/             generate_keys.py, capture_screenshots.py, create_github_issues.sh
docs/                SSDLC documents, diagrams, screenshots and test evidence
serve.py             production server (Waitress)
wsgi.py              entry point for the flask command and WSGI servers
```

## 7. Documentation (SSDLC)

| Stage | Document |
|---|---|
| Requirements analysis | `docs/01_Requirements_Specification.md` (stakeholders, use cases, user stories, FR/SR/ER, data classification, traceability matrix) |
| Planning | `docs/02_Project_Plan_and_Risk_Assessment.md` and `docs/issue_tracker.md` |
| Design | `docs/03_Design_Document.md` and `docs/diagrams/` (architecture, workflow, use case, ER, DFD with trust boundaries; draw.io sources and PNGs) |
| Testing | `docs/04_Test_Plan.md`, `docs/05_Test_Report.md`, `docs/evidence/`, `docs/screenshots/` |
| Deployment | `docs/06_Deployment_Guide.md` |
| Evaluation and maintenance | `docs/07_Evaluation_Report.md` |
| AI use statement | Submitted separately on Moodle (not kept in this repository) |
| Submission checklist | `docs/00_Submission_Checklist.md` |

## 8. Version control

Development used `main` (releases), `develop` (integration) and short-lived `feature/` and `fix/`
branches merged with `--no-ff` merge commits, so each feature is visible in the history
(`git log --graph --oneline --all`). Work items are listed in `docs/issue_tracker.md`;
`scripts/create_github_issues.sh` creates them as GitHub issues after the repository is pushed.
