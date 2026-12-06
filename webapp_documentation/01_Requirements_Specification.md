# Requirements Specification

**Project:** Student Support Case Management System (SSCMS)
**Module:** COM7033 Secure Software Development, Assessment 1
**Author:** NENAVATH NITHIN CHANDRA PRASAD (Student ID 2612567)
**SSDLC stage:** Requirements Analysis
**Version:** 1.0

---

## 1. Purpose and scope

The university Student Support Service handles requests about wellbeing, academic support,
money, disability and accommodation. At present the service uses email and spreadsheets.
This causes three problems that the client has named: weak security, poor auditing and
inconsistent case handling. A spreadsheet that is shared by email can be copied, forwarded
or edited by anyone who has it, and there is no reliable record of who changed what.

SSCMS is a secure web application that replaces this process. Students submit and track
their own requests. Support staff work on the cases assigned to them. Administrators oversee
all cases, manage accounts and review the audit trail.

This document records what the system must do (functional requirements), how it must
protect data (security requirements), and the ethical and legal duties it must meet. Every
security requirement is traced back to a business need and a threat, and forward to a
mitigation and a test (Section 11). The method follows the module approach: identify
stakeholders, capture use cases and user stories, add acceptance criteria, apply STRIDE,
assess risk, and record the links in a Requirements Traceability Matrix (RTM).

**Out of scope for version 1.0:** email notifications, file attachments, multi-factor
authentication and integration with the university single sign-on. These are discussed as
improvements in the Evaluation Report.

## 2. Stakeholders and roles

### 2.1 Stakeholders

| ID | Stakeholder | Interest in the system | Main concern |
|---|---|---|---|
| SH-1 | Students | Ask for support and follow progress | Privacy of sensitive personal details, ease of use |
| SH-2 | Support staff (caseworkers) | Manage assigned cases and record notes | Clear workload, confidential notes, quick updates |
| SH-3 | Administrators (service managers) | Assign work, oversee all cases, manage accounts | Oversight, accountability, no lost cases |
| SH-4 | Data Protection Officer (DPO) | Legal compliance of personal data processing | UK GDPR, special category data, audit evidence |
| SH-5 | University IT Security team | Hosting, patching, incident response | Secure configuration, logs, dependency risk |
| SH-6 | Head of Student Support (client sponsor) | Replace email and spreadsheets | Reliable service, reputation, cost |

### 2.2 System roles and justification

| Role | Who | Why this role exists | Principle |
|---|---|---|---|
| **Student** | Any registered student | Must create and track only their own requests | Least privilege, need to know |
| **Staff** | Support caseworker | Must work only on cases assigned to them, including staff-only notes | Least privilege, separation of duties |
| **Administrator** | Service manager | Must assign work, view all cases, archive records, manage users and review the audit log | Oversight and accountability |

Three roles are enough to model the scenario. A separate "auditor" role was considered but not
added, because the client has a small team and the administrator already has oversight duties.
Students can only register as Student. Staff and administrator accounts can only be created by an
administrator, so nobody can give themselves a higher role (separation of duties).

## 3. Business requirements

These are derived from Scenario section 1 and describe what the service needs to achieve.

| ID | Business requirement | Source in scenario |
|---|---|---|
| BR-1 | Students can apply for support online instead of by email | "allows students to submit support requests" |
| BR-2 | Students can monitor the progress of their own requests | "How users interact with records to monitor and apply for support" |
| BR-3 | Staff manage cases in a consistent way using a fixed status workflow (New, In Progress, Awaiting Student, Closed) | "inconsistent case management", Case Status attribute |
| BR-4 | Staff can keep confidential internal notes that students never see | Internal Staff Notes attribute |
| BR-5 | Administrators oversee all cases and assign each case to a staff member | Assigned Support attribute, "system oversight" |
| BR-6 | Administrators manage user accounts and roles | "administrators manage records, users" |
| BR-7 | Records are created, viewed, updated and archived, not silently deleted | "create, view, update, archive" |
| BR-8 | Every important action is recorded so the service can show who did what and when | "poor auditing", "Audit and accountability needs" |
| BR-9 | The service meets UK GDPR and the Data Protection Act 2018, including rules for special category data | Scenario section 4 |
| BR-10 | The service stays available and reliable for students during term time | Availability in Scenario section 2 |

