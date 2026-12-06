# Project Plan and Risk Assessment

**Project:** Student Support Case Management System (SSCMS)
**Author:** NENAVATH NITHIN CHANDRA PRASAD (Student ID 2612567)
**SSDLC stage:** Planning
**Version:** 1.0

---

## 1. Objectives

1. Replace the email and spreadsheet process with a secure Flask web application.
2. Protect special category data (wellbeing and disability details) through access control,
   encryption and auditing.
3. Show every SSDLC stage with evidence: requirements, plan, design, code, tests, deployment
   guide and evaluation.
4. Keep the work traceable from the client scenario to tests (see the RTM in the Requirements
   Specification).

## 2. Approach and methodology

The project follows the six SSDLC phases taught in the module (planning and requirements,
design, implementation, testing, deployment, maintenance) with a **shift-left** approach:
threats are identified before code is written, and security tests are written alongside
features rather than at the end.

Work is done in short iterations. Each iteration has its own Git feature branch, is merged into
`develop` when its tests pass, and `develop` is merged into `main` for a release. This keeps the
`main` branch always runnable.

### 2.1 Branching strategy

| Branch | Purpose | Merged into |
|---|---|---|
| `main` | Stable, released code only. Tagged releases (for example `v1.0.0`). | Not merged anywhere |
| `develop` | Integration branch. All features meet here and the full test suite must pass. | `main` at release |
| `feature/<name>` | One feature or document set per branch (for example `feature/authentication`). | `develop` with a merge commit (`--no-ff`) so the history shows each feature |
| `fix/<name>` | Corrections found by tests or security scans. | `develop` |
| `release/<version>` | Final checks before a release. | `main` and back into `develop` |

Commit messages use a short summary line followed by a body that explains what changed and why.
Work items are tracked in `webapp_documentation/issue_tracker.md` and referenced from commits.

## 3. Milestones

Durations are planned working days for one developer.

| ID | Milestone | SSDLC phase | Deliverables | Exit criteria | Planned effort |
|---|---|---|---|---|---|
| M1 | Requirements analysis | Requirements | Requirements Specification, RTM | Every scenario attribute and business rule mapped to a requirement | 2 days |
| M2 | Planning and risk assessment | Planning | This document, issue tracker | Risks rated and owners assigned | 1 day |
| M3 | Secure design | Design | Design Document, architecture, use case, ER, DFD and workflow diagrams, STRIDE model | Every STRIDE threat has a control and a test idea | 2 days |
| M4 | Core platform | Implementation | App factory, configuration, three databases, encryption and audit modules | Unit tests for crypto and audit pass | 2 days |
| M5 | Authentication and sessions | Implementation | Register, login, logout, lockout, rate limit, session timeout | Security tests ST-02 to ST-09 pass | 2 days |
| M6 | Case management features | Implementation | Student, staff and admin features, UI | Integration tests IT-01 to IT-13 pass | 4 days |
| M7 | Hardening | Implementation | Security headers, error handling, logging, CLI tools | Bandit has no medium or high findings | 1 day |
| M8 | Testing | Testing | Unit, integration, security and end-to-end tests, coverage report, scan reports, Test Report | All tests pass, coverage above 90 percent | 3 days |
| M9 | Deployment and evaluation | Deployment, maintenance | Deployment Guide, Evaluation Report, AI statement, README | Clean install from README works | 2 days |
| M10 | Release | Release | `v1.0.0` tag, zip of artefact, presentation and demonstration script | Final checklist complete | 1 day |

## 4. Resources

| Resource | Use | Reason for choice |
|---|---|---|
| Python 3.12, Flask 3.1 | Web application | Taught in the module, lightweight, well documented |
| SQLite (three database files) | Identity, case and audit storage | Taught in the module; no separate server, ACID transactions, easy to set up for marking; files can be secured and backed up separately |
| Flask-Login | Session-based authentication | Taught in the module (secure coding practices table) |
| Flask-WTF / WTForms | Forms, validation, CSRF | Standard Flask extension with built-in CSRF tokens |
| bcrypt | Password hashing | Taught in the module; slow, salted hashing |
| cryptography (Fernet / MultiFernet) | Field-level encryption | Taught in the module; authenticated encryption, key rotation support |
| Flask-Limiter | Rate limiting | Brute-force and flooding defence |
| flask-talisman | Security headers and CSP | Sets CSP, HSTS and frame options in one place |
| python-dotenv | Load secrets from `.env` | Taught in the module (secrets management) |
| pytest, pytest-cov, Playwright | Unit, integration, security and end-to-end tests with coverage | pytest and the Flask test client are taught in Week 9; Playwright drives a real browser |
| Bandit, pip-audit | Static analysis and dependency scanning | Both named in the module's secure coding tools table |
| Git and GitHub | Version control, branching, history | Required by the brief |
| draw.io | Diagrams | Free, exports editable `.drawio` files |
| Hardware | One Windows development machine | Enough for SQLite and local testing |

## 5. Preliminary threat analysis

Before design, the main assets, entry points and attackers were listed, following the module's
threat modelling steps (identify assets, draw the data flows, apply STRIDE, rate the risk,
derive requirements).

