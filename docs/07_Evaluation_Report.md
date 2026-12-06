# Evaluation Report

**Project:** Student Support Case Management System (SSCMS)
**Author:** NENAVATH NITHIN CHANDRA PRASAD (Student ID 2612567)
**SSDLC stage:** Evaluation and Maintenance
**Version:** 1.0

---

## 1. Purpose

This report evaluates how well the security requirements of SSCMS reduce the risks identified in
the threat model, which risks remain, and which trade-offs were made between usability, performance
and security. It also reflects on the ethical, legal and professional duties of handling student
support data. The evaluation uses three kinds of evidence: the test results (220 tests passing,
99 percent branch-weighted coverage, Test Report Section 1), measurements taken on the development
machine (Section 4), and comparison with current published guidance (Section 7).

## 2. How well the controls mitigate the risks

The table revisits the risk register from the Project Plan. "Evidence" names the tests that show the
control working. The residual rating uses the same Likelihood × Impact matrix.

| Risk | Control in SSCMS | Evidence | Effectiveness | Residual |
|---|---|---|---|---|
| R-01 Password guessing | bcrypt cost 12; 12-64 character policy with block list; lockout after 5 failures for 15 minutes; 10 login attempts per minute per address; one generic message; equal timing for unknown emails | UT-01, UT-02, ST-02, ST-03, ST-04, E2E-05 | High for online guessing. A single guess costs about 0.56 s of hashing and only 5 guesses are possible per 15 minutes per account | Medium: no multi-factor authentication; minimum length is below the newest NIST figure (Section 3) |
| R-02 SQL injection | Every query uses fixed SQL text with bound parameters; dynamic filters use `:value IS NULL OR column = :value`; `IN` lists use `json_each(?)` | ST-15, ST-16; Bandit found no B608 issue | High. There is no place where input becomes SQL text | Low |
| R-03 IDOR | `load_case_for()` checks owner or assignee on every case route; students get 404; denials audited | UT-09, ST-10, ST-12, E2E-05 | High. Scanning every case number from one student account returned nothing | Low |
| R-04 Notes shown to students | Notes in a separate table, loaded only by staff/admin code paths; not in the export | ST-11, IT-13, E2E-04 | High. The student code path never queries the notes table | Low |
| R-05 Stolen database file | Fernet encryption of subject, description, messages and notes; keys in the environment; three separate files | ST-19, UT-03 to UT-05 | High for free text. A copied `cases.db` showed no plain text | Medium: category, dates and IDs are not encrypted; `identity.db` holds names and emails in plain text |
| R-06 Stored XSS | Jinja2 auto-escaping; no `|safe` on user data; CSP `script-src 'self'` with no inline script | ST-17, ST-18 | High, with two independent layers | Low |
| R-07 CSRF | CSRFProtect on every POST (including login and logout), the synchronizer token pattern recommended by OWASP (OWASP Cheat Sheet Series, n.d.-b, "Synchronizer Token Pattern"); SameSite=Lax cookie as defence in depth | ST-09 | High | Low |
| R-08 Session hijacking | Session cleared at login; strong session protection; 15 minute idle and 8 hour absolute timeouts; HttpOnly, Secure, SameSite; `session_version` | ST-06, ST-07, ST-08, ST-26, IT-12 | Good | Medium: Flask's cookie session is signed but not encrypted, and cannot be revoked one by one on the server (Section 3) |
| R-09 Log tampering | Separate `audit.db`; UPDATE/DELETE triggers; HMAC chain with a key outside the database; `verify-audit` | ST-20, UT-06, IT-14 | Good. Edits, deletions and forged hashes in the file were all detected | Low to medium: removal of the newest rows is detected only if the last hash is kept elsewhere |
| R-10 Privilege escalation | Role set only by the server; `@role_required` on every route; role changes end old sessions | ST-13, ST-14, ST-25 | High | Low |
| R-11 Flooding | Flask-Limiter on login and registration; 64 KB body limit; pagination | ST-03, ST-24 | Medium. Limits protect the two most attractive endpoints | Medium: in-memory counters are per process; no protection against large distributed attacks |
| R-12 Category reveals health data | Access control on every query; staff-only labelling | ST-10, ST-12 | Partial. The design accepts this risk so that staff can filter and report by category | Medium |
| R-13 Vulnerable dependency | Pinned versions; pip-audit; Bandit | ST-27 | Good at the time of release | Medium over time; needs the weekly pip-audit job |
| R-14 Secrets in Git | `.env` ignored; `.env.example` only; start-up refuses weak secrets | UT-13; `git log` contains no `.env` | High | Low |
| R-15 Over-retention | Archive for Closed cases only; `purge-archived` with audited deletions | IT-09, IT-14, UT-15 | Good, once the job is scheduled | Low |