## 4. Use cases

The use case diagram is in the Design Document (`webapp_documentation/diagrams/use_case_diagram.png`).
The main use cases are written in the module's use case format.

### UC-01 User Login

| Field | Detail |
|---|---|
| Actors | Student, Staff, Administrator |
| Preconditions | Account exists and is active; user knows the password |
| Main flow | 1. User enters email and password. 2. System checks the account is not locked. 3. System verifies the bcrypt hash. 4. System clears the old session, creates a new session and records `login_success` in the audit log. 5. User is sent to the dashboard for their role. |
| Alternate flows | 3a. Wrong email or password: one generic error message is shown and `login_failed` is recorded. 3b. After 5 failed attempts the account is locked for 15 minutes and `account_locked` is recorded. 3c. More than 10 attempts in one minute from the same address: request refused with HTTP 429. |
| Postconditions | User is authenticated with a fresh session that expires after 15 minutes of inactivity |
| Security controls | bcrypt hashing, lockout, rate limiting, session renewal, audit log, CSRF token on the form |

### UC-02 Student Registration

| Field | Detail |
|---|---|
| Actor | Student (not yet registered) |
| Main flow | 1. Student enters full name, university email, Student ID, course and password twice. 2. Student confirms they have read the privacy notice. 3. System validates every field on the server. 4. System stores the account with role Student and a bcrypt hash. 5. `register` is recorded. |
| Alternate flows | 3a. Weak or common password, duplicate email or Student ID, or invalid format: form shows field errors. |
| Security controls | Role fixed to Student on the server, password policy, rate limit, CSRF, parameterised insert |

### UC-03 Submit Support Request

| Field | Detail |
|---|---|
| Actor | Student |
| Main flow | 1. Student chooses a category and writes a subject and description. 2. Student gives explicit consent for the service to process the information. 3. System validates, encrypts the description and stores the case with status New and a reference such as `SSC-2026-00001`. 4. `case_created` is recorded. |
| Postconditions | Case appears on the student dashboard and in the administrator's unassigned list |
| Security controls | Allow-list for category, length limits, Fernet encryption, owner taken from the session (never from the form) |

### UC-04 Track Own Request

| Field | Detail |
|---|---|
| Actor | Student |
| Main flow | 1. Student opens their dashboard and selects a case. 2. System checks that the case belongs to the student. 3. System shows status, dates, assigned staff name and student-visible updates. 4. Student can add a reply while the case is open. |
| Alternate flows | 2a. Case belongs to someone else or does not exist: "Case not found" (HTTP 404) and `access_denied` recorded. |
| Security controls | Object-level authorisation, internal notes are never queried for this role |

### UC-05 Update Case Status

| Field | Detail |
|---|---|
| Actor | Staff (assigned), Administrator |
| Main flow | 1. Staff opens an assigned case. 2. Staff chooses a new status and may write a message to the student. 3. System checks the transition is allowed and saves it with a timestamp. 4. `case_status_changed` is recorded. |
| Alternate flows | 1a. Case not assigned to this staff member: HTTP 403 and `access_denied`. 3a. Case archived: change refused. |

### UC-06 Add Internal Staff Note

| Field | Detail |
|---|---|
| Actor | Staff (assigned), Administrator |
| Main flow | 1. Staff writes a note. 2. System encrypts and stores it against the case. 3. `internal_note_added` is recorded. |
| Security controls | Note is encrypted, only rendered on staff and admin pages |

### UC-07 Assign Case

| Field | Detail |
|---|---|
| Actor | Administrator |
| Main flow | 1. Administrator opens a case. 2. Selects an active staff member. 3. System saves the assignment and adds a history entry. 4. `case_assigned` is recorded. |

### UC-08 Archive Case

| Field | Detail |
|---|---|
| Actor | Administrator |
| Preconditions | Case status is Closed |
| Main flow | 1. Administrator archives the case. 2. System marks it archived with date and actor. 3. Case becomes read-only and leaves active lists. 4. `case_archived` is recorded. |
| Alternate flows | Case not Closed: archive refused with a clear message. |

### UC-09 Manage Users