| Assets | Entry points | Likely threat actors |
|---|---|---|
| Support descriptions and internal notes (special category data) | Login and registration forms | External attacker using leaked password lists |
| Student identity data | Case submission and reply forms | Curious or malicious student trying other case IDs |
| User accounts and roles | Staff case update and note forms | Insider (staff member) browsing cases without a reason |
| Audit trail | Admin user and case management forms | Insider trying to hide an action |
| Encryption keys and session secret | URL parameters (case IDs, filters, `next`) | Automated bots flooding the login page |
| Availability of the service | Database files and backups on the server | Anyone who obtains a copy of a backup |

The detailed STRIDE analysis per data flow is in the Design Document, Section 6.

## 6. Risk assessment

Risk level uses the module's matrix of **Likelihood × Impact**.

| Impact \ Likelihood | Low | Medium | High |
|---|---|---|---|
| **Low** | Monitor | Monitor | Mitigate |
| **Medium** | Monitor | Mitigate | Mitigate |
| **High** | Mitigate | Mitigate | Urgent fix |

### 6.1 Risk register (security risks)

"Inherent" is the rating before controls; "Residual" is the rating after the planned controls.

| Risk ID | Threat (STRIDE) | Likelihood | Impact | Inherent level | Mitigation (requirement) | Residual level |
|---|---|---|---|---|---|---|
| R-01 | Password guessing / credential stuffing (S) | High | High | Urgent fix | bcrypt, policy, lockout, rate limit (SR-01 to SR-03) | Mitigate (no MFA yet) |
| R-02 | SQL injection (T, I) | Medium | High | Mitigate | Parameterised queries everywhere (SR-10) | Monitor |
| R-03 | IDOR on case IDs (I) | High | High | Urgent fix | Object-level checks on every case route (SR-06) | Monitor |
| R-04 | Internal notes shown to students (I) | Medium | High | Mitigate | Notes loaded only in staff/admin views (SR-07) | Monitor |
| R-05 | Stolen database file or backup (I) | Medium | High | Mitigate | Field encryption, separate databases, keys outside files (SR-11, SR-12) | Mitigate (metadata such as category is not encrypted) |
| R-06 | Stored XSS in descriptions (I, E) | Medium | High | Mitigate | Auto-escaping, validation, CSP (SR-09, SR-14) | Monitor |
| R-07 | CSRF on staff and admin actions (S, T) | Medium | Medium | Mitigate | CSRF tokens, POST only, SameSite cookies (SR-08) | Monitor |
| R-08 | Session hijacking on shared PCs (S) | Medium | High | Mitigate | Short idle timeout, session renewal, cookie flags, HTTPS (SR-04, SR-17) | Mitigate |
| R-09 | Log tampering / repudiation (R) | Low | High | Mitigate | Append-only hash-chained audit DB (SR-13) | Monitor (a database owner could rebuild the whole chain) |
| R-10 | Privilege escalation to admin (E) | Medium | High | Mitigate | Role from server only, role decorators (SR-05) | Monitor |
| R-11 | Login flooding / service disruption (D) | Medium | Medium | Mitigate | Rate limits, request size limits, pagination (SR-03, SR-20) | Monitor (in-memory limiter store is per process) |
| R-12 | Category reveals special category data (I) | Medium | Medium | Mitigate | Access control on every query; encrypted disk recommended in deployment | Mitigate (accepted trade-off for filtering) |
| R-13 | Vulnerable dependency (E) | Medium | High | Mitigate | Pinned versions, pip-audit, Bandit (SR-18) | Monitor |
| R-14 | Secret key or encryption key leaked through Git (I) | Low | High | Mitigate | `.env` ignored, `.env.example` only, startup checks (SR-16) | Monitor |
| R-15 | Data held longer than needed (legal) | Medium | Medium | Mitigate | Archive and purge command, retention policy (ER-06) | Monitor |

### 6.2 Project risks

| Risk ID | Risk | Likelihood | Impact | Level | Response |
|---|---|---|---|---|---|
| P-01 | Feature scope grows beyond the time available | Medium | Medium | Mitigate | Fixed scope in Requirements Specification; extras recorded as improvements |
| P-02 | Loss of encryption key makes case data unreadable | Low | High | Mitigate | Key backup steps in Deployment Guide; rotation command keeps old keys readable |
| P-03 | Library update breaks the application | Low | Medium | Monitor | Pinned versions; full test suite run before upgrade |
| P-04 | Real personal data used in testing by mistake | Low | High | Mitigate | Only synthetic seed data with an `example.ac.uk` domain |
| P-05 | Loss of source code | Low | High | Mitigate | Git history with remote repository on GitHub |

## 7. Quality and security gates

A feature branch is merged into `develop` only when:

1. All existing and new tests pass (`pytest`).
2. New code has comments that explain the security reasoning.
3. Bandit shows no medium or high severity findings.
4. Any new route has a role check and, where it touches a case, an object-level check.

A release is merged into `main` only when the full test suite, coverage report, Bandit and
pip-audit results are recorded in the Test Report.

## 8. Communication and documentation

All SSDLC documents are kept in `webapp_documentation/` beside the code, so that documentation and code change
together in the same commits. The README explains setup, testing, demo accounts and security
considerations for the marker and for future maintainers.