In summary, the controls for the scenario's most serious business risks (another student reading a
case, staff notes reaching a student, and a leaked spreadsheet-style copy of the data) were proven by
tests and rate as low residual risk. The remaining medium risks are mostly about authentication
strength and operating the service at scale.

## 3. Residual risks and limitations

1. **No multi-factor authentication (MFA).** The module's own use case example asks for MFA for
   administrators. SSCMS relies on passwords, lockout and rate limiting. NIST SP 800-63B-4 asks for a
   minimum of 15 characters when a password is the only factor (Temoshok et al., 2025, section 3.1.1.2
   "Password Verifiers"). SSCMS uses 12, which was the module's acceptance criterion. Adding TOTP-based
   MFA for staff and administrators, or raising the minimum to 15 for single-factor accounts, would close
   this gap. MFA for administrators is the first recommended improvement because they can read every case.
2. **bcrypt rather than Argon2id.** OWASP now lists Argon2id first and describes bcrypt as suitable
   "for legacy systems" with a work factor of 10 or more and a 72-byte limit (OWASP Cheat Sheet Series,
   n.d.-a, "Introduction"). SSCMS meets both conditions (cost 12, longer input rejected), and bcrypt is
   the method taught in the module. A migration path is simple: verify the old bcrypt hash at the next
   login, then store an Argon2id hash.
3. **Metadata is not encrypted.** Category, status, dates, IDs and the audit log's IP addresses are in
   plain text so that SQL can filter, sort and count them. A copied `cases.db` would reveal that, for
   example, user 17 has a Disability case. Full-file encryption (SQLCipher or an encrypted volume) would
   cover this and is recommended in the Deployment Guide.
4. **Client-side session cookie.** The Flask session is signed but readable. It holds only the user ID,
   session version, timestamps and CSRF token, not case data. Individual sessions cannot be revoked on the
   server, only all sessions of a user (by raising `session_version`). A server-side session store would
   allow single-session revocation.
5. **Audit log tail truncation.** The hash chain detects any edit or deleted row in the middle, but if
   someone with file access deletes the newest rows, the remaining chain is still valid. The daily
   `verify-audit` job records the last hash outside the server to detect this (Deployment Guide 4.2).
   A write-once external log store would be stronger.
6. **Administrators see everything.** Oversight needs this, but it is a concentration of privilege. Every
   view is audited, and there is no "auditor" role separate from administrators. Separation of duties
   could be improved by a read-only auditor role that alone can see the audit log.
7. **Cross-database integrity.** SQLite cannot enforce foreign keys between the three files, so the
   application enforces them (owner from the session, assignee checked as active staff). This is a
   trade-off of data segregation and was tested (UT-07, ST-23).
8. **Lawful basis.** SSCMS records explicit consent before storing a request. The ICO notes that consent
   may not be freely given where the organisation has power over the person, as a university has over a
   student (ICO, n.d.-b, "(a) Explicit consent"). The Data Protection Act 2018, Schedule 1, Part 2,
   paragraphs 17 ("Counselling etc") and 18 ("Safeguarding of children and of individuals at risk") offer
   alternative conditions. The final choice of lawful basis belongs to the university's Data Protection
   Officer; the consent record remains useful for transparency either way.
9. **Single-server design.** SQLite and an in-memory rate limiter suit one Waitress process. Several
   processes would need Redis for rate limits and, at larger scale, PostgreSQL.
10. **Testing gaps.** No load test, dynamic scan (OWASP ZAP) or independent penetration test was carried
    out (Test Report Section 7).

## 4. Trade-offs between usability, performance and security

Figures were measured on the development machine (Windows Server 2025 virtual machine, Python 3.12.9).

