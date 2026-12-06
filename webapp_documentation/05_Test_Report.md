# Test Report

**Project:** Student Support Case Management System (SSCMS)
**Author:** NENAVATH NITHIN CHANDRA PRASAD (Student ID 2612567)
**SSDLC stage:** Testing
**Test run:** 6 December 2026, Windows Server 2025, Python 3.12.9 (full output in `webapp_documentation/evidence/pytest_full_output.txt`, JUnit XML in `webapp_documentation/evidence/junit_results.xml`)

---

## 1. Summary

| Measure | Result |
|---|---|
| Tests run | **220** |
| Passed / failed / errors / skipped | **220 / 0 / 0 / 0** |
| Run time | 76.4 seconds (about 20 seconds of this is the browser tests) |
| Statement coverage of `app/` | 1662 of 1676 statements (99 percent with branches) |
| Branch coverage | 313 of 328 branches fully covered; overall branch-weighted total **99 percent** |
| Bandit (static analysis, 2823 lines) | **0** high, **0** medium, **0** low after triage (2 low false positives suppressed with a reason) |
| pip-audit (runtime and development requirements) | **No known vulnerabilities found** |
| STRIDE threats with at least one passing test | **24 of 24** (T-01 to T-24) |
| Defects found by testing and fixed | **5** (Section 5) |

### 1.1 Results by level

| Level | Test file | Tests | Passed |
|---|---|---|---|
| Unit | `unit/test_passwords.py` | 18 | 18 |
| Unit | `unit/test_crypto.py` | 9 | 9 |
| Unit | `unit/test_audit_chain.py` | 7 | 7 |
| Unit | `unit/test_case_rules.py` | 20 | 20 |
| Unit | `unit/test_permissions.py` | 3 | 3 |
| Unit | `unit/test_forms.py` (unittest style) | 15 | 15 |
| Unit | `unit/test_redirects_and_config.py` | 9 | 9 |
| Unit | `unit/test_repositories.py` | 10 | 10 |
| **Unit total** | | **91** | **91** |
| Integration | `integration/test_auth_flow.py` | 9 | 9 |
| Integration | `integration/test_case_flows.py` | 10 | 10 |
| Integration | `integration/test_admin_and_platform.py` | 11 | 11 |
| Integration | `integration/test_resilience.py` | 4 | 4 |
| **Integration total** | | **34** | **34** |
| Security: Spoofing | `security/test_s_spoofing.py` | 37 | 37 |
| Security: Tampering | `security/test_t_tampering.py` | 17 | 17 |
| Security: Repudiation | `security/test_r_repudiation.py` | 6 | 6 |
| Security: Information disclosure | `security/test_i_information_disclosure.py` | 9 | 9 |
| Security: Denial of service | `security/test_d_denial_of_service.py` | 5 | 5 |
| Security: Elevation of privilege | `security/test_e_elevation_of_privilege.py` | 14 | 14 |
| **Security total** | | **88** | **88** |
| End-to-end (Chromium) | `e2e/test_user_journeys.py` | 7 | 7 |
| **Grand total** | | **220** | **220** |

## 2. Detailed results

"Actual" describes what the test observed in this run. Test IDs and pytest names are listed in the Test Plan.

### 2.1 Unit tests