| Field | Detail |
|---|---|
| Actor | Administrator |
| Main flow | Create staff, administrator or student accounts; change a role; deactivate or reactivate; unlock a locked account. Each action is recorded (`user_created`, `role_changed`, `user_deactivated`, `user_activated`, `account_unlocked`). |
| Alternate flows | Administrator cannot change their own role or deactivate themselves; the last active administrator cannot be removed. |

### UC-10 Review Audit Log

| Field | Detail |
|---|---|
| Actor | Administrator |
| Main flow | 1. Administrator opens the audit log, filters by action or user. 2. Administrator runs the integrity check. 3. System recalculates the hash chain and reports whether any entry was changed or removed. |

## 5. User stories and acceptance criteria

| ID | User story | Acceptance criteria |
|---|---|---|
| US-01 | As a student, I want to register with my university details so that I can ask for support online. | Account created only with valid email, Student ID (7 digits), course and a password of 12 to 64 characters; role is always Student; duplicate email or Student ID rejected. |
| US-02 | As a registered user, I want to log in securely so that only I can see my information. | Login only with correct credentials; same error for unknown email and wrong password; 5 failures lock the account for 15 minutes; session ends after 15 minutes of inactivity; every login is audited. |
| US-03 | As a student, I want to submit a support request with a category and description so that the right team can help me. | Category must be one of Academic, Financial, Wellbeing, Disability, Accommodation, Other; description 20 to 4000 characters; consent must be ticked; case gets a unique reference and status New. |
| US-04 | As a student, I want to see the status and updates of my own requests so that I know what is happening. | Only own cases are listed; status, submission date, last updated date and assigned staff name are shown; another student's case gives "not found". |
| US-05 | As a student, I want internal discussions about my case to stay professional and private to staff, and I want to see only messages meant for me. | Internal notes never appear in any student page or export. |
| US-06 | As a caseworker, I want to see the cases assigned to me so that I can manage my workload. | Dashboard lists only assigned, non-archived cases with counts by status. |
| US-07 | As a caseworker, I want to change a case status and send a message to the student so that the student knows the next step. | Only the four statuses are accepted; change is time-stamped and shown in case history; student sees the message. |
| US-08 | As a caseworker, I want to add internal notes so that colleagues understand the case. | Notes are encrypted at rest, show author and time, and are visible only to staff and administrators. |
| US-09 | As an administrator, I want to assign cases to staff so that no request is left unanswered. | Only active staff can be selected; change is recorded in history and the audit log. |
| US-10 | As an administrator, I want to archive closed cases so that active lists stay clean while records are kept. | Only Closed cases can be archived; archived cases are read-only. |
| US-11 | As an administrator, I want to manage users and roles so that the right people have the right access. | Role changes are audited; an administrator cannot demote or deactivate themselves; the last administrator is protected. |
| US-12 | As an administrator, I want to see a trustworthy audit log so that I can investigate complaints and incidents. | Log shows who, what, when, target and outcome; entries cannot be edited through the application; integrity check detects any change. |
| US-13 | As a student, I want to see all the personal data the service holds about me so that I can check it is correct. | "My data" page and JSON download show only the student's own account and cases, never internal notes. |

## 6. Functional requirements