| Decision | Security gain | Cost to usability or performance (measured where possible) | Judgement |
|---|---|---|---|
| bcrypt cost 12 | Each offline guess is expensive | **564 ms** per hash (cost 10: 135 ms; cost 13: 1117 ms). Only felt once per login | Accepted. OWASP advises under one second per hash; cost 13 would double login time for little gain |
| 15 minute idle timeout, 8 hour absolute | Short window for a session left open on a shared PC | Staff writing long notes may be logged out | Accepted. OWASP suggests 15 to 30 minutes idle for lower-risk apps and an absolute limit of 4 to 8 hours (OWASP Cheat Sheet Series, n.d.-c, "Session Expiration"). The data here is sensitive, so the lower end was chosen |
| Lockout after 5 failures for 15 minutes | Stops online guessing | A user (or an attacker who knows the email) can lock a real account (T-18) | Accepted with mitigations: the lock expires, admins can unlock, and the per-address rate limit slows a malicious locker. NCSC advises allowing 5 to 10 attempts if lockout is used (NCSC, 2018a, tip 2) |
| One generic login error | No user enumeration | Users are not told whether the email or the password was wrong | Accepted; the message explains the lockout rule |
| Field encryption | Copied database is unreadable | Cannot search inside descriptions with SQL. Measured cost is small: **0.02 ms** to encrypt and **0.01 ms** to decrypt a 4000-character field | Accepted. Lists decrypt only the 20 subjects shown per page; the all-cases page took **62 ms** with 1000 cases |
| Student list not paginated | None | A student with 1000 cases waits **204 ms**, because every subject is decrypted | Acceptable for real use (students have a handful of cases); pagination is an easy improvement |
| Per-event audit commit with `BEGIN IMMEDIATE` | Each action is durably recorded and the chain cannot fork | **16.6 ms** per audit event, mostly the disk sync | Accepted for a case-management workload. SQLite WAL mode would reduce this |
| Audit failure does not block the action ("fail open") | Service stays available if `audit.db` is locked or full | An action could happen without an audit row | Mitigated: the event is written to the application log at CRITICAL level and tested (IT-R). A stricter "fail closed" policy could be chosen for admin actions |
| No JavaScript | CSP can forbid all inline and third-party script | No live search or instant validation | Accepted; server-side validation messages are clear and the pages are fast |
| 404 instead of 403 for students | Case numbers cannot be probed | Slightly less helpful message | Accepted, as the IDOR cheat sheet recommends when existence is sensitive (OWASP Cheat Sheet Series, n.d.-d, "Fixing the code") |
| Three separate databases | Breach of one store does not expose the others; separate backup and permission policies | No database-level foreign keys or transactions across files | Accepted and covered by application checks and tests |
| Passphrase policy without composition rules | Long passwords are harder to guess | Fewer rules for users to remember | In line with NIST and NCSC, which advise against composition rules (Temoshok et al., 2025; NCSC, 2018a, tip 5) |

## 5. Justification of key design decisions

1. **Defence in depth around the most sensitive data.** A wellbeing description is protected by login,
   role check, object-level check, encryption at rest, output escaping and CSP. If any one layer fails, the
   others still protect the student. This follows the OWASP design principles taught in Week 4.
2. **Object-level checks in one function.** IDOR is the scenario's most likely attack, because case
   numbers are sequential and visible. OWASP Top 10:2025 ranks Broken Access Control first and names IDOR
   and the lack of record ownership checks as typical causes (OWASP, 2025a, "Description"). Putting the
   check in `load_case_for()` means every route uses the same tested rule.
3. **Separate databases.** The module's multiple-database strategy (Week 8) and the business impact of a
   single leaked spreadsheet led to segregation by sensitivity. Credentials, case data and the audit trail
   have different owners, backups and access needs.
4. **Tamper-evident audit.** The client's complaint was "poor auditing". A plain log table can be edited
   by anyone with database access; the keyed hash chain makes such edits visible, which supports
   non-repudiation (the Microsoft STRIDE mapping pairs repudiation with non-repudiation as the security
   property (Microsoft, 2025)).
5. **Traceability.** Every threat links to a requirement, a mitigation and a test. Tuma, Calikli and
   Scandariato (2018, section 4.1) recommend traceability between threats, security requirements and code
   as a gap in many threat analysis methods, and NIST's SSDF asks teams to track security requirements and
   design decisions (Souppaya, Scarfone and Dodson, 2022). Their review also notes that applying STRIDE to
   every DFD element can cause a "threat explosion" (section 3.5); SSCMS controlled this by grouping
   threats into 24 business-level threats.
