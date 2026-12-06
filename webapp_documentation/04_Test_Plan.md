# Test Plan

**Project:** Student Support Case Management System (SSCMS)
**Author:** NENAVATH NITHIN CHANDRA PRASAD (Student ID 2612567)
**SSDLC stage:** Testing
**Version:** 1.0

---

## 1. Purpose

This plan explains how SSCMS is tested to show that it works (functional correctness), that its
security controls stop the threats in the STRIDE model, and that it behaves well for real users in
a real browser. Every test ID below is traced to a requirement and a threat in the Requirements
Specification (Section 11) and names the pytest test that carries it out.

## 2. Scope

| In scope | Out of scope (recorded as limitations in the Test Report) |
|---|---|
| All routes of the student, staff, admin, auth, casework and main blueprints | Load and stress testing with many concurrent users |
| Repositories, security helpers, forms, CLI commands | Dynamic scanning with OWASP ZAP or a manual penetration test |
| CRUD on cases: create, view, update (status, messages, notes), assign, archive, purge | Testing behind a real TLS reverse proxy (HTTPS behaviour is tested with the production configuration in the test client) |
| Authentication, session handling, authorisation, CSRF, input validation, encryption, audit | Screen reader testing with assistive technology |
| STRIDE-based security tests for every threat T-01 to T-24 | |
| End-to-end journeys in Chromium | |
| Static analysis (Bandit) and dependency audit (pip-audit) | |

## 3. Test levels and approach

The levels follow the module's testing lecture (Week 9): unit, integration, system/end-to-end and
non-functional security testing, using pytest and the Flask test client.

| Level | What it checks | Tool | Location |
|---|---|---|---|
| **Unit** | One function or class with no web request: hashing, policy, encryption, audit chain, workflow rules, permission matrix, forms, redirects, configuration, repositories | pytest; `unittest.TestCase` with `setUp` for the form and redirect tests, as taught in the labs | `tests/unit/` |
| **Integration** | Routes, forms, repositories and the three SQLite databases working together through the Flask test client | pytest + Flask test client, fresh temporary databases per test | `tests/integration/` |
| **Security (STRIDE)** | One file per STRIDE category; attacks such as IDOR, CSRF, SQL injection, XSS, role escalation, session fixation, log tampering, flooding | pytest + Flask test client; production configuration where HTTPS matters | `tests/security/` |
| **End-to-end** | Complete user journeys in a real browser with CSRF switched on | Playwright (headless Chromium) against a live server thread | `tests/e2e/` |
| **Static analysis** | Insecure code patterns | Bandit | whole `app/`, `generate_keys.py`, `serve.py`, `wsgi.py` |
| **Dependency audit** | Known vulnerabilities in pinned libraries | pip-audit | `requirements.txt`, `requirements-dev.txt` |
| **Coverage** | Which statements and branches the tests run | pytest-cov (branch coverage) | `app/` |
| **Visual and usability review** | Layout at desktop and phone width, labels, messages | Playwright screenshots (a capture script kept in the Git history) | `webapp_documentation/screenshots/` |

### 3.1 Test data

Only synthetic data is used (ethical requirement ER-09). Fixtures in `tests/conftest.py` create
invented users such as "Asha Verma" on `example.ac.uk` addresses. End-to-end tests and screenshots use
`flask seed-demo`, which is refused under the production configuration.

### 3.2 Isolation

Each test builds a new app with its own three temporary database files, so tests cannot affect each
other or real data. The testing configuration generates fresh random secrets for every run, uses bcrypt
cost 4 for speed, and switches CSRF and rate limiting off; the security tests that check CSRF and rate
limiting switch them back on.

## 4. Environment

| Item | Version |
|---|---|
| Operating system | Windows Server 2025 (development machine) |
| Python | 3.12.9 |
| Flask / Werkzeug | 3.1.3 / 3.1.9 |
| pytest / pytest-cov | 9.2.0 / 7.1.0 |
| Playwright | 1.65.3 with bundled Chromium |
| Bandit / pip-audit | 1.9.4 / 2.10.1 |