| ID | Test | Expected | Actual | Result |
|---|---|---|---|---|
| UT-01 | bcrypt hashing | `$2b$` hash, different salt each time, only the right password verifies, bad input returns False | As expected; 72-byte and malformed inputs return False | Pass |
| UT-02 | Password policy | Short, long, common, decorated and personal passwords rejected; passphrase accepted | 8 weak patterns and 3 personal-detail cases rejected; passphrase accepted | Pass |
| UT-03 | Fernet round trip | Text (including Telugu) decrypts back; equal texts give different tokens | As expected | Pass |
| UT-04 | Tamper and wrong key | `DecryptionError`; display shows placeholder | As expected | Pass |
| UT-05 | Key rotation | Old token readable with both keys; rotated token readable with new key only | As expected | Pass |
| UT-06 | Audit chain | Keyed deterministic hash; rows linked; chain verifies; details cut to 200 characters; unknown actions rejected | As expected | Pass |
| UT-07 | Workflow rules | Only the 8 allowed transitions succeed; the other 4 raise `CaseRuleError`; archived cases read-only | 12 status pairs checked, all as expected | Pass |
| UT-08 | Reference | `SSC-YYYY-NNNNN` and a "created" history entry | As expected | Pass |
| UT-09 | Permission matrix | Owner, assignee and admin allowed; all others denied | As expected | Pass |
| UT-10 | Registration form | Invalid Student ID, email, mismatched or weak passwords, missing consent, markup in name rejected | As expected | Pass |
| UT-11 | Case and admin forms | Category and status allow-lists, lengths and consent enforced; student fields required for students | As expected (after fix D-1) | Pass |
| UT-12 | Safe redirect | Only local paths allowed | 3 allowed, 10 hostile targets blocked | Pass |
| UT-13 | Start-up checks | Missing or weak secrets stop start-up; production is default | As expected | Pass |
| UT-14 | Identity repository | Lock after 5 failures, session version change invalidates tokens | As expected | Pass |
| UT-15 | Case repository | No plain text in `_enc` columns; export has no notes; purge removes only old archived cases | As expected (after fix D-2) | Pass |

### 2.2 Integration tests

| ID | Test | Expected | Actual | Result |
|---|---|---|---|---|
| IT-01 | Registration | Student row with bcrypt hash and consent time; duplicates refused | As expected | Pass |
| IT-02 | Login and logout | Each role reaches its dashboard; events audited; GET logout gives 405 | As expected | Pass |
| IT-03 | Submit request | Owner from session even when `student_user_id` is posted; audit has category only | As expected | Pass |
| IT-04 | View own case | 200 and `case_viewed` audited | As expected | Pass |
| IT-05 | Student reply | Awaiting Student becomes In Progress; closed case refuses reply | As expected | Pass |
| IT-06 | Assignment | Placeholder cannot be submitted; assignment shown to the caseworker; audited | As expected | Pass |
| IT-07 | Status update | Student sees new status and message; "New" and "Approved" refused | As expected | Pass |
| IT-08 | Internal note | Shown to staff and admin; ciphertext in database; not in audit log | As expected | Pass |
| IT-09 | Archive | Open case refused; closed case archived and read-only; student keeps read access | As expected | Pass |
| IT-10 | User management | One-time password works and forces a change; role change ends old session; deactivate blocks login; unlock and reset work | As expected | Pass |
| IT-11 | Audit viewer | Filters work; integrity check passes | As expected | Pass |
| IT-12 | Password change | Other device signed out; old password stops working | As expected | Pass |
| IT-13 | My data export | Only own cases; no note text; no hash | As expected | Pass |
| IT-14 | CLI | All commands work; deleted audit row reported as "BROKEN at entry 3" | As expected (after fixes D-2 and D-5) | Pass |
| IT-15 | Separate databases | identity.db: users; cases.db: cases, case_updates, internal_notes; audit.db: audit_log | As expected | Pass |
| IT-R | Resilience | Audit failure logged as CRITICAL while the page still loads; race gives friendly message | As expected | Pass |

### 2.3 Security tests (STRIDE)