| ID | Functional requirement | Role | Links |
|---|---|---|---|
| FR-01 | The system shall let a student self-register with full name, university email, Student ID, course and password. The role is always Student. | Student | BR-1, UC-02, US-01 |
| FR-02 | The system shall let all users log in and log out. | All | UC-01, US-02 |
| FR-03 | The system shall let a student submit a support request with category, subject, description and consent, and shall give it a unique reference, status New and a submission date. | Student | BR-1, UC-03, US-03 |
| FR-04 | The system shall list a student's own cases with reference, category, status, submission date and last updated date. | Student | BR-2, UC-04, US-04 |
| FR-05 | The system shall show a student the details of their own case and the student-visible case history, and shall never show internal staff notes. | Student | BR-2, BR-4, US-05 |
| FR-06 | The system shall let a student add a reply to their own open case. A reply on a case that is Awaiting Student moves it back to In Progress. | Student | BR-2, BR-3 |
| FR-07 | The system shall list the cases assigned to a staff member, with filters by status and counts per status. | Staff | BR-3, US-06 |
| FR-08 | The system shall let assigned staff (and administrators) change case status to New, In Progress, Awaiting Student or Closed, with an optional message to the student. | Staff, Admin | BR-3, UC-05, US-07 |
| FR-09 | The system shall let assigned staff (and administrators) add internal staff notes. | Staff, Admin | BR-4, UC-06, US-08 |
| FR-10 | The system shall show staff and administrators the full case history (creation, assignments, status changes, messages). | Staff, Admin | BR-3, BR-8 |
| FR-11 | The system shall let administrators view all cases with filters (status, category, assignment, archived) and search by reference. | Admin | BR-5 |
| FR-12 | The system shall let administrators assign and reassign a case to an active staff member. | Admin | BR-5, UC-07, US-09 |
| FR-13 | The system shall let administrators archive Closed cases. Archived cases are read-only and hidden from active lists. | Admin | BR-7, UC-08, US-10 |
| FR-14 | The system shall let administrators create accounts, change roles, deactivate or reactivate accounts and unlock locked accounts. | Admin | BR-6, UC-09, US-11 |
| FR-15 | The system shall let administrators view and filter the audit log and run an integrity check on it. | Admin | BR-8, UC-10, US-12 |
| FR-16 | The system shall record an audit event for login, failed login, lockout, logout, registration, case created, viewed, updated, assigned, archived, internal note added, role changed, account changes, access denied and data export. | System | BR-8 |
| FR-17 | The system shall let every user change their own password after entering the current one. | All | BR-9 |
| FR-18 | The system shall let a student view and download (JSON) the personal data held about them. | Student | BR-9, US-13 |
| FR-19 | The system shall give clear feedback messages and an accessible, responsive interface. | All | BR-1, BR-10 |
| FR-20 | The system shall provide administrator command-line tools to create the databases, create the first administrator, load synthetic demo data, rotate the encryption key, verify the audit chain and purge archived cases past the retention period. | IT / Admin | BR-7, BR-9, BR-10 |

## 7. Data classification

The dataset attributes in the scenario were classified by the harm that would follow if
they were disclosed, changed or lost. Extra attributes that the system needs are added.

| Attribute | Store | Classification | Reason | Handling rule |
|---|---|---|---|---|
| Student ID | identity.db | Confidential (personal data) | Identifies a living person | Access by owner, assigned staff, admin |
| Student Name | identity.db | Confidential (personal data) | Identifies a person | As above |
| Course | identity.db | Confidential (personal data) | Linked to an identified person | As above |
| Email (login name) | identity.db | Confidential (personal data) | Contact and login identifier | Not shown to other students |
| Support Request ID (reference) | cases.db | Internal | Not personal on its own | Random-looking sequence, no personal data inside |
| Support Category | cases.db | Sensitive. Wellbeing and Disability reveal **special category data** (health) under UK GDPR Article 9(1); the ICO treats information about disability and mental health as health data (ICO, n.d.) | Category alone can show that a student has a health condition or disability | Access control on every query; plaintext only so that staff can filter and report (see residual risk R-12) |
| Support Request Description | cases.db | **Highly confidential, special category** | Free text that may contain health, disability, family or money details | **Encrypted at rest (Fernet)**, shown only to owner, assigned staff and admin |
| Submission Date | cases.db | Internal | Operational | Normal access control |
| Case Status | cases.db | Internal | Workflow state; integrity matters | Allow-list of four values |
| **Internal Staff Notes** | cases.db | **Highly confidential, staff only** | Professional opinions about a student; may contain special category data | **Encrypted at rest; never queried or rendered for the Student role** |
| Last Updated Date | cases.db | Internal | Operational | Set by the server only |
| Assigned Support | cases.db | Internal | Staff identity, workload | Set by admin only |
| Case messages (student-visible updates) | cases.db | Highly confidential | May contain personal details | Encrypted at rest |
| Consent timestamp | cases.db | Internal (compliance evidence) | Proof of explicit consent (Article 9(2)(a)) | Set by server |
| Archive flag, archived date, archived by | cases.db | Internal | Retention and accountability | Set by admin only |
| User role | identity.db | Security critical | Controls every permission | Changed only by admin, audited |
| Password hash | identity.db | **Secret (credential)** | Could allow offline cracking | bcrypt cost 12, never displayed or logged |
| Failed login count, lock time | identity.db | Security | Brute-force defence | Server only |
| Audit log entries (actor, action, time, target, outcome, IP address) | audit.db | Confidential (contains IP address and user IDs) | Evidence for investigations | Append-only, hash-chained, admin read-only, no case content |
| SECRET_KEY, FIELD_ENCRYPTION_KEYS | Environment / `.env` | **Secret** | Signs sessions and protects encrypted data | Never in code or Git; production refuses to start without them |