Command to run everything (from the project folder, virtual environment active):

```
python -m pytest --cov=app --cov-branch --cov-report=term-missing
```

Only the fast tests (without the browser): `python -m pytest -m "not e2e"`.

## 5. Entry and exit criteria

| | Criteria |
|---|---|
| Entry | Feature merged to `develop`; app starts; `requirements-dev.txt` installed; Chromium installed for Playwright |
| Exit (release) | All tests pass; branch coverage of `app/` at least 90 percent; Bandit has no medium or high findings; pip-audit reports no known vulnerabilities; every STRIDE threat T-01 to T-24 has at least one passing test |
| Defects | Any failure is fixed on a `fix/` branch with a commit that names the test that found it, then the full suite is run again (regression testing) |

## 6. Test catalogue

### 6.1 Unit tests

| ID | What is tested | Requirement / threat | pytest test(s) |
|---|---|---|---|
| UT-01 | bcrypt hash is salted, verifies the right password only, never raises on bad input, cost from config, dummy check for unknown emails | SR-01, T-01, T-13 | `tests/unit/test_passwords.py::test_ut01_*` |
| UT-02 | Password policy: 12 to 64 characters, block list, decorated common words, personal details, trivial patterns | SR-01, T-01 | `test_passwords.py::test_ut02_*` |
| UT-03 | Fernet round trip (including Telugu text), random IV, app helpers | SR-11, T-11 | `tests/unit/test_crypto.py::test_ut03_*` |
| UT-04 | Tampered or wrong-key tokens are detected; display fails securely | SR-11, T-06 | `test_crypto.py::test_ut04_*` |
| UT-05 | MultiFernet key rotation keeps old data readable and re-encrypts | SR-11 | `test_crypto.py::test_ut05_*` |
| UT-06 | Audit HMAC chain: deterministic keyed hash, linking, empty log, detail cleaning, unknown actions rejected, literal LIKE filters | SR-13, T-07, T-08, T-14 | `tests/unit/test_audit_chain.py` |
| UT-07 | Every pair of statuses against the transition table; archive, assignment and student reply rules | SR-05, T-05 | `tests/unit/test_case_rules.py::test_ut07_*` |
| UT-08 | Case reference format and first history entry | FR-03 | `test_case_rules.py::test_ut08_*` |
| UT-09 | Object-level permission matrix and deny by default | SR-06, T-09, T-15 | `tests/unit/test_permissions.py` |
| UT-10 | Registration form rules (Student ID, email, matching passwords, policy, privacy consent, names, domain, whitespace) | SR-09, FR-01 | `tests/unit/test_forms.py::TestRegistrationForm` |
| UT-11 | Case, status and admin forms (allow-lists, lengths, consent, student fields) | SR-09, FR-03, FR-14 | `test_forms.py::TestCaseForms` |
| UT-12 | Safe redirect check | SR-19, T-23 | `tests/unit/test_redirects_and_config.py::TestSafeRedirect` |
| UT-13 | Start-up refuses missing or weak secrets; production is the default | SR-16 | `test_redirects_and_config.py::test_ut13_*` |
| UT-14 | Identity repository: case-insensitive email, duplicates, lockout counter, session version, listing | SR-02, SR-04 | `tests/unit/test_repositories.py::test_ut14_*` |
| UT-15 | Case repository: encrypted storage, lists and counts, export without notes, purge, date display | SR-11, ER-06, ER-07 | `test_repositories.py::test_ut15_*` |

### 6.2 Integration tests