6. **Standard libraries over custom security code.** Flask-Login, Flask-WTF, Flask-Limiter, flask-talisman,
   bcrypt and the `cryptography` library are widely reviewed. The only custom security mechanism is the
   audit chain, which is built from the standard `hmac` module and covered by tests.

## 6. Professional practice, ethics and compliance

### 6.1 Ethical responsibilities

Students who use this service may be anxious, unwell, in debt or disabled, and may be sharing information
they have not told anyone else. The main ethical duty is to make sure that sharing it does not cause new
harm. The design reflects this in concrete ways: only the people who need to see a case can see it; staff
notes are kept apart and staff are reminded to keep them factual because students can request them;
students can see and download what is held about them; the privacy notice explains who sees what and
points to urgent help (999 and Samaritans), because a support system must not delay help in a crisis;
names are validated in a way that accepts names from any language; and only synthetic data was used in
development and testing.

### 6.2 UK GDPR and the Data Protection Act 2018

| Principle or duty | Where it applies in SSCMS |
|---|---|
| Lawfulness, fairness and transparency, Article 5(1)(a) | Privacy notice at registration and on the request form; consent recorded with a timestamp |
| Special category data, Article 9(1) and 9(2)(a); DPA 2018 Schedule 1 | Health and disability details are special category data (ICO, n.d.-a, "What is health data?"); explicit consent captured; alternative conditions noted in Section 3 |
| Data minimisation, Article 5(1)(c) | No date of birth, address, phone number or documents collected; the ICO asks for the minimum, especially for special category data (ICO, n.d.-c) |
| Storage limitation, Article 5(1)(e) | Archive then purge after `RETENTION_DAYS`; the ICO points out that stored or archived data is still being processed (ICO, n.d.-d) |
| Integrity and confidentiality, Article 5(1)(f); security of processing, Article 32(1)(a)-(d) | Encryption, access control, tests, backups and restore testing |
| Accountability, Article 5(2) | Audit trail, SSDLC documents, traceability matrix, test evidence |
| Data protection by design and by default, Article 25 | Least-privilege defaults, encryption, no optional personal fields, production configuration as the default |
| Right of access, Article 15(1) and copy of the data, Article 15(3) | "My data" page and JSON download |
| Breach notification, Article 33(1) | Incident steps in the Deployment Guide: notify the regulator (the Information Commission, which replaced the Information Commissioner under the Data (Use and Access) Act 2025) within 72 hours unless the breach is unlikely to result in a risk to people |

### 6.3 Industry frameworks and standards

| Framework | How SSCMS meets it |
|---|---|
| OWASP Top 10:2025 (OWASP, 2025a) | A01 Broken Access Control: RBAC, object checks, CSRF tokens (CSRF is mapped to A01 in 2025). A02 Security Misconfiguration: secure defaults, debug off, start-up checks, security headers. A03 Software Supply Chain Failures: pinned dependencies, pip-audit. A04 Cryptographic Failures: bcrypt, Fernet, TLS, keys outside the code. A05 Injection: parameterised SQL, auto-escaping. A06 Insecure Design: STRIDE model and traceability before coding. A07 Authentication Failures: policy, lockout, rate limiting, session renewal. A08 Software or Data Integrity Failures: Fernet HMAC on stored text, keyed audit chain. A09 Security Logging and Alerting Failures: audit of all key events, CRITICAL alert on audit failure. A10 Mishandling of Exceptional Conditions: fail-secure error pages and decryption placeholder |
| OWASP ASVS 5.0.0 (OWASP, 2025b), target Level 2 | Chapters V6 Authentication, V7 Session Management, V8 Authorization, V11 Cryptography, V14 Data Protection and V16 Security Logging and Error Handling map to SR-01 to SR-21. Gaps against Level 2 are MFA (V6) and full data-at-rest encryption of metadata (V14) |
| NIST SSDF SP 800-218 (Souppaya, Scarfone and Dodson, 2022) | PO (Prepare the Organization): plan, branching strategy, quality gates. PS (Protect the Software): Git history, secrets outside the repository. PW (Produce Well-Secured Software): threat model, secure coding, tests, Bandit. RV (Respond to Vulnerabilities): pip-audit, defect fixes with regression tests, key rotation and incident steps |
| NCSC secure development and deployment guidance (NCSC, 2018b) | "Produce clean and maintainable code" (modular blueprints and repositories), "Protect your code repository" (no secrets in Git), "Continually test your security" (88 security tests), "Plan for security flaws" (key rotation, incident steps, audit verification) |
| Microsoft STRIDE (Microsoft, n.d.) | All six categories applied per DFD element, each linked to the property it threatens: authentication, integrity, non-repudiation, confidentiality, availability and authorisation (Microsoft, 2025) |
| BCS Code of Conduct (BCS, 2022) | 1(a) due regard for privacy, security and wellbeing; 2(c) keeping knowledge current (for example, checking the 2025 NIST and OWASP updates); 2(d) knowing and complying with legislation; 3(d) not disclosing confidential information; 3(e) not misrepresenting system performance, which is why the residual risks and test limitations are reported openly |