Data that is **not** collected, following data minimisation (UK GDPR Article 5(1)(c)): date of birth, home address,
phone number, nationality, medical documents and file uploads.

## 8. Security requirements (derived from business needs and CIA)

### 8.1 Confidentiality, integrity and availability objectives

| CIA goal | Business need | Security objective |
|---|---|---|
| Confidentiality | Students will only share sensitive details if they trust the service (BR-1, BR-9) | Only the owner, assigned staff and administrators can read a case; internal notes only staff and admin; sensitive text encrypted at rest |
| Integrity | Case status and history must be correct for fair and consistent decisions (BR-3, BR-8) | Only authorised roles can change data; server controls owner, timestamps and status values; audit log is tamper-evident |
| Availability | Students need help on time, especially in a crisis (BR-10) | Rate limiting, request size limit, account lockout that expires, admin unlock, protection against removing the last administrator, documented backups |
| Accountability | Service must answer complaints and investigations (BR-8) | Every important action logged with actor, time and outcome |

### 8.2 Security requirements

| ID | Security requirement | Justification against the business need |
|---|---|---|
| SR-01 | Passwords shall be hashed with bcrypt (cost factor 12, unique salt) and checked against a policy: 12 to 64 characters, not a common password, not containing the email name. | A leaked identity database must not reveal passwords that students reuse elsewhere (BR-9). |
| SR-02 | After 5 consecutive failed logins the account shall be locked for 15 minutes. Login errors shall be generic. | Stops password guessing against student and staff accounts while the lock expires on its own, so a real user is not blocked for long (BR-10). |
| SR-03 | Login and registration shall be rate limited per client address (10 per minute for login, 5 per minute for registration). | Slows automated attacks and protects availability (BR-10). |
| SR-04 | Sessions shall use Flask-Login with a new session at login, HttpOnly, SameSite=Lax and (in production) Secure cookies, a 15 minute idle timeout, no "remember me", and logout by POST. | Staff often work on shared office PCs. Short, protected sessions reduce hijacking risk (BR-4, BR-9). |
| SR-05 | Every route shall check the user's role (deny by default). The role is never taken from user input. | Students must not reach staff or admin functions (BR-4, BR-6). |
| SR-06 | Every case access shall check ownership: students only their own cases, staff only cases assigned to them, administrators all cases. Failed checks are logged. | Prevents insecure direct object reference by changing the case ID in the URL (BR-2, BR-9). |
| SR-07 | Internal staff notes shall be loaded only in staff and admin views and never included in student pages or exports. | Internal Staff Notes must never be visible to students (BR-4). |
| SR-08 | All state-changing requests shall use POST with a valid CSRF token. | A logged-in caseworker must not be tricked into changing a case from another site (BR-3). |
| SR-09 | All input shall be validated on the server with allow-lists and length limits, and all output shall be encoded by Jinja2 auto-escaping. A Content Security Policy shall block inline scripts. | Protects other users from stored script injection in descriptions and notes (BR-9). |
| SR-10 | All database access shall use parameterised queries. | Prevents SQL injection that could read or change every case (BR-9). |
| SR-11 | Case description, case messages and internal notes shall be encrypted at rest with Fernet (authenticated encryption). Keys shall come from the environment and support rotation. | A copied database file or backup must not reveal special category data (BR-9). |
| SR-12 | Identity data, case data and audit data shall be kept in three separate databases, each reached through its own module. | A fault or injection in one area does not expose everything (defence in depth, segregation). |
| SR-13 | The audit log shall be append-only (database triggers block UPDATE and DELETE), each entry shall carry a SHA-256 hash of the previous entry, and an integrity check shall detect changes. Audit entries shall not contain case content or passwords. | Makes actions non-repudiable and makes log tampering visible (BR-8). |
| SR-14 | The application shall send security headers: Content-Security-Policy, X-Frame-Options DENY, X-Content-Type-Options nosniff, Referrer-Policy, Permissions-Policy, and HSTS in production. | Reduces XSS, clickjacking and content sniffing risks (BR-9). |
| SR-15 | Errors shall show friendly pages without stack traces; debug mode shall be off in production; technical errors shall be logged to a rotating log file without personal data or secrets. | Attackers must not learn internal details; staff still need diagnostics (BR-10). |
| SR-16 | Secrets shall be stored in environment variables or a git-ignored `.env` file; the production configuration shall refuse to start if they are missing or weak. | Prevents secret leakage through the repository (BR-9). |
| SR-17 | Production traffic shall use HTTPS through a reverse proxy, with Secure cookies and HSTS. | Protects passwords and case data in transit (BR-9). |
| SR-18 | Dependencies shall be pinned and scanned with pip-audit; source code shall be scanned with Bandit before release. | Third-party flaws are a common route into web applications (BR-10). |
| SR-19 | Post-login redirects shall only go to local relative paths. | Prevents phishing through open redirects. |
| SR-20 | Request bodies shall be limited to 64 KB and long lists shall be paginated. | Reduces resource exhaustion (BR-10). |
| SR-21 | An administrator shall not change their own role or deactivate themselves, and the last active administrator cannot be removed. Deactivated users are logged out on their next request. | Prevents accidental or malicious lock-out of the service (BR-6, BR-10). |