| ID | What is tested | Requirement | pytest test(s) |
|---|---|---|---|
| IT-01 | Registration stores a Student with a bcrypt hash and consent time; duplicates refused; logged-in users redirected | FR-01, ER-01 | `tests/integration/test_auth_flow.py::test_it01_*` |
| IT-02 | Login sends each role to its dashboard; login and logout audited; logout is POST only | FR-02, FR-16 | `test_auth_flow.py::test_it02_*` |
| IT-03 | Student submits a request; owner from session; text not in audit log; invalid input shows errors | FR-03, ER-02 | `tests/integration/test_case_flows.py::test_it03_*` |
| IT-04 | Student opens own case; view audited | FR-05, FR-16 | `test_case_flows.py::test_it04_*` |
| IT-05 | Student reply moves Awaiting Student to In Progress; closed cases refuse replies | FR-06 | `test_case_flows.py::test_it05_*` |
| IT-06 | Admin assigns a case; caseworker sees it; audited | FR-12 | `test_case_flows.py::test_it06_*` |
| IT-07 | Staff status change with message reaches the student; invalid transitions refused | FR-08 | `test_case_flows.py::test_it07_*`, `test_staff_dashboard_filter` |
| IT-08 | Internal note visible to staff and admin, encrypted, not in the audit log | FR-09, SR-07 | `test_case_flows.py::test_it08_*` |
| IT-09 | Only closed cases archive; archived cases read-only and filtered | FR-13 | `test_case_flows.py::test_it09_*` |
| IT-10 | Admin creates accounts with one-time passwords and forced change; role change; deactivate/activate; unlock; reset | FR-14, SR-21 | `tests/integration/test_admin_and_platform.py::test_it10_*` |
| IT-11 | Audit viewer filters and integrity check; admin case filters | FR-15, FR-11 | `test_admin_and_platform.py::test_it11_*` |
| IT-12 | Password change ends other sessions; policy and "must differ" rules | FR-17, SR-04 | `test_auth_flow.py::test_it12_*` |
| IT-13 | "My data" JSON contains only the student's own data, no notes or hash | FR-18, ER-07 | `test_case_flows.py::test_it13_*` |
| IT-14 | Every CLI command, including key rotation, purge and detection of a deleted audit row; seed refused in production | FR-20, ER-06 | `test_admin_and_platform.py::test_it14_*` |
| IT-15 | Three separate database files hold only their own tables; expired lock allows login | SR-12 | `test_admin_and_platform.py::test_it15_*` |
| IT-R | Resilience: audit database failure is logged at CRITICAL and does not break the request; registration race; role typo caught at start-up | Availability | `tests/integration/test_resilience.py` |

### 6.3 Security tests (STRIDE)

