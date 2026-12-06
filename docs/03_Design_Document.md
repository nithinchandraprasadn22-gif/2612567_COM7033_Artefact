# Design Document

**Project:** Student Support Case Management System (SSCMS)
**Author:** NENAVATH NITHIN CHANDRA PRASAD (Student ID 2612567)
**SSDLC stage:** Design
**Version:** 1.0

---

## 1. Design goals

The design turns the requirements into a structure where security is part of every layer, not
added later. Four goals guided every decision:

1. **Need-to-know access.** A student sees only their own cases; a caseworker sees only cases
   assigned to them; internal staff notes never reach a student.
2. **Defence in depth.** No single control is trusted alone. For example, case text is protected
   by authentication, role checks, object-level checks, encryption at rest and output encoding.
3. **Accountability.** Every important action leaves a tamper-evident record.
4. **Simplicity.** Standard, peer-reviewed libraries are used instead of custom security code
   (economy of mechanism, open design).

## 2. Architecture

### 2.1 Layered architecture

The application uses the **layered (tiered) architecture** taught in the module. Each layer has
its own controls, so a failure in one layer is contained by the next.

![Figure 1: Layered architecture with trust boundaries](diagrams/architecture_diagram.png)

*Figure 1: Layered architecture and trust boundaries (draw.io source: `diagrams/architecture_diagram.drawio`).*

| Layer | Components in SSCMS | Key security controls |
|---|---|---|
| Presentation (browser, Jinja2 templates, CSS) | Login, registration, dashboards, case pages | HTTPS, CSRF tokens, auto-escaping, Content Security Policy, no inline JavaScript, `Cache-Control: no-store` on private pages |
| Application (Flask blueprints and services) | `auth`, `student`, `staff`, `admin`, `main` blueprints; `security`, `audit`, `models` modules | Authentication (Flask-Login), RBAC decorators, object-level checks, server-side validation (WTForms), rate limiting, session timeout, safe redirects |
| Data (three SQLite databases) | `identity.db`, `cases.db`, `audit.db` | Parameterised queries, CHECK constraints, field encryption (Fernet), append-only audit triggers, HMAC hash chain |
| Infrastructure (host and network) | Reverse proxy (TLS), Waitress WSGI server, file system, environment variables | TLS 1.2+, HSTS, file permissions on database and key files, secrets in environment, patching |

### 2.2 Module structure (modular design)

The code follows the modular design taught in Week 8: each module has one job and a clear
interface, so it can be tested and secured on its own.

```
app/
  __init__.py         application factory: config, extensions, hooks, error handlers
  config.py           Development, Testing and Production settings; startup checks
  extensions.py       Flask-Login, CSRFProtect, Limiter, Talisman instances
  constants.py        roles, categories, statuses, audit action names (allow-lists)
  db.py               connections to the three databases, schema creation
  audit.py            append-only, hash-chained audit service
  cli.py              admin commands (init-db, create-admin, seed-demo, rotate-key, ...)
  security/
    passwords.py      bcrypt hashing and password policy
    crypto.py         Fernet / MultiFernet field encryption and key rotation
    decorators.py     role_required decorator (RBAC)
    permissions.py    object-level checks for cases (IDOR protection)
    redirects.py      safe redirect check
  models/
    users.py          user entity and identity repository (identity.db)
    cases.py          case, history and note repository (cases.db) and status rules
  forms/              WTForms classes with validation rules
  auth/ main/ student/ staff/ admin/   blueprints (routes only, no SQL)
  templates/ static/  Jinja2 templates and the custom stylesheet
```

Routes never contain SQL. They call repository functions in `models/`, which are the only
place that talks to the databases. This keeps all queries parameterised in one reviewed place
and makes it simple to swap SQLite for another database later.

### 2.3 Request flow

1. The browser sends an HTTPS request to the reverse proxy, which forwards it to Waitress.
2. Flask-Talisman and Flask-Limiter run first (headers, HTTPS, rate limits).
3. A `before_request` hook reloads the user, checks the session idle and absolute timeouts,
   logs out deactivated users and forces a password change if one is required.
4. CSRFProtect checks the token on every POST.
5. The route's `@role_required` decorator checks the role (deny by default).
6. For case routes, `load_case_for(user, case_id)` checks ownership or assignment.
7. The form is validated; the repository runs parameterised SQL; sensitive fields are encrypted
   before they leave the application layer.
8. `record_event()` writes the audit entry; the template renders with auto-escaping.

## 3. Use case model

![Figure 2: UML use case diagram](diagrams/use_case_diagram.png)

