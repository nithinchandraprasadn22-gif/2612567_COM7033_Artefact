# Submission Checklist and Evidence Map

**Student:** NENAVATH NITHIN CHANDRA PRASAD (Student ID 2612567)
**Module:** COM7033 Secure Software Development, Assessment 1

This page maps every requirement in the assessment brief and the client scenario to the place in the
repository where it is met, so a marker can find the evidence quickly.

## 1. Deliverables

| Requirement | Evidence |
|---|---|
| GitHub repository with the artefact | This repository (`app/`, `wsgi.py`, `serve.py`) |
| Documentation and project files | `webapp_documentation/` (SSDLC documents, diagrams, screenshots, evidence) |
| Clear commit history showing development and version control practice | `git log --graph --oneline --all`: `main`, `develop`, a `feature/` branch for each piece of work and a `fix/` branch for each defect or correction, all merged with `--no-ff`, a `release/1.0.0` branch, release tags from `v1.0.0` onwards, detailed commit messages |
| AI use statement | Submitted separately on Moodle as supporting evidence (not kept in this repository) |
| Zipped copy for Moodle | `2612567_COM7033_Artefact.zip` (without `.env`, databases, virtual environment or caches) |

## 2. Scenario: SSDLC products

| SSDLC stage | Product | Evidence |
|---|---|---|
| Requirements analysis | Functional, security and ethical requirements; stakeholders | `webapp_documentation/01_Requirements_Specification.md` Sections 2, 6, 8, 9 |
| Planning | Milestones, resources, preliminary threat analysis, risk assessment | `webapp_documentation/02_Project_Plan_and_Risk_Assessment.md` |
| Design | Architecture, UML and DFD diagrams, trust boundaries, secure design decisions | `webapp_documentation/03_Design_Document.md`, `webapp_documentation/diagrams/` |
| Implementation | Flask app, secure coding, **separate databases**, **encryption** | `app/`; `app/db.py` and `app/schema/` (identity.db, cases.db, audit.db); `app/security/crypto.py` |
| Testing | CRUD, authentication and STRIDE-based threat testing | `webapp_documentation/04_Test_Plan.md`, `webapp_documentation/05_Test_Report.md`, `tests/` |
| Deployment | Secure server and database setup; optional containerisation discussed | `webapp_documentation/06_Deployment_Guide.md` |
| Evaluation and maintenance | Effectiveness of controls, risk assessment, ethical reflection | `webapp_documentation/07_Evaluation_Report.md` |

## 3. Scenario: core business logic requirements

| Requirement | Evidence |
|---|---|
| 1. Business requirements: how users apply for and monitor support; how admins manage records, users and oversight; data operations; role distinctions; audit needs | Requirements Specification Sections 3 to 6 (BR-1 to BR-10, UC-01 to UC-10, US-01 to US-13, FR-01 to FR-20) |
| 2. Data classification; CIA requirements; justification of authentication, authorisation, encryption, storage and session controls | Requirements Specification Sections 7 and 8 (SR-01 to SR-21 with justification) |
| 3. STRIDE; threats from business processes; trust boundaries; mitigations linked to threats | Requirements Specification Section 10; Design Document Section 6 (TB-1 to TB-4, STRIDE per element, T-01 to T-24 with mitigations); DFD diagram |
| 4. Ethics, legal expectations, secure coding standards, transparency, accountability and auditability | Requirements Specification Section 9 (ER-01 to ER-10); Evaluation Report Section 6 |
| 5. Evaluation of mitigation, residual risks, trade-offs, justified decisions | Evaluation Report Sections 2 to 5 |

## 4. Marking criteria: Distinction (70%)

| Criterion | Evidence |
|---|---|
| Clearly defined trust boundaries and justified controls | Design Document 6.1 (TB-1 to TB-4) and 6.3; architecture and DFD diagrams |
| Professionally designed, fully functional app with a customised, polished interface | Custom stylesheet (`app/static/css/app.css`), role dashboards, `webapp_documentation/screenshots/`, end-to-end tests E2E-01 to E2E-06 |
| Secure and scalable data storage, designed and justified | Design Document Section 5 (three databases, constraints, indexes, encryption, scalability path) |
| More than two secure programming techniques justified against threats | README Section 2 and the traceability matrix: hashing, encryption, CSRF, input validation, parameterised SQL, RBAC and object checks, secure sessions, security headers, rate limiting, audit chain |
| At least eight detailed commits | More than 60 commits with detailed messages |
| Comprehensive comments and multiple unit tests across features | Comments in every module explaining the security reasoning; 91 unit tests in 8 files |
| README with purpose, setup and security considerations | `README.md` |

## 5. Marking criteria: Exceptional Distinction (80%+)

| Criterion | Evidence |
|---|---|
| Comprehensive business and security requirements, traceable scenario → needs → threats → mitigations | Requirements Specification Section 11 (traceability matrix to tests) |
| Critical evaluation of residual risks, usability/performance/security trade-offs and justified decisions | Evaluation Report Sections 3 to 5, with measured figures |
| Advanced or third-party security solutions with rationale | Flask-Login, Flask-WTF, Flask-Limiter, flask-talisman, bcrypt, `cryptography` (MultiFernet), HMAC audit chain; rationale in `app/extensions.py`, the Project Plan Section 4 and the Design Document Section 8 |
| Efficient, modular, scalable code following professional and secure coding standards | Application factory, blueprints, repository layer, allow-list constants; Bandit clean; OWASP Top 10:2025 and ASVS mapping in Evaluation Report 6.3 |
| Active, well-structured repository with a branching strategy and iterative commits | Project Plan 2.1; Git history; issue tracker with defects found by testing |
| Unit, integration and end-to-end tests showing robustness | 220 tests: 91 unit, 34 integration, 88 security, 7 end-to-end; 99 percent coverage |

## 6. Before you submit (brief)

| Check | Status |
|---|---|
| Every required part completed | Done (Sections 1 to 5) |
| Files use the required format and naming | Zip named with the Student ID |
| Checked against learning outcomes and marking criteria | Sections 4 and 5 |
| Sources cited and AI use acknowledged | Harvard references in the Evaluation Report, Requirements and Design documents; AI use statement submitted separately on Moodle |
| Final files opened and checked | App started from a clean copy following this README; all tests passed |
| Uploaded to Moodle before the deadline | Student action |
