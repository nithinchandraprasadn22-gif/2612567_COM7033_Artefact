#!/usr/bin/env bash
# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
# Creates the work items from docs/issue_tracker.md as GitHub issues and closes
# them as completed, so the GitHub Issues tab mirrors the tracked work.
# Run once, after pushing the repository and logging in with: gh auth login
set -euo pipefail
create_closed() {
  local title="$1" body="$2"
  url=$(gh issue create --title "$title" --body "$body")
  gh issue close "$url" --reason completed --comment "Completed. See docs/issue_tracker.md for details."
  echo "created and closed: $url"
}
create_closed "ISS-01: Write requirements specification and traceability matrix" "Type: Documentation. Worked on in branch feature/requirements-analysis."
create_closed "ISS-02: Write project plan and risk register" "Type: Documentation. Worked on in branch feature/requirements-analysis."
create_closed "ISS-03: Application factory, configuration and three separate databases" "Type: Feature. Worked on in branch feature/core-platform."
create_closed "ISS-04: Field-level encryption with key rotation" "Type: Security. Worked on in branch feature/core-platform."
create_closed "ISS-05: Tamper-evident audit log" "Type: Security. Worked on in branch feature/core-platform."
create_closed "ISS-06: Registration, login, logout, lockout and rate limiting" "Type: Security. Worked on in branch feature/authentication."
create_closed "ISS-07: Session timeout and session renewal" "Type: Security. Worked on in branch feature/authentication."
create_closed "ISS-08: Student request submission and tracking" "Type: Feature. Worked on in branch feature/student-cases."
create_closed "ISS-09: Staff case workflow and internal notes" "Type: Feature. Worked on in branch feature/staff-workflow."
create_closed "ISS-10: Admin oversight: users, roles, assignment, archive, audit viewer" "Type: Feature. Worked on in branch feature/admin-oversight."
create_closed "ISS-11: Security headers, CSP and safe error handling" "Type: Security. Worked on in branches feature/core-platform and feature/authentication."
create_closed "ISS-12: Polished, accessible and responsive interface" "Type: Feature. Worked on in branch feature/ui-polish."
create_closed "ISS-13: Unit and integration tests" "Type: Testing. Worked on in branch feature/test-suite."
create_closed "ISS-14: STRIDE-based security tests" "Type: Testing. Worked on in branch feature/test-suite."
create_closed "ISS-15: End-to-end browser tests" "Type: Testing. Worked on in branch feature/e2e-tests."
create_closed "ISS-16: Static analysis and dependency scan, fix findings" "Type: Security. Worked on in branch fix/scan-findings."
create_closed "ISS-17: Design document and diagrams" "Type: Documentation. Worked on in branches feature/secure-design and feature/design-diagrams."
create_closed "ISS-18: Test plan and test report" "Type: Documentation. Worked on in branch feature/test-docs."
create_closed "ISS-19: Deployment guide, evaluation report and AI statement" "Type: Documentation. Worked on in branch feature/final-docs."
create_closed "ISS-20: Release v1.0.0" "Type: Release. Worked on in branch release/1.0.0."
create_closed "ISS-21: CLI commands fail outside an application context" "Defect found by UI review / IT-14. Fixed in commit 4cfb69b with a regression test run."
create_closed "ISS-22: Admin form allowed a student account without Student ID" "Defect found by UT-11. Fixed in commit c0c74a2 with a regression test run."
create_closed "ISS-23: Retention purge missed cases archived in the same second" "Defect found by IT-14. Fixed in commit 59df598 with a regression test run."
create_closed "ISS-24: Shared Talisman instance kept the last app's settings" "Defect found by Security test design. Fixed in commit 77848bd with a regression test run."
create_closed "ISS-25: Slow start-up: schema created one statement per transaction" "Defect found by Profiling. Fixed in commit f38e51b with a regression test run."
create_closed "ISS-26: Waitress dropped forwarded headers behind the reverse proxy" "Defect found by Deployment check. Fixed in commit 42dfbd2 with a regression test run."
