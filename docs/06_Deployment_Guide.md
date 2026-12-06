# Deployment Guide

**Project:** Student Support Case Management System (SSCMS)
**Author:** NENAVATH NITHIN CHANDRA PRASAD (Student ID 2612567)
**SSDLC stage:** Deployment and Maintenance
**Version:** 1.0

---

This guide explains how to install SSCMS securely, for local marking and for a production server.
The production steps in Sections 3 to 6 were checked on 6 December 2026: the app was started with
the production configuration under Waitress, requests were sent with and without reverse proxy
headers, and the responses were inspected (end of Section 6).

## 1. Requirements

| Item | Requirement |
|---|---|
| Python | 3.12 (tested with 3.12.9) |
| Operating system | Windows 10/11 or Server 2019+, or a current Linux distribution |
| Reverse proxy (production) | nginx, Caddy or IIS with a valid TLS certificate |
| Disk | About 50 MB for code and libraries, plus the three database files |
| Browser for end-to-end tests | Chromium installed through Playwright (development only) |

## 2. Local installation (for marking and development)

```bash
git clone <repository-url> student-support-cms
cd student-support-cms
python -m venv .venv
# Windows:  .venv\Scripts\activate        Linux/macOS:  source .venv/bin/activate
pip install -r requirements-dev.txt
python -m playwright install chromium      # only needed for the end-to-end tests

python scripts/generate_keys.py            # creates .env with random keys (never overwrites)
flask --app wsgi init-db                   # creates instance/identity.db, cases.db, audit.db
flask --app wsgi seed-demo                 # synthetic demo users and cases (refused in production)
flask --app wsgi run                       # http://127.0.0.1:5000
```

`scripts/generate_keys.py` writes `FLASK_CONFIG=development`, so cookies work over plain
`http://127.0.0.1`. Debug mode stays off. The demo accounts are listed in the README.

Run the tests: `python -m pytest --cov=app --cov-branch` (or `python -m pytest -m "not e2e"` to skip
the browser tests).

## 3. Production installation

### 3.1 Create a service account and folders

Run the application as a dedicated, unprivileged account (for example `sscms`), never as root or
Administrator. Only this account may read the data folder and the secrets.

```bash
# Linux example
sudo useradd --system --home /opt/sscms --shell /usr/sbin/nologin sscms
sudo mkdir -p /opt/sscms /var/lib/sscms /var/log/sscms
sudo chown -R sscms:sscms /opt/sscms /var/lib/sscms /var/log/sscms
sudo chmod 700 /var/lib/sscms /var/log/sscms
```

On Windows, create a local service user and restrict the data folder with
`icacls D:\sscms-data /inheritance:r /grant:r sscms:(OI)(CI)F`.

### 3.2 Install the code

```bash
cd /opt/sscms
git clone <repository-url> app && cd app
python3.12 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt            # runtime only, no test tools in production
pip-audit -r requirements.txt              # confirm no known vulnerabilities before go-live
```

### 3.3 Generate and store the secrets

```bash
python scripts/generate_keys.py --print
```

This prints three values made by the operating system's secure random generator:
`SECRET_KEY`, `AUDIT_HMAC_KEY` and `FIELD_ENCRYPTION_KEYS`.

- Store them in the service manager's environment or a secrets store (for example systemd
  `EnvironmentFile` with mode 600, Windows service environment, HashiCorp Vault, or a cloud
  key vault), not in the code and not in Git.
- **Keep an offline, access-controlled backup of `FIELD_ENCRYPTION_KEYS` and `AUDIT_HMAC_KEY`.**
  Without the encryption key, encrypted case text cannot be recovered. Without the HMAC key, the
  audit chain cannot be verified.
- Store the keys separately from the database backups, so one stolen backup does not contain both.

The production configuration refuses to start if any secret is missing, shorter than 32 characters
or not a valid Fernet key (checked: `SECRET_KEY=short` stops start-up with a `ConfigError`).

### 3.4 Environment variables