## 9. Ethical and legal requirements

| ID | Requirement | Basis |
|---|---|---|
| ER-01 | Show a short privacy notice at registration and on the request form, explaining what is collected, why, who can see it and how long it is kept (transparency). | UK GDPR Articles 5(1)(a), 13 |
| ER-02 | Record explicit consent with a timestamp before a support request is stored, because the request can contain health or disability data. | UK GDPR Articles 6, 7 and 9(2)(a) |
| ER-03 | Collect only the data needed for the service (data minimisation). | UK GDPR Article 5(1)(c) |
| ER-04 | Keep data confidential through role-based access, encryption and secure sessions (integrity and confidentiality, security of processing). | UK GDPR Articles 5(1)(f), 32 |
| ER-05 | Keep an audit trail and documentation to show compliance (accountability). | UK GDPR Articles 5(2), 30 |
| ER-06 | Archive closed cases and purge archived cases after the documented retention period (storage limitation). | UK GDPR Article 5(1)(e) |
| ER-07 | Support the right of access with a "My data" view and download. | UK GDPR Article 15 |
| ER-08 | Build privacy in by design and by default: least privilege defaults, encryption, no optional data. | UK GDPR Article 25 |
| ER-09 | Use only synthetic data for development, testing and demonstration. | DPA 2018, professional ethics |
| ER-10 | Act with integrity and competence: report test results honestly, follow secure coding standards and declare AI assistance. | BCS Code of Conduct |

## 10. Threat summary (STRIDE)

The full threat model with trust boundaries is in the Design Document, Section 6. STRIDE groups threats
into six categories, each attacking one security property: authentication, integrity, non-repudiation,
confidentiality, availability and authorisation (Microsoft, n.d.; Microsoft, 2025). The threats used for
traceability are listed here.