| ID | STRIDE | Attack or check | Expected result | pytest test(s) |
|---|---|---|---|---|
| ST-01 | S / E | Every protected page and action without logging in | 302 to the login page | `tests/security/test_s_spoofing.py::test_st01_*` |
| ST-02 | S | 5 wrong passwords, then the right one; lock expiry | Account locked 15 minutes; right password refused; audited | `test_s_spoofing.py::test_st02_*` |
| ST-03 | D | 11 login POSTs in a minute; 6 registrations | 11th login and 6th registration get 429 | `tests/security/test_d_denial_of_service.py::test_st03_*` |
| ST-04 | I | Unknown email versus wrong password | Identical message and status | `test_s_spoofing.py::test_st04_*` |
| ST-05 | I | Read identity.db as a file | Only `$2b$` hashes; no plain password bytes | `test_s_spoofing.py::test_st05_*` |
| ST-06 | S | Plant values in the session before login | Old session values discarded | `test_s_spoofing.py::test_st06_*` |
| ST-07 | S | Idle more than 15 minutes; logged in more than 8 hours; missing timestamps | Logged out and audited; activity keeps session alive | `test_s_spoofing.py::test_st07_*` |
| ST-08 | S | Cookie flags in development and production | HttpOnly and SameSite=Lax always; Secure and HTTPS redirect in production | `test_s_spoofing.py::test_st08_*` |
| ST-09 | S / T | POST without or with a forged CSRF token (login, request form, logout) | 400 "Form expired"; valid token accepted | `test_s_spoofing.py::test_st09_*` |
| ST-10 | I | Student opens or replies to another student's case; scans many IDs | 404 every time; audited; nothing written | `tests/security/test_i_information_disclosure.py::test_st10_*` |
| ST-11 | I | Look for an internal note on every student page and in the export | Note never present; `Cache-Control: no-store` | `test_i_information_disclosure.py::test_st11_*`, `test_private_pages_are_not_cached` |
| ST-12 | I | Staff opens a case assigned to someone else or unassigned | 403 and audited | `test_i_information_disclosure.py::test_st12_*` |
| ST-13 | E | Register with `role=admin`, `is_admin=1` | Account is a Student; admin pages 403 | `tests/security/test_e_elevation_of_privilege.py::test_st13_*` |
| ST-14 | E | Students and staff call every admin GET and POST route; roles cross areas | 403 each time and audited | `test_e_elevation_of_privilege.py::test_st14_*` |
| ST-15 | T / I | SQL injection strings as email and password | "Login failed"; no session; tables intact | `tests/security/test_t_tampering.py::test_st15_*` |
| ST-16 | T / I | SQL injection in every admin filter | 200 with no leak; data intact | `test_t_tampering.py::test_st16_*` |
| ST-17 | I / E | Script tags in subject, description, reply, note and login email | Shown escaped on all pages; CSP has no unsafe-inline | `test_i_information_disclosure.py::test_st17_*` |
| ST-18 | I / E | Response headers; HSTS in production | CSP, X-Frame-Options DENY, nosniff, Referrer-Policy, Permissions-Policy, HSTS | `test_e_elevation_of_privilege.py::test_st18_*` |
| ST-19 | I | Read cases.db as a file | No request text, messages or notes in plain text | `test_i_information_disclosure.py::test_st19_*` |
| ST-20 | R / T | Required actions audited; UPDATE/DELETE on audit_log; edit, delete or relink rows in the file | Every action recorded with who/what/when/IP; triggers block changes; chain check names the bad entry | `tests/security/test_r_repudiation.py::test_st20_*` |
| ST-21 | E | `next=` pointing off-site in four forms | Always redirected to `/dashboard` | `test_e_elevation_of_privilege.py::test_st21_*` |
| ST-22 | I | Unexpected exception, unknown page, wrong method | Generic page; no traceback or exception text | `test_i_information_disclosure.py::test_st22_*` |
| ST-23 | T | Forged owner/status/assignee; students using staff actions; GET on actions; edited ciphertext | Forged fields ignored; 403; 405; placeholder shown | `test_t_tampering.py::test_st23_*` |
| ST-24 | D | 70 KB body; over-long fields; hostile page numbers | 413; not stored; pages still load | `test_d_denial_of_service.py::test_st24_*` |
| ST-25 | D / E | Admin demotes or deactivates self; last-admin rule; admin demotes another admin | Refused; rule recognises the last admin; demoted admin signed out | `test_e_elevation_of_privilege.py::test_st25_*` |
| ST-26 | S | Deactivate a user who is logged in | Next request logged out; new login refused | `test_s_spoofing.py::test_st26_*` |
| ST-27 | E | Known vulnerable code patterns and dependencies | Bandit: no medium/high; pip-audit: no known vulnerabilities | `webapp_documentation/evidence/bandit_report.txt`, `webapp_documentation/evidence/pip_audit_*.txt` |

### 6.4 End-to-end tests

| ID | Journey | pytest test |
|---|---|---|
| E2E-01 | New student registers, logs in, submits a request and sees it listed as New | `tests/e2e/test_user_journeys.py::test_e2e01_*` |
| E2E-02 to E2E-04 | Student submits; admin assigns; caseworker asks for information and adds a note; student sees the message but not the note and replies; case returns to In Progress; caseworker closes; admin archives; case becomes read-only | `test_e2e02_to_e2e04_*` |
| E2E-05 | Student changes the case number in the address bar (404); lockout after 5 wrong passwords and admin unlock | `test_e2e05_*` |
| E2E-06 | Back button after logout shows no case data; admin audit integrity check; no sideways scrolling on a 390 px phone screen | `test_e2e06_*` |

## 7. Roles and schedule

All testing was done by the developer. Tests were written with each feature branch (shift left),
and the full suite was run before every merge into `develop` and before the release merge into `main`.