| Variable | Production value | Purpose |
|---|---|---|
| `FLASK_CONFIG` | `production` (also the default) | Secure cookies, HTTPS redirect, HSTS, debug off |
| `SECRET_KEY` | 48+ random characters | Signs session cookies |
| `AUDIT_HMAC_KEY` | 48+ random characters | Keys the audit hash chain |
| `FIELD_ENCRYPTION_KEYS` | One or more Fernet keys, comma separated, newest first | Encrypts case text |
| `SSCMS_DATA_DIR` | `/var/lib/sscms` | Folder for the three database files |
| `LOG_DIR` | `/var/log/sscms` | Rotating application log |
| `BEHIND_PROXY` | `1` | Trust one reverse proxy hop for client IP and HTTPS |
| `TRUSTED_PROXY` | Address of the proxy as seen by the app (default `127.0.0.1`) | Waitress only accepts forwarded headers from this address |
| `STUDENT_EMAIL_DOMAIN` | For example `student.example.ac.uk` | Only university emails may register |
| `RETENTION_DAYS` | Set by the university records policy (default 2190, six years) | Used by `purge-archived` |
| `RATELIMIT_STORAGE_URI` | `memory://` with one Waitress process; `redis://...` if several processes are used | Shared counters for rate limiting |

### 3.5 Create the databases and the first administrator

```bash
export FLASK_CONFIG=production   # plus the variables above
flask --app wsgi init-db
flask --app wsgi create-admin --email it.admin@university.example --name "Service Manager"
# the password is asked twice with hidden input and checked against the password policy
flask --app wsgi verify-audit    # should report "Audit log OK"
```

Never run `seed-demo` in production (it refuses to run with the production configuration).

### 3.6 Start the application server

```bash
FLASK_CONFIG=production BEHIND_PROXY=1 python serve.py
```

`serve.py` starts Waitress on `127.0.0.1:8000` with 8 threads, a 1 MB body limit and no server
banner. It listens only on the loopback address, so it cannot be reached without the proxy.
When `BEHIND_PROXY` is set it trusts `X-Forwarded-For`, `X-Forwarded-Proto` and `X-Forwarded-Host`
only from `TRUSTED_PROXY`.

Example systemd unit (`/etc/systemd/system/sscms.service`):

```ini
[Unit]
Description=Student Support Case Management System
After=network.target

[Service]
User=sscms
WorkingDirectory=/opt/sscms/app
EnvironmentFile=/etc/sscms/sscms.env
ExecStart=/opt/sscms/app/.venv/bin/python serve.py
Restart=on-failure
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=full

[Install]
WantedBy=multi-user.target
```

On Windows Server, run `serve.py` as a service (for example with the Windows Service Wrapper or
NSSM) under the `sscms` account, with the environment variables set on the service.

### 3.7 Reverse proxy with TLS

Example nginx server block:

```nginx
server {
    listen 443 ssl http2;
    server_name support.university.example;

    ssl_certificate     /etc/ssl/certs/support.pem;
    ssl_certificate_key /etc/ssl/private/support.key;
    ssl_protocols TLSv1.2 TLSv1.3;

    client_max_body_size 1m;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host              $host;
        proxy_set_header X-Forwarded-For   $remote_addr;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Host  $host;
    }
}

server {
    listen 80;
    server_name support.university.example;
    return 301 https://$host$request_uri;
}
```

The application itself sends HSTS (one year), the Content Security Policy and the other security
headers, so they do not need to be added in nginx.

## 4. Operations and maintenance

### 4.1 Backups

Back up the three database files with SQLite's online backup so a copy is consistent even while the
app is running:

```bash
for db in identity cases audit; do
  sqlite3 /var/lib/sscms/$db.db ".backup '/backup/sscms/$db-$(date +%F).db'"
done
```

- Encrypt the backup volume and restrict access to it. Case text is already encrypted inside
  `cases.db`, but `identity.db` holds personal data and password hashes, and `audit.db` holds IP addresses.
- Keep backups for the period set in the records policy, and test a restore at least once a term
  (UK GDPR Article 32(1)(c): ability to restore availability in a timely manner).

### 4.2 Scheduled jobs