### 6.4 Transparency, accountability and auditability

Transparency is provided to students through the privacy notice, the status timeline and the data
export. Accountability is provided to the service through the audit log, which records who did what,
when, from where and with what outcome, without copying the sensitive content itself, as the OWASP
Logging Cheat Sheet advises (OWASP Cheat Sheet Series, n.d.-e, "Data to exclude"). Auditability is
provided to managers and investigators through the filtered audit viewer and the integrity check.
Within the project, the Git history, issue tracker and test evidence make the development process
itself auditable.

### 6.5 Reflection

The most useful lesson from this project was that tests found real defects that review alone had
missed: a validator that never ran, a one-second boundary in the retention purge, a shared settings
object, and a proxy configuration that would have broken HTTPS detection in production (Test Report
Section 5 and Deployment Guide 6.3). Another lesson was that "secure" is not fixed. Guidance published
in 2025 (NIST SP 800-63B-4 and the OWASP Password Storage Cheat Sheet) is stricter than the figures used
in the module, and a professional developer has a duty to report that difference honestly rather than
hide it. Finally, the hardest questions were not technical: who should be able to see a student's
disability details, and on what legal basis. These need the Data Protection Officer and the Student
Support managers, and the system has been designed so that their decisions (retention period, email
domain, roles) can be set without changing the code.

## 7. Recommended improvements (priority order)

| Priority | Improvement | Risk reduced |
|---|---|---|
| 1 | TOTP multi-factor authentication for administrators and staff | R-01, R-08 |
| 2 | Raise the single-factor password minimum to 15 characters, or require MFA | R-01 |
| 3 | Migrate password hashes from bcrypt to Argon2id at next login | R-01 |
| 4 | Encrypted storage volume or SQLCipher for full-file encryption, including metadata | R-05, R-12 |
| 5 | Server-side session store (allows single-session revocation) and Redis for rate limiting | R-08, R-11 |
| 6 | Read-only auditor role and an external write-once copy of the audit chain head | R-09, separation of duties |
| 7 | Email notifications through the university's mail service (status changes only, no case text) | Usability |
| 8 | OWASP ZAP scan in a CI pipeline (GitHub Actions) together with the existing tests, Bandit and pip-audit | R-13, testing gaps |
| 9 | SQLite WAL mode, and pagination on the student dashboard | Performance |

## 8. Conclusion

SSCMS meets the client's needs for a secure replacement of email and spreadsheets. The three risks that
matter most to students (another person reading their case, internal notes leaking, and a copied data
file exposing their details) are controlled by layered measures and proven by automated tests. The audit
trail answers the client's complaint about poor auditing with a record that is both complete and
tamper-evident. The remaining risks are known, rated and paired with clear next steps, with MFA for
administrators as the most important.

## References

BCS (2022) *Code of Conduct for BCS Members*. Version 8. BCS, The Chartered Institute for IT. Available at: https://www.bcs.org/media/2211/bcs-code-of-conduct.pdf (Accessed: 6 December 2026).

Data Protection Act 2018, c. 12, Schedule 1, Part 2, paragraphs 17 and 18. Available at: https://www.legislation.gov.uk/ukpga/2018/12/contents (Accessed: 6 December 2026).

ICO (n.d.-a) *What is special category data?* Information Commissioner's Office. Available at: https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/lawful-basis/special-category-data/what-is-special-category-data/ (Accessed: 6 December 2026).

ICO (n.d.-b) *What are the conditions for processing?* Information Commissioner's Office. Available at: https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/lawful-basis/special-category-data/what-are-the-conditions-for-processing/ (Accessed: 6 December 2026).