*Figure 2: UML use case diagram (source: `diagrams/use_case_diagram.drawio`).*

Actors are Student, Staff and Administrator. The
use cases UC-01 to UC-10 are described in the Requirements Specification, Section 4. "Log in" is
included by every other use case, and "Record audit event" is included by every use case that
changes or reads case data.

## 4. Workflow design (case lifecycle)

![Figure 3: Case lifecycle workflow](diagrams/workflow_diagram.png)

*Figure 3: Case lifecycle workflow in swimlanes (source: `diagrams/workflow_diagram.drawio`).*

A case moves through a fixed set of states. Only the transitions below are accepted; anything
else is rejected by `app/models/cases.py`, so a tampered form cannot push a case into an invalid
state.

| From | Allowed to | Who |
|---|---|---|
| (new request) | New | Student |
| New | In Progress, Awaiting Student, Closed | Assigned staff, Admin |
| In Progress | Awaiting Student, Closed | Assigned staff, Admin |
| Awaiting Student | In Progress, Closed | Assigned staff, Admin; a student reply moves it to In Progress automatically |
| Closed | In Progress (re-open) | Assigned staff, Admin |
| Closed | Archived (read-only) | Admin only |

Archived cases cannot be changed by anyone. They are kept until the retention period ends and
are then removed with `flask purge-archived` (storage limitation).

## 5. Database design

### 5.1 Why three separate databases

The scenario asks for separate databases. The module (Week 4 example 4 and Week 8) explains that
one database is a single point of failure, and that segregating sensitive data limits the impact
of a breach. SSCMS therefore uses three SQLite files:

| Database | Holds | Why separate |
|---|---|---|
| `identity.db` | User accounts, roles, password hashes, lockout data | Credentials are the highest-value target. Keeping them apart means an injection bug in case code cannot read password hashes, and the file can have its own backup and permission policy. |
| `cases.db` | Cases, case history, internal notes | Business data with special category content. Sensitive text is encrypted inside the file as a second layer. |
| `audit.db` | Audit log only | Logs must survive even if case data is corrupted, and must be protected from the people whose actions they record (separation of duties). Triggers make the table append-only. |

**Why SQLite rather than MongoDB:** both are taught in the module. The data here is structured,
relational (users, cases, history, notes) and needs transactions and constraints (for example
CHECK on status values), which suit a relational database. SQLite needs no server, so the marker
can run the system from the README in minutes. MongoDB was considered for the audit log because
of its flexible documents, but it would add a network service, credentials and another attack
surface for little benefit at this scale.

**Scalability:** the repository layer hides SQL from the routes, and each database is reached
through its own connection function. Moving to PostgreSQL (one database per service, or one
server with three schemas and separate database users for least privilege) would change only
`db.py` and the SQL in `models/`. Indexes are created on every column used for filtering
(student, assigned staff, status, archive flag, audit action and time). Lists are paginated.

### 5.2 Entity relationship model

![Figure 4: Entity relationship diagram](diagrams/er_diagram.png)

*Figure 4: Entity relationship diagram across the three databases (source: `diagrams/er_diagram.drawio`).*

| Entity | Database | Key attributes | Relationships |
|---|---|---|---|
| USER | identity | `id` PK, `email` UNIQUE, `role`, `student_number` UNIQUE, `course`, `password_hash`, `is_active`, `failed_login_count`, `locked_until`, `session_version`, `must_change_password` | One student USER submits many CASEs; one staff USER is assigned many CASEs |
| CASE | cases | `id` PK, `reference` UNIQUE, `student_user_id`, `category`, `subject_enc`, `description_enc`, `status`, `assigned_staff_id`, `consent_at`, `created_at`, `updated_at`, `is_archived`, `archived_at`, `archived_by` | Has many CASE_UPDATEs and INTERNAL_NOTEs |
| CASE_UPDATE | cases | `id` PK, `case_id` FK, `actor_user_id`, `event_type`, `old_value`, `new_value`, `message_enc`, `visible_to_student`, `created_at` | Belongs to one CASE; written by one USER |
| INTERNAL_NOTE | cases | `id` PK, `case_id` FK, `author_user_id`, `note_enc`, `created_at` | Belongs to one CASE; written by one staff or admin USER |
| AUDIT_EVENT | audit | `id` PK, `occurred_at`, `actor_user_id`, `actor_email`, `actor_role`, `action`, `target_type`, `target_id`, `outcome`, `ip_address`, `details`, `prev_hash`, `entry_hash` UNIQUE | References USER and CASE by ID only |