| Job | Command | Suggested schedule | Why |
|---|---|---|---|
| Audit integrity check | `flask --app wsgi verify-audit` (exit code 1 on failure) | Daily, alert on failure | Detects direct edits or deletions in `audit.db` |
| Retention purge | `flask --app wsgi purge-archived --yes` | Monthly | Storage limitation; each removal is audited |
| Dependency audit | `pip-audit -r requirements.txt` | Weekly | Finds newly published vulnerabilities |
| Backups | Section 4.1 | Daily | Availability |

Record the last hash printed by `verify-audit` outside the server (for example in the IT ticket system).
If someone later removes rows from the end of the log, the stored hash will no longer match.

### 4.3 Monitoring

- `logs/app.log` (rotating, 1 MB x 5) contains technical errors only. Lines starting
  `AUDIT WRITE FAILED` are written at CRITICAL level if the audit database is unavailable; forward
  these to the monitoring system as alerts.
- The admin overview shows failed logins, locked accounts and access-denied events for the last
  24 hours. A rise in access-denied events can mean someone is probing case numbers.

### 4.4 Rotating the encryption key

1. Generate a new key: `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`.
2. Put it **first** in `FIELD_ENCRYPTION_KEYS`, keeping the old key after it, and restart the app.
3. Run `flask --app wsgi rotate-key`. It re-encrypts every encrypted field in one transaction and audits the rotation.
4. When the command succeeds, remove the old key from the variable and restart again.

### 4.5 Patching and upgrades

1. Update the pinned version in `requirements.txt` on a `fix/` branch.
2. Run the full test suite, Bandit and pip-audit.
3. Merge to `develop`, then `main`, and deploy the tagged release.

### 4.6 Incident response (short form)

1. If an account is suspected to be compromised: deactivate it (this ends its sessions at once) and reset the password.
2. If a database file or backup may have been copied: rotate `FIELD_ENCRYPTION_KEYS`, change `SECRET_KEY`
   (this signs everyone out) and run `verify-audit`.
3. Inform the Data Protection Officer at once. Unless a personal data breach is unlikely to result in a
   risk to people, it must be notified to the regulator (the Information Commission, formerly the
   Information Commissioner's Office) within 72 hours of becoming aware of it (UK GDPR Article 33(1)).

## 5. Containerisation

A Dockerfile is not included in version 1.0. Docker was not available on the development machine, so
a container image could not be built and tested, and the project rule is not to ship untested
deployment files. The application is container-ready: it reads all settings from environment variables,
writes data only to `SSCMS_DATA_DIR` and logs to `LOG_DIR`, and serves with Waitress. A future image
should run as a non-root user, mount the data folder as a volume, and take secrets from the container
platform's secret store.

## 6. Go-live checklist

| Check | How |
|---|---|
| `FLASK_CONFIG=production` and debug off | Start-up log; `/does-not-exist` shows the generic 404 page |
| Secrets come from the environment, not from a file in the repository | `git status` clean; `.env` absent on the server |
| HTTPS works and HTTP redirects | Browse to `http://`; expect a redirect to `https://` |
| Security headers present | Browser developer tools: CSP, HSTS, X-Frame-Options DENY, nosniff |
| Data and log folders readable only by the service account | `ls -l` / `icacls` |
| First administrator created; no demo accounts | Admin user list |
| `verify-audit` passes and the scheduled jobs exist | Command output; scheduler |
| Backup and restore tested | Restore to a test machine |
| pip-audit clean | Command output |

### Verification carried out for this guide

| Request | Result |
|---|---|
| Production config with `SECRET_KEY=short` | Start-up refused with `ConfigError` |
| `init-db`, `create-admin`, `verify-audit` under production config | Databases created; admin created; "Audit log OK: 1 entries verified" |
| Direct `http://127.0.0.1:8767/auth/login` to Waitress | 302 redirect to `https://` |
| Same request with `X-Forwarded-Proto: https` and `X-Forwarded-For` from the trusted proxy | 200 OK with `Strict-Transport-Security: max-age=31536000; includeSubDomains`, CSP and the other headers |

The last check found a real defect: Waitress removes forwarded headers unless the sender is a trusted
proxy, so the app could not see that requests were HTTPS. `serve.py` was fixed to trust only
`TRUSTED_PROXY` (commit `10bd5ef`).