ICO (n.d.-c) *Principle (c): Data minimisation*. Information Commissioner's Office. Available at: https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/data-protection-principles/a-guide-to-the-data-protection-principles/data-minimisation/ (Accessed: 6 December 2026).

ICO (n.d.-d) *Principle (e): Storage limitation*. Information Commissioner's Office. Available at: https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/data-protection-principles/a-guide-to-the-data-protection-principles/storage-limitation/ (Accessed: 6 December 2026).

Microsoft (n.d.) *Microsoft Threat Modeling Tool threats*. Microsoft Learn. Available at: https://learn.microsoft.com/en-us/azure/security/develop/threat-modeling-tool-threats (Accessed: 6 December 2026).

Microsoft (2025) *Threat modeling framework*. Microsoft Learn training module, table "Security control categories". Available at: https://learn.microsoft.com/en-us/training/modules/tm-use-a-framework-to-identify-threats-and-find-ways-to-reduce-or-eliminate-risk/1b-threat-modeling-framework (Accessed: 6 December 2026).

NCSC (2018a) *Password policy: updating your approach*. National Cyber Security Centre. Available at: https://www.ncsc.gov.uk/collection/passwords/updating-your-approach (Accessed: 6 December 2026).

NCSC (2018b) *Secure development and deployment guidance*. National Cyber Security Centre. Available at: https://www.ncsc.gov.uk/collection/developers-collection (Accessed: 6 December 2026).

OWASP (2025a) *OWASP Top 10:2025*. OWASP Foundation. Available at: https://top10.owasp.org/2025/ (Accessed: 6 December 2026).

OWASP (2025b) *Application Security Verification Standard 5.0.0*. OWASP Foundation. Available at: https://asvs.owasp.org/ (Accessed: 6 December 2026).

OWASP Cheat Sheet Series (n.d.-a) *Password Storage Cheat Sheet*. Available at: https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html (Accessed: 6 December 2026).

OWASP Cheat Sheet Series (n.d.-b) *Cross-Site Request Forgery Prevention Cheat Sheet*. Available at: https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html (Accessed: 6 December 2026).

OWASP Cheat Sheet Series (n.d.-c) *Session Management Cheat Sheet*. Available at: https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html (Accessed: 6 December 2026).

OWASP Cheat Sheet Series (n.d.-d) *Insecure Direct Object Reference Prevention Cheat Sheet*. Available at: https://cheatsheetseries.owasp.org/cheatsheets/Insecure_Direct_Object_Reference_Prevention_Cheat_Sheet.html (Accessed: 6 December 2026).

OWASP Cheat Sheet Series (n.d.-e) *Logging Cheat Sheet*. Available at: https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html (Accessed: 6 December 2026).

Souppaya, M., Scarfone, K. and Dodson, D. (2022) *Secure Software Development Framework (SSDF) Version 1.1: Recommendations for Mitigating the Risk of Software Vulnerabilities*. NIST Special Publication 800-218. Gaithersburg, MD: National Institute of Standards and Technology. doi:10.6028/NIST.SP.800-218. Available at: https://csrc.nist.gov/pubs/sp/800/218/final (Accessed: 6 December 2026).

Temoshok, D., Fenton, J., Choong, Y.Y., Lefkovitz, N., Regenscheid, A., Galluzzo, R. and Richer, J. (2025) *Digital Identity Guidelines: Authentication and Authenticator Management*. NIST Special Publication 800-63B-4. Gaithersburg, MD: National Institute of Standards and Technology. doi:10.6028/NIST.SP.800-63b-4. Available at: https://pages.nist.gov/800-63-4/sp800-63b.html (Accessed: 6 December 2026).

Tuma, K., Calikli, G. and Scandariato, R. (2018) 'Threat analysis of software systems: a systematic literature review', *Journal of Systems and Software*, 144, pp. 275-294. doi:10.1016/j.jss.2018.06.073. Author preprint read at: https://autosec.se/wp-content/uploads/2018/04/SLR_threat_analysis_journal.pdf (Accessed: 6 December 2026).

UK GDPR (2016) *Regulation (EU) 2016/679 as retained in UK law (United Kingdom General Data Protection Regulation)*, Articles 5, 9, 15, 25, 32 and 33. Available at: https://www.legislation.gov.uk/eur/2016/679/contents (Accessed: 6 December 2026).