**Mapping to the scenario dataset**

| Scenario attribute | Column |
|---|---|
| Student ID | `users.student_number` |
| Student Name | `users.full_name` |
| Course | `users.course` |
| Support Request ID | `cases.reference` (for example `SSC-2026-00001`) and internal `cases.id` |
| Support Category | `cases.category` |
| Support Request Description | `cases.description_enc` (encrypted) |
| Submission Date | `cases.created_at` |
| Case Status | `cases.status` |
| Internal Staff Notes | `internal_notes.note_enc` (encrypted, separate table) |
| Last Updated Date | `cases.updated_at` |
| Assigned Support | `cases.assigned_staff_id` |

**Design choices that support security**

- **Internal notes in their own table.** Students' queries never touch `internal_notes`, so a
  template mistake cannot leak a note that was never loaded (SR-07).
- **Case history in `case_updates`** with a `visible_to_student` flag. Status changes and
  messages form an immutable timeline that supports accountability (BR-8).
- **CHECK constraints** on `role`, `status`, `category`, `event_type` and the rule "only a Closed
  case can be archived" mean the database rejects invalid values even if application code is wrong.
- **No hard delete of users.** Accounts are deactivated, so history and audit references stay
  valid (integrity and accountability).
- **Cross-database references.** SQLite cannot enforce a foreign key across two files. The
  application enforces them: the student ID on a case is always taken from the logged-in session,
  and assigned staff IDs are checked against active staff before saving. This is a known trade-off
  of segregation and is recorded in the Evaluation Report.
- **Timestamps in UTC** (ISO 8601) and set only by the server. They are displayed in UK time.

### 5.3 Encryption design

| Item | Decision | Reason |
|---|---|---|
| Algorithm | Fernet from the `cryptography` library (AES-128-CBC with HMAC-SHA256, random IV, timestamp) | Taught in the module; authenticated, so tampered ciphertext is detected; hard to misuse |
| Fields encrypted | Case subject, description, case messages, internal notes | These hold free text that can contain special category data |
| Fields not encrypted | Status, category, dates, IDs | Needed for filtering, sorting and counts in SQL; protected by access control (residual risk R-12) |
| Key storage | `FIELD_ENCRYPTION_KEYS` environment variable (comma-separated list), never in code or Git | Keys must live apart from the data they protect |
| Key rotation | `MultiFernet`: first key encrypts, all keys decrypt; `flask rotate-key` re-encrypts every field with the first key | Allows a leaked or old key to be retired without data loss |
| Passwords | bcrypt with cost 12 (hashing, not encryption) | One-way, salted, slow; taught in the module |
| Audit chain | HMAC-SHA256 with a separate `AUDIT_HMAC_KEY` | Someone who edits `audit.db` cannot rebuild valid hashes without the key |

## 6. Threat model

### 6.1 Data flow diagram and trust boundaries

![Figure 5: Level 1 data flow diagram with trust boundaries](diagrams/dfd_trust_boundaries.png)

*Figure 5: Level 1 data flow diagram with trust boundaries TB-1 to TB-4 (source: `diagrams/dfd_trust_boundaries.drawio`).*

| Boundary | Between | What crosses it | Controls at the boundary |
|---|---|---|---|
| **TB-1 Internet / browser boundary** | User's browser and the reverse proxy / Flask app | HTTP requests, form data, cookies, URL parameters | TLS, rate limiting, CSRF tokens, session checks, input validation, security headers |
| **TB-2 Privilege boundary (inside the application)** | Student area, staff area and admin area | Calls to role-specific routes | `@role_required`, object-level checks, server-set role and owner |
| **TB-3 Application to data storage boundary** | Application logic and the three SQLite files | SQL statements and results | Parameterised queries only, encryption before storage, separate connections per database, triggers |
| **TB-4 Application to secrets boundary** | Application and environment / `.env` | Secret key, encryption keys, HMAC key | Loaded at startup only, never logged, never sent to templates |

All data that crosses TB-1 is treated as untrusted. Nothing from the browser is trusted for
identity, role, ownership, timestamps or status rules.

### 6.2 STRIDE per element

STRIDE was applied to each element of the DFD, following the module steps (assets, DFD, STRIDE,
likelihood and impact, requirements). Threat IDs match the Requirements Specification.