| ID | Threat | Expected | Actual | Result |
|---|---|---|---|---|
| ST-01 | T-21 | 17 pages and 8 actions redirect to login without a session | 25 of 25 redirected | Pass |
| ST-02 | T-01 | Locked after 5 failures for 15 minutes; right password refused while locked | Locked; 6 `login_failed` and 1 `account_locked` events | Pass |
| ST-03 | T-16 | 11th login and 6th registration in a minute get 429; other address unaffected | As expected | Pass |
| ST-04 | T-13 | Same message for unknown and wrong | Identical flash HTML | Pass |
| ST-05 | T-11 | No plain password in identity.db | Only 60-character `$2b$` hashes | Pass |
| ST-06 | T-02 | Planted session values removed at login | Removed; new `_user_id` set | Pass |
| ST-07 | T-02 | Logged out after 16 minutes idle or 8 hours 1 minute total | Both expired and audited; 14 minutes idle stays logged in | Pass |
| ST-08 | T-02 | HttpOnly and SameSite always; Secure and HTTPS redirect in production | As expected | Pass |
| ST-09 | T-03 | Missing or forged token gives 400 on login, request form and logout | As expected; valid token accepted | Pass |
| ST-10 | T-09 | Other student's case gives 404 for view and reply; scanning finds nothing | All 404; audited; no reply stored | Pass |
| ST-11 | T-10 | Note absent from student case page, dashboard, My data and download | Absent from all four | Pass |
| ST-12 | T-15 | Staff get 403 for others' cases | 403 twice, 404 for missing case; 3 denials audited | Pass |
| ST-13 | T-20 | Registration with role fields stays Student | Student; admin page 403 | Pass |
| ST-14 | T-21 | Students and staff get 403 on 7 admin GET and 9 admin POST routes | 16 of 16 refused for each role, each audited | Pass |
| ST-15 | T-04 | 6 SQL injection payloads cannot log in | All "Login failed"; 5 users still present | Pass |
| ST-16 | T-04 | Payloads in 4 admin filters | 200, no hash leaked, data intact | Pass |
| ST-17 | T-12 | Script and image payloads escaped on 6 pages | No live markup found; CSP without unsafe-inline | Pass |
| ST-18 | T-12, T-22 | Security headers and HSTS | All present | Pass |
| ST-19 | T-11 | No plain text of request, note or message in cases.db | None found; Fernet tokens present | Pass |
| ST-20 | T-06, T-07, T-08, T-14 | 12 required actions audited; triggers block changes; edit/delete/relink detected; no secrets in log | As expected | Pass |
| ST-21 | T-23 | Four off-site `next` values ignored; local value honoured | As expected | Pass |
| ST-22 | T-13 | Generic 500, 404 and 405 pages | No "Traceback", exception name or message | Pass |
| ST-23 | T-05, T-06 | Forged fields ignored; 403 for students and unassigned staff; 405 for GET; edited ciphertext shows placeholder | As expected | Pass |
| ST-24 | T-17 | 413 for 70 KB body; long fields not stored; hostile page numbers handled | As expected | Pass |
| ST-25 | T-19 | Admin cannot demote or deactivate self; last-admin rule; demoted admin signed out | As expected | Pass |
| ST-26 | T-01, T-21 | Deactivated user logged out on next request | As expected | Pass |
| ST-27 | T-24 | Bandit no medium/high; pip-audit clean | As expected (Section 4) | Pass |

### 2.4 End-to-end tests (Chromium)

| ID | Journey | Expected | Actual | Result |
|---|---|---|---|---|
| E2E-01 | Register and submit | Account created; request listed as New and "Not yet assigned" | As expected | Pass |
| E2E-02 to 04 | Full lifecycle across three roles | Assignment, message, note hidden from student, reply reopens, close, archive, read-only | As expected | Pass |
| E2E-05 | IDOR in address bar; lockout and unlock | 404 page; "Locked until" shown to admin; unlock lets the user in | As expected | Pass |
| E2E-06 | Back after logout; audit check; phone layout | No case text after Back; integrity passed; page width 390 px | As expected | Pass |

## 3. Coverage

Branch coverage was measured with pytest-cov (`--cov=app --cov-branch`). Summary (full table in
`webapp_documentation/evidence/coverage_summary.txt`):

| Module group | Coverage |
|---|---|
| `models/` (repositories), `security/`, `forms/`, `student/`, `staff/`, `main/`, `db.py`, `utils.py` | 100 percent |
| `auth/routes.py`, `casework/routes.py`, `cli.py`, `config.py`, `__init__.py` | 97 to 100 percent |
| `audit.py` | 96 percent |
| `admin/routes.py` | 93 percent |
| **Total** | **99 percent** |

The lines not covered are defensive branches that cannot be reached through the normal pages, for
example `abort(400)` when the one-click admin forms fail CSRF validation (CSRF is off in most
integration tests and the CSRF behaviour itself is proven in ST-09), and the "already active" message
for a re-activation request sent twice. These were reviewed and judged low risk.

## 4. Static analysis and dependency audit