| ID | STRIDE | Threat (business process) |
|---|---|---|
| T-01 | Spoofing | Password guessing or credential stuffing against student or staff login |
| T-02 | Spoofing | Session hijacking or session fixation on a shared PC |
| T-03 | Spoofing | Cross-site request forgery makes a logged-in caseworker or admin act without knowing |
| T-04 | Tampering | SQL injection through login, search or forms |
| T-05 | Tampering | Student changes hidden fields or posts to staff routes to alter a case |
| T-06 | Tampering | Insider edits the database file or audit records directly |
| T-07 | Repudiation | Staff or admin denies changing a case status or a user role |
| T-08 | Repudiation | Attacker deletes or edits logs to hide activity |
| T-09 | Information disclosure | Student opens another student's case by changing the ID (IDOR) |
| T-10 | Information disclosure | Student sees internal staff notes |
| T-11 | Information disclosure | Stolen database file or backup exposes descriptions and notes |
| T-12 | Information disclosure | Stored XSS in a description steals data from a staff session |
| T-13 | Information disclosure | Error pages or login messages leak internal details or valid emails |
| T-14 | Information disclosure | Sensitive data written into logs |
| T-15 | Information disclosure | Staff member browses cases not assigned to them |
| T-16 | Denial of service | Login or registration flooding |
| T-17 | Denial of service | Very large requests or unbounded lists exhaust resources |
| T-18 | Denial of service | Attacker deliberately locks a victim's account |
| T-19 | Denial of service | Last administrator demoted or deactivated, leaving no one to run the service |
| T-20 | Elevation of privilege | Student registers as staff or admin by adding a role field |
| T-21 | Elevation of privilege | Student or staff opens admin URLs directly |
| T-22 | Elevation of privilege | Clickjacking tricks an admin into clicking a hidden button |
| T-23 | Elevation of privilege | Open redirect after login used to phish credentials |
| T-24 | Elevation of privilege | Known vulnerability in a third-party package |

## 11. Requirements Traceability Matrix

The matrix runs **scenario → business need → threat → security requirement → mitigation → test**.
Tracing threats through to requirements and code is recommended because many threat analysis methods
stop at a list of threats (Tuma, Calikli and Scandariato, 2018, section 4.1).
Test IDs are defined in the Test Plan (`webapp_documentation/04_Test_Plan.md`) and each one names the pytest test
that checks it. Mitigation locations are given as module paths in the source code.

