# Changelog

## v1.0.2 (6 December 2026)

- Corrected two branch names in `docs/issue_tracker.md` and `scripts/create_github_issues.sh` (ISS-11 and ISS-17 named branches that were never created).
- No code change.

## v1.0.1 (6 December 2026)

- Corrected the bcrypt cost comment in `app/config.py` to the measured 0.56 s per hash.
- Corrected the branch count in `docs/00_Submission_Checklist.md`.
- No behaviour change; full test suite re-run.

## v1.0.0 (6 December 2026)

First release of the Student Support Case Management System.

### Features
- Student registration, request submission with explicit consent, case tracking, replies and "My data" export
- Caseworker dashboard, status workflow (New, In Progress, Awaiting Student, Closed) and internal staff notes
- Administrator oversight: all cases, assignment, archiving, user and role management, audit log viewer with integrity check
- Command-line tools: init-db, create-admin, seed-demo, rotate-key, verify-audit, purge-archived

### Security
- bcrypt password hashing and policy, lockout, rate limiting, secure sessions with idle and absolute timeouts
- Role-based and object-level access control (IDOR protection), CSRF tokens, server-side validation, parameterised SQL
- Fernet field encryption with key rotation, three separate databases, append-only HMAC-chained audit log
- Content Security Policy and security headers, generic error pages, secrets only from the environment

### Quality
- 220 automated tests (unit, integration, STRIDE security, end-to-end), 99 percent branch-weighted coverage
- Bandit and pip-audit clean

### Fixed during development (found by testing)
- CLI commands outside an application context (`4cfb69b`)
- Student accounts without Student ID from the admin form (`c0c74a2`)
- Retention purge boundary of one second (`59df598`)
- Shared Talisman settings between apps (`77848bd`)
- Slow schema creation (`f38e51b`)
- Forwarded headers dropped by Waitress behind a proxy (`42dfbd2`)