| DFD element | S | T | R | I | D | E |
|---|---|---|---|---|---|---|
| E1 Student browser (external entity) | T-01, T-02 | | T-07 | | | |
| E2 Staff / Admin browser (external entity) | T-01, T-02, T-03 | | T-07 | | | T-22 |
| P1 Authenticate and check session | T-01 | | T-07 | T-13 | T-16, T-18 | T-20, T-23 |
| P2 Case management process (includes admin assignment and archive) | T-03 | T-05 | T-07 | T-09, T-10, T-12, T-15 | T-17 | T-21 |
| P3 Account and role management process | T-03 | T-05 | T-07 | | T-19 | T-21 |
| P4 Audit service | | T-06 | T-08 | T-14 | | |
| P5 Maintenance commands (CLI) | T-01 | T-06 | T-07 | T-11 | | T-24 |
| D1 identity.db | | T-04 | | T-11 | | |
| D2 cases.db | | T-04, T-06 | | T-11 | | |
| D3 audit.db | | T-06 | T-08 | T-14 | | |
| D4 Environment / .env keys | | T-06 | | T-11 | | |
| DF Browser to app (crosses TB-1) | | T-04 | | T-02 | T-16 | |
| Third-party libraries | | | | | | T-24 |

### 6.3 Threats and mitigations

Mitigations follow the OWASP Cheat Sheet Series for session management (session ID renewed at login,
server-side idle and absolute timeouts), CSRF (synchronizer token pattern) and IDOR (an object-level
check on every request, with the same 404 when existence is sensitive) (OWASP Cheat Sheet Series, n.d.-a;
n.d.-b; n.d.-c). Access control gets the most layers because OWASP Top 10:2025 ranks Broken
Access Control, which now includes IDOR and CSRF, as the first risk (OWASP, 2025).

| Threat | Mitigation in the design | Requirement |
|---|---|---|
| T-01 Password guessing | bcrypt cost 12; policy; 5-attempt lockout for 15 minutes; 10 login attempts per minute per address; same error message for all failures; dummy hash check for unknown emails to keep timing similar | SR-01, SR-02, SR-03 |
| T-02 Session hijack / fixation | Session cleared and recreated at login; Flask-Login strong session protection; 15 minute idle and 8 hour absolute timeout; HttpOnly, SameSite=Lax, Secure cookies; HTTPS; `session_version` so password or role changes end old sessions | SR-04, SR-17 |
| T-03 CSRF | CSRFProtect on all POST requests, logout by POST, SameSite cookie | SR-08 |
| T-04 SQL injection | Only parameterised queries; dynamic filters use fixed SQL with optional parameters (`:status IS NULL OR status = :status`); `IN` lists use `json_each(?)` | SR-10 |
| T-05 Parameter tampering | Owner from session; status allow-list and transition rules; staff IDs checked; archived cases read-only | SR-05, SR-06, SR-09 |
| T-06 Data or log tampering | Fernet detects changed ciphertext; audit triggers block UPDATE/DELETE; HMAC chain detects edits | SR-11, SR-13 |
| T-07 Repudiation | Audit event with actor, role, time, IP, target and outcome for every important action | SR-13 |
| T-08 Log deletion | Separate audit database; append-only triggers; integrity check from the admin page and CLI | SR-13 |
| T-09 IDOR | `load_case_for()` checks ownership on every case route; students get 404, staff get 403; attempt is logged | SR-06 |
| T-10 Notes leak | Notes table never queried for students; student templates have no notes section; export excludes notes | SR-07 |
| T-11 Stolen database | Field encryption, keys outside the files, separate databases | SR-11, SR-12 |
| T-12 Stored XSS | Server validation, Jinja2 auto-escaping (no `|safe` on user data), CSP `script-src 'self'` with no inline scripts | SR-09, SR-14 |
| T-13 Information leakage | Generic errors; custom error pages; debug off in production | SR-15 |
| T-14 Sensitive data in logs | Audit details store only IDs and field names | SR-13 |
| T-15 Staff browsing | Staff limited to assigned cases; denials logged and visible to admin | SR-06 |
| T-16 Flooding | Flask-Limiter on login and registration plus a default limit | SR-03 |
| T-17 Large input | 64 KB request limit, field length limits, pagination | SR-20 |
| T-18 Malicious lockout | Lock expires; admin unlock; per-address rate limit slows the attacker | SR-02 |
| T-19 Admin lock-out | Admin cannot change own role or deactivate self; last admin protected | SR-21 |
| T-20 Registration escalation | Registration form has no role field; role set to Student in code | SR-05 |
| T-21 Direct URL access | `@role_required` on every non-public route | SR-05 |
| T-22 Clickjacking | `X-Frame-Options: DENY` and `frame-ancestors 'none'` | SR-14 |
| T-23 Open redirect | `next` accepted only if it is a local relative path | SR-19 |
| T-24 Vulnerable dependency | Pinned versions, pip-audit, Bandit | SR-18 |