| Scenario item | Business need | Threat | Security requirement | Mitigation (implementation) | Test |
|---|---|---|---|---|---|
| Students submit requests; staff manage cases | BR-1, BR-2 | T-01 Password guessing | SR-01, SR-02, SR-03 | bcrypt hashing and policy (`app/security/passwords.py`); lockout counter (`app/auth/routes.py`, `app/models/users.py`); Flask-Limiter on `/auth/login` | UT-01, UT-02, ST-02, ST-03, ST-05 |
| Shared staff PCs, sensitive data | BR-4, BR-9 | T-02 Session hijack or fixation | SR-04, SR-17 | `session.clear()` before `login_user`, idle timeout check (`app/__init__.py`), cookie flags (`app/config.py`) | ST-06, ST-07, ST-08 |
| Staff update cases through forms | BR-3 | T-03 CSRF | SR-08 | Flask-WTF `CSRFProtect` on all POST forms, logout by POST | ST-09 |
| Records stored in a database | BR-9 | T-04 SQL injection | SR-10, SR-09 | Parameterised `?` queries in every repository (`app/models/*.py`) | ST-15, ST-16 |
| Case status workflow | BR-3 | T-05 Parameter tampering | SR-05, SR-06, SR-09 | Owner and timestamps set on server; status allow-list (`app/models/cases.py`); role decorators (`app/security/decorators.py`) | ST-23, UT-07 |
| Poor auditing in current process | BR-8 | T-06, T-08 Log or data tampering | SR-13, SR-12 | Separate `audit.db`, triggers block UPDATE and DELETE, SHA-256 hash chain (`app/audit.py`) | UT-06, ST-20 |
| Audit and accountability needs | BR-8 | T-07 Repudiation | SR-13 | `record_event()` called for every important action, with actor, role, time, IP and outcome | IT-02, IT-06, IT-07, IT-10, IT-11 |
| Students monitor their own requests | BR-2 | T-09 IDOR | SR-06 | `get_case_for_user()` ownership check returns 404 and logs `access_denied` (`app/security/permissions.py`) | UT-09, ST-10, E2E-05 |
| Internal Staff Notes attribute | BR-4 | T-10 Notes shown to students | SR-07 | Notes loaded only in staff and admin routes; student templates and export have no notes field | ST-11, IT-13, E2E-04 |
| Separate databases and encryption | BR-9 | T-11 Stolen database file | SR-11, SR-12 | Fernet (MultiFernet) field encryption with keys from environment (`app/security/crypto.py`) | UT-03, UT-04, UT-05, ST-19 |
| Free-text descriptions and notes | BR-9 | T-12 Stored XSS | SR-09, SR-14, SR-04 | WTForms validation, Jinja2 auto-escaping, CSP with no inline script (flask-talisman), HttpOnly cookie | ST-17, ST-18 |
| Sensitive data, security concerns | BR-9 | T-13 Information leakage | SR-15, SR-02 | Generic login error, custom error pages, debug off | ST-04, ST-22 |
| Audit without exposing data | BR-8, BR-9 | T-14 Sensitive data in logs | SR-13, SR-15 | Audit details hold IDs and field names only, never case text or passwords | ST-20, UT-06 |
| Staff manage assigned cases | BR-3, BR-4 | T-15 Browsing unassigned cases | SR-06, SR-13 | Staff ownership check returns 403 and is logged | ST-12 |
| Service available to students | BR-10 | T-16 Flooding | SR-03, SR-20 | Flask-Limiter limits, pagination | ST-03 |
| Service available to students | BR-10 | T-17 Large requests | SR-20 | `MAX_CONTENT_LENGTH` 64 KB, form length limits | ST-24 |
| Service available to students | BR-10 | T-18 Malicious lockout | SR-02, SR-21 | Lock expires after 15 minutes; admin unlock; per-address rate limit | IT-10, ST-02 |
| Administrators manage users | BR-6, BR-10 | T-19 Last admin removed | SR-21 | Self-change and last-admin checks (`app/admin/routes.py`) | ST-25 |
| Role-based distinctions | BR-6 | T-20 Role escalation at registration | SR-05 | Role fixed to Student on the server; form has no role field | ST-13 |
| Role-based distinctions | BR-6 | T-21 Direct admin URL access | SR-05 | `@role_required("admin")` on every admin route | ST-01, ST-14 |
| Administrators oversee records | BR-5 | T-22 Clickjacking | SR-14 | `X-Frame-Options: DENY` and CSP `frame-ancestors 'none'` | ST-18 |
| Secure login | BR-9 | T-23 Open redirect | SR-19 | `is_safe_redirect()` helper (`app/security/redirects.py`) | UT-12, ST-21 |
| Secure coding standards | BR-9, BR-10 | T-24 Vulnerable dependency | SR-18 | Pinned versions, pip-audit and Bandit scans | ST-27 |
| Deactivated or changed accounts | BR-6 | T-01, T-21 | SR-21, SR-05 | `before_request` reloads user and logs out inactive accounts | ST-26 |
| Ethics and compliance | BR-9 | Unlawful processing | ER-01, ER-02, ER-07 | Privacy notice, consent checkbox with timestamp, "My data" export | IT-03, IT-13 |
| Retention and archiving | BR-7 | Over-retention | ER-06 | Archive (`FR-13`) and `flask purge-archived` command | IT-09, IT-14 |

## 12. Acceptance of this specification

These requirements were used as the input for the Project Plan, the Design Document and the
Test Plan. Any requirement that could not be met in version 1.0 is recorded as a residual risk
in the Evaluation Report rather than removed from this document.

## References

ICO (n.d.) *What is special category data?* Information Commissioner's Office. Available at: https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/lawful-basis/special-category-data/what-is-special-category-data/ (Accessed: 6 December 2026).

Microsoft (n.d.) *Microsoft Threat Modeling Tool threats*. Microsoft Learn. Available at: https://learn.microsoft.com/en-us/azure/security/develop/threat-modeling-tool-threats (Accessed: 6 December 2026).

Microsoft (2025) *Threat modeling framework*. Microsoft Learn training module. Available at: https://learn.microsoft.com/en-us/training/modules/tm-use-a-framework-to-identify-threats-and-find-ways-to-reduce-or-eliminate-risk/1b-threat-modeling-framework (Accessed: 6 December 2026).

Tuma, K., Calikli, G. and Scandariato, R. (2018) 'Threat analysis of software systems: a systematic literature review', *Journal of Systems and Software*, 144, pp. 275-294. doi:10.1016/j.jss.2018.06.073.

UK GDPR (2016) *Regulation (EU) 2016/679 as retained in UK law (United Kingdom General Data Protection Regulation)*, Articles 5, 6, 7, 9, 13, 15, 25, 30 and 32. Available at: https://www.legislation.gov.uk/eur/2016/679/contents (Accessed: 6 December 2026).
