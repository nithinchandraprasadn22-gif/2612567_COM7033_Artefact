# Changelog

## v1.1.0 (6 December 2026)

- Every source file (Python, templates, stylesheet, SQL and shell script) starts with the author's name and Student ID.
- README: repository link, clone and run steps, demo data reset, common problems and the full project structure.
- The AI use statement is submitted separately on Moodle and is no longer kept in the repository.
- Commit references in the documents match the published history.
- Test and scan evidence re-run on this version: 220 tests passed, 99 percent coverage, Bandit and pip-audit clean.
- No change to application behaviour.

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
- CLI commands outside an application context (`4856a11`)
- Student accounts without Student ID from the admin form (`106abb5`)
- Retention purge boundary of one second (`0cee82b`)
- Shared Talisman settings between apps (`c12d769`)
- Slow schema creation (`8f83960`)
- Forwarded headers dropped by Waitress behind a proxy (`10bd5ef`)