## 7. Secure design principles applied

| OWASP principle (module Week 4) | Where it is applied |
|---|---|
| Least privilege | Three roles; staff see only assigned cases; students only own cases |
| Defence in depth | Auth + RBAC + object check + encryption + escaping + CSP for the same data |
| Fail securely | Unknown role or failed check means deny; decryption failure shows a placeholder, never raw data; generic error pages |
| Secure defaults | Production configuration is the default; debug off; Secure cookies; no "remember me" |
| Separation of duties | Students cannot create staff accounts; admins assign work but the audit log is append-only even for admins |
| Economy of mechanism | Standard libraries (Flask-Login, Flask-WTF, cryptography, bcrypt) instead of custom crypto |
| Complete mediation | Role and ownership are checked on every request, not only at login |
| Open design | Security does not depend on hidden URLs or secret case numbers; only on keys and checks |
| Least common mechanism | Separate databases and connections for identity, cases and audit |
| Psychological acceptability | Clear messages, a 15 minute timeout with a friendly notice, simple forms |

## 8. Security decisions and justification

| Decision | Alternatives considered | Reason for the choice |
|---|---|---|
| Flask-Login session cookies with `session_version` | JWT tokens | Server-rendered app; cookies with HttpOnly and SameSite are simpler and safer than tokens in browser storage; `session_version` lets the server end sessions after password or role changes |
| bcrypt cost 12 | Argon2id, PBKDF2 | bcrypt is taught in the module and widely supported. Argon2id is stronger against GPU attacks and is listed as an improvement |
| Fernet field encryption | Full database encryption (SQLCipher) | Fernet is pure Python and taught; it protects the most sensitive fields even if the file is copied. SQLCipher would also hide metadata but needs a compiled extension |
| Lockout plus rate limit | CAPTCHA | CAPTCHA needs a third-party service and harms accessibility; lockout and rate limit together give good protection |
| 404 for students on other cases | 403 | 404 does not confirm that the case exists |
| Append-only audit with HMAC chain | Plain log file | A file can be edited silently; the chain makes edits detectable and the triggers stop casual changes |
| No JavaScript | JavaScript framework | Lets the CSP block all inline and third-party scripts; the interface works without scripts |

## 9. User interface design

- One base layout with a header (service name, user name and role, navigation, logout button),
  a main area and a footer with the privacy notice link.
- Role-specific dashboards: students see their requests and a "New request" button; staff see a
  workload summary by status; admins see service-wide counts, unassigned cases, locked accounts and
  recent audit events.
- Colour-coded status badges with text labels (colour is never the only signal).
- Accessibility: labels for every input, error text linked with `aria-describedby`, a skip link,
  visible focus outlines, sufficient colour contrast and a layout that works on phones.
- Feedback: flash messages after every action ("Case SSC-2026-00004 submitted", "Status changed").
- Privacy cues: the request form explains who will see the information; students are told that
  staff may keep internal notes, in line with transparency.

## 10. Design-time checklist (module Week 4)

| Question | Answer |
|---|---|
| Where are the trust boundaries? | TB-1 browser, TB-2 roles, TB-3 storage, TB-4 secrets (Section 6.1) |
| Which components store sensitive data? | `cases.db` (encrypted fields), `identity.db` (hashes), `audit.db` (IP addresses) |
| What authentication occurs at each boundary? | Session check at TB-1; role and ownership checks at TB-2; only the repository layer can reach TB-3 |
| How is data protected in transit and at rest? | TLS and HSTS in transit; Fernet field encryption and file permissions at rest |
| How will failures be contained? | Separate databases; deny by default; generic errors; audit fallback to the application log |

## References

OWASP Cheat Sheet Series (n.d.-a) *Session Management Cheat Sheet*. Available at: https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html (Accessed: 6 December 2026).

OWASP Cheat Sheet Series (n.d.-b) *Cross-Site Request Forgery Prevention Cheat Sheet*. Available at: https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html (Accessed: 6 December 2026).

OWASP Cheat Sheet Series (n.d.-c) *Insecure Direct Object Reference Prevention Cheat Sheet*. Available at: https://cheatsheetseries.owasp.org/cheatsheets/Insecure_Direct_Object_Reference_Prevention_Cheat_Sheet.html (Accessed: 6 December 2026).

OWASP (2025) *OWASP Top 10:2025*. OWASP Foundation. Available at: https://top10.owasp.org/2025/ (Accessed: 6 December 2026).