| Tool | Scope | Result | Evidence |
|---|---|---|---|
| Bandit 1.9.4 | `app/`, `scripts/`, `serve.py`, `wsgi.py` (2823 lines) | First run: 2 low-severity B105 findings ("possible hardcoded password") on the audit action names `password_changed` and `password_reset_by_admin`. Both are labels, not secrets, so they were suppressed with `# nosec B105` and a comment. Final run: no issues | `webapp_documentation/evidence/bandit_report.txt` |
| pip-audit 2.10.1 | `requirements.txt` and `requirements-dev.txt` | No known vulnerabilities found | `webapp_documentation/evidence/pip_audit_runtime.txt`, `webapp_documentation/evidence/pip_audit_dev.txt` |

All SQL in the code uses fixed query text with bound parameters, so Bandit's SQL injection check
(B608) had nothing to report. No `nosec` markers were needed for SQL.

## 5. Defects found by testing and how they were fixed

Each defect was fixed on its own branch or commit, and the whole suite was run again afterwards
(regression testing).

| ID | Found by | Defect | Fix | Commit |
|---|---|---|---|---|
| D-1 | UT-11 | Admin could create a student account without a Student ID: the inline WTForms check never ran because `Optional()` stops the validator chain, and the database CHECK constraint then raised a server error | Rule moved to a form-level `validate()` | `6bb5325` |
| D-2 | IT-14 | `purge-archived --days 0` missed a case archived in the same second (one-second timestamps, `<` comparison) | Query changed to `<=` | `91aebc1` |
| D-3 | ST-08 / ST-18 design review | The shared Talisman object kept the settings of the last app created, so a production app in the same process could change another app's headers | One Talisman instance per app | `81eecf3` |
| D-4 | Test run profiling | App start-up took about 1 second because each `CREATE` ran in its own transaction | Each schema runs in one transaction (start-up about 0.16 seconds) | `94834df` |
| D-5 | UI review and IT-14 | CLI commands failed under the test CLI runner ("working outside of application context") | `with_appcontext` on every command | `c116f8a` |

Two problems were in the tests rather than the application and were corrected in the tests: an audit
filter test used an email that really contained "%", and three end-to-end selectors matched two
elements (Playwright strict mode).

## 6. Screenshot evidence

Screenshots were taken from the running application with a Playwright capture script (kept in the Git history)
(Playwright, synthetic demo data). All 20 are in `webapp_documentation/screenshots/`.

| Evidence | Screenshot |
|---|---|
| Generic login error after lockout (ST-02, ST-04) | ![Lockout](screenshots/17_login_locked_generic_message.png) |
| Administrator sees the locked account and can unlock it | ![Locked user](screenshots/18_admin_user_locked.png) |
| Student changing the case number gets "Page not found" (ST-10) | ![IDOR](screenshots/09_idor_not_found.png) |
| Caseworker refused a case assigned to someone else (ST-12) | ![Staff 403](screenshots/12_staff_access_denied.png) |
| Audit log integrity check passed (ST-20) | ![Audit](screenshots/19_admin_audit_verified.png) |
| Staff case page with internal notes (staff only) | ![Staff case](screenshots/11_staff_case_with_notes.png) |
| Student view of the same case: message visible, no notes (ST-11) | ![Student case](screenshots/07_student_case_awaiting.png) |
| Server-side validation messages | ![Validation](screenshots/03_register_validation.png) |
| Phone layout (390 px) | ![Mobile](screenshots/20_mobile_student_dashboard.png) |

## 7. Limitations of testing

1. **No load testing.** Rate limits were tested for correctness, not under heavy concurrent traffic.
   The in-memory limiter store works per process; with several worker processes a shared store
   (for example Redis) is needed. This is listed in the Deployment Guide.
2. **No dynamic scan or manual penetration test.** OWASP ZAP was not run. The STRIDE tests cover the
   same attack classes from inside the test client, but a DAST scan against a deployed copy is
   recommended before go-live.
3. **HTTPS tested through configuration.** Secure cookies, the HTTPS redirect and HSTS were tested with
   the production configuration in the Flask test client, not through a real TLS proxy.
4. **Accessibility.** Labels, focus styles and phone layout were checked, and the end-to-end tests use
   label-based selectors, but no screen reader or WCAG audit tool was used.
5. **Single developer.** There was no independent tester or code reviewer; Bandit and the security
   tests partly make up for this.
