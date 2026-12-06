# Issue Tracker

Work items for SSCMS. Each item is worked on in its own branch and referenced in commit
messages (for example `Refs ISS-05`). The same items can be created as GitHub issues with
`scripts/create_github_issues.sh` once the repository is pushed to GitHub.

| ID | Title | Type | Branch | Status |
|---|---|---|---|---|
| ISS-01 | Write requirements specification and traceability matrix | Documentation | `feature/requirements-analysis` | Done |
| ISS-02 | Write project plan and risk register | Documentation | `feature/requirements-analysis` | Done |
| ISS-03 | Application factory, configuration and three separate databases | Feature | `feature/core-platform` | Done |
| ISS-04 | Field-level encryption with key rotation | Security | `feature/core-platform` | Done |
| ISS-05 | Tamper-evident audit log | Security | `feature/core-platform` | Done |
| ISS-06 | Registration, login, logout, lockout and rate limiting | Security | `feature/authentication` | Done |
| ISS-07 | Session timeout and session renewal | Security | `feature/authentication` | Done |
| ISS-08 | Student request submission and tracking | Feature | `feature/student-cases` | Done |
| ISS-09 | Staff case workflow and internal notes | Feature | `feature/staff-workflow` | Done |
| ISS-10 | Admin oversight: users, roles, assignment, archive, audit viewer | Feature | `feature/admin-oversight` | Done |
| ISS-11 | Security headers, CSP and safe error handling | Security | `feature/core-platform`, `feature/authentication` | Done |
| ISS-12 | Polished, accessible and responsive interface | Feature | `feature/ui-polish` | Done |
| ISS-13 | Unit and integration tests | Testing | `feature/test-suite` | Done |
| ISS-14 | STRIDE-based security tests | Testing | `feature/test-suite` | Done |
| ISS-15 | End-to-end browser tests | Testing | `feature/e2e-tests` | Done |
| ISS-16 | Static analysis and dependency scan, fix findings | Security | `fix/scan-findings` | Done |
| ISS-17 | Design document and diagrams | Documentation | `feature/secure-design`, `feature/design-diagrams` | Done |
| ISS-18 | Test plan and test report | Documentation | `feature/test-docs` | Done |
| ISS-19 | Deployment guide, evaluation report and AI statement | Documentation | `feature/final-docs` | Done |
| ISS-20 | Release v1.0.0 | Release | `release/1.0.0` | Done |

## Defects raised during testing

| ID | Title | Found by | Fix commit | Status |
|---|---|---|---|---|
| ISS-21 | CLI commands fail outside an application context | UI review / IT-14 | `4856a11` | Done |
| ISS-22 | Admin form allowed a student account without Student ID | UT-11 | `106abb5` | Done |
| ISS-23 | Retention purge missed cases archived in the same second | IT-14 | `0cee82b` | Done |
| ISS-24 | Shared Talisman instance kept the last app's settings | Security test design | `c12d769` | Done |
| ISS-25 | Slow start-up: schema created one statement per transaction | Profiling | `8f83960` | Done |
| ISS-26 | Waitress dropped forwarded headers behind the reverse proxy | Deployment check | `10bd5ef` | Done |
