# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Command line tools for operators (run with: flask --app wsgi <command>).

These are maintenance tasks that should not be reachable from the web:
creating the databases and the first administrator, loading synthetic
demo data, rotating the encryption key, checking the audit chain and
removing archived cases after the retention period.
"""

from datetime import timedelta

import click
from flask import current_app
from flask.cli import with_appcontext

from . import db
from .audit import record_event, verify_chain
from .constants import (AUDIT_CASE_ASSIGNED, AUDIT_CASE_CREATED, AUDIT_CASE_PURGED,
                        AUDIT_KEY_ROTATED, AUDIT_USER_CREATED, OUTCOME_SUCCESS,
                        ROLE_ADMIN, ROLE_STAFF, ROLE_STUDENT, STATUS_AWAITING_STUDENT,
                        STATUS_CLOSED, STATUS_IN_PROGRESS)
from .models import cases as case_repo
from .models import users as user_repo
from .security.crypto import get_cipher
from .security.passwords import check_password_policy, hash_password
from .utils import to_iso, utc_now

# Demo passwords are published in the README for marking. seed-demo refuses
# to run with the production configuration, so they can never reach a live
# system.
DEMO_PASSWORDS = {
    ROLE_ADMIN: "Harbour-Lantern-Seven-42",
    ROLE_STAFF: "Orchard-Copper-Violin-18",
    ROLE_STUDENT: "Meadow-River-Pencil-93",
}


def register_commands(app):
    app.cli.add_command(init_db_command)
    app.cli.add_command(create_admin_command)
    app.cli.add_command(seed_demo_command)
    app.cli.add_command(rotate_key_command)
    app.cli.add_command(verify_audit_command)
    app.cli.add_command(purge_archived_command)


@click.command("init-db")
@with_appcontext
def init_db_command():
    """Create the three databases and their tables (safe to run again)."""
    db.init_schema(current_app)
    click.echo("Databases ready: identity.db, cases.db, audit.db")


@click.command("create-admin")
@with_appcontext
@click.option("--email", prompt=True, help="Email address of the administrator")
@click.option("--name", prompt="Full name", help="Full name of the administrator")
@click.password_option(help="Password (asked twice, input hidden)")
def create_admin_command(email, name, password):
    """Create the first administrator account."""
    problems = check_password_policy(password, email=email, full_name=name)
    if problems:
        raise click.ClickException(" ".join(problems))
    if user_repo.email_exists(email):
        raise click.ClickException("An account with this email already exists.")
    user_id = user_repo.create_user(email, name, ROLE_ADMIN, hash_password(password))
    record_event(AUDIT_USER_CREATED, actor_email="cli", target_type="user", target_id=user_id,
                 details={"role": ROLE_ADMIN, "source": "create-admin"})
    click.echo(f"Administrator {email} created.")


@click.command("seed-demo")
@with_appcontext
def seed_demo_command():
    """Load clearly synthetic demo users and cases (development only)."""
    if current_app.config.get("ENV_NAME") == "production":
        raise click.ClickException("seed-demo is disabled with the production configuration.")
    if user_repo.email_exists("admin@example.ac.uk"):
        raise click.ClickException("Demo data is already loaded.")

    def make_user(email, name, role, number=None, course=None):
        user_id = user_repo.create_user(email, name, role, hash_password(DEMO_PASSWORDS[role]),
                                        student_number=number, course=course,
                                        privacy_accepted=(role == ROLE_STUDENT))
        record_event(AUDIT_USER_CREATED, actor_email="cli", target_type="user", target_id=user_id,
                     details={"role": role, "source": "seed-demo"})
        return user_repo.get_by_id(user_id)

    admin = make_user("admin@example.ac.uk", "Priya Nair", ROLE_ADMIN)
    kiran = make_user("kiran.rao@example.ac.uk", "Kiran Rao", ROLE_STAFF)
    lee = make_user("lee.park@example.ac.uk", "Lee Park", ROLE_STAFF)
    asha = make_user("asha.verma@student.example.ac.uk", "Asha Verma", ROLE_STUDENT, "2100001", "BSc Nursing")
    ben = make_user("ben.cole@student.example.ac.uk", "Ben Cole", ROLE_STUDENT, "2100002", "BA History")
    chen = make_user("chen.wei@student.example.ac.uk", "Chen Wei", ROLE_STUDENT, "2100003", "MSc Data Science")

    def new_case(student, category, subject, description):
        case_id, reference = case_repo.create_case(student.id, category, subject, description)
        record_event(AUDIT_CASE_CREATED, actor_id=student.id, actor_email=student.email, actor_role=student.role,
                     target_type="case", target_id=case_id, details={"reference": reference, "category": category})
        return case_id

    def assign(case_id, staff):
        case_repo.assign_case(case_repo.get_case(case_id), staff.id, admin)
        record_event(AUDIT_CASE_ASSIGNED, actor_id=admin.id, actor_email=admin.email, actor_role=admin.role,
                     target_type="case", target_id=case_id, details={"to_staff_id": staff.id})

    # All names, emails, Student IDs and stories below are invented.
    c1 = new_case(asha, "Academic", "Extension request for clinical placement report",
                  "My placement finished a week late because the ward was short of mentors. "
                  "I would like to ask for a one week extension for the reflective report.")
    c2 = new_case(asha, "Wellbeing", "Feeling anxious before exams",
                  "I have been finding it hard to sleep and concentrate before the January exams. "
                  "I would like to talk to someone about coping strategies.")
    c3 = new_case(ben, "Financial", "Question about the hardship fund",
                  "My part-time hours were cut and I am struggling to pay rent this month. "
                  "Can I apply to the hardship fund and what evidence is needed?")
    c4 = new_case(ben, "Accommodation", "Damp in my room in Hall B",
                  "There is black mould on the wall next to my bed and the window does not close properly.")
    c5 = new_case(chen, "Disability", "Exam adjustments for dyslexia",
                  "I have a diagnostic report for dyslexia and would like extra time and a separate room in exams.")
    new_case(chen, "Other", "Library access out of hours",
             "Is it possible to get swipe access to the library after 10pm for dissertation work?")

    assign(c1, kiran)
    assign(c2, kiran)
    assign(c3, lee)
    assign(c5, kiran)
    assign(c4, lee)

    case_repo.change_status(case_repo.get_case(c1), kiran, STATUS_IN_PROGRESS,
                            "Thank you Asha. I have contacted your module leader about the extension.")
    case_repo.add_note(case_repo.get_case(c1), kiran, "Module leader confirmed placement delay was outside the student's control.")
    case_repo.change_status(case_repo.get_case(c2), kiran, STATUS_AWAITING_STUDENT,
                            "Would you be available for a call on Tuesday or Wednesday afternoon?")
    case_repo.add_note(case_repo.get_case(c2), kiran, "No immediate risk identified. Offer counselling referral at the call.")
    case_repo.change_status(case_repo.get_case(c3), lee, STATUS_IN_PROGRESS,
                            "Yes, you can apply. Please have your last three bank statements ready.")
    case_repo.change_status(case_repo.get_case(c4), lee, STATUS_CLOSED,
                            "Estates have treated the mould and repaired the window. Please tell us if it comes back.")
    case_repo.add_note(case_repo.get_case(c4), lee, "Estates job reference EST-5531 completed.")
    case_repo.archive_case(case_repo.get_case(c4), admin)
    case_repo.add_note(case_repo.get_case(c5), kiran, "Diagnostic report seen. Recommend 25 percent extra time and a smaller room.")

    click.echo("Demo data loaded: 1 administrator, 2 staff, 3 students, 6 cases.")
    for role, password in DEMO_PASSWORDS.items():
        click.echo(f"  {role:8} password: {password}")


@click.command("rotate-key")
@with_appcontext
def rotate_key_command():
    """Re-encrypt every encrypted field with the first key in FIELD_ENCRYPTION_KEYS.

    Steps: 1) put a new key FIRST in the list and keep the old key after it,
    2) run this command, 3) remove the old key from the list.
    """
    count = case_repo.rotate_encryption(get_cipher())
    record_event(AUDIT_KEY_ROTATED, actor_email="cli", details={"values_rewritten": count})
    click.echo(f"Re-encrypted {count} stored values with the primary key.")


@click.command("verify-audit")
@with_appcontext
def verify_audit_command():
    """Check the audit log hash chain. Exit code 1 if it is broken."""
    result = verify_chain()
    if result["ok"]:
        click.echo(f"Audit log OK: {result['checked']} entries verified. Last hash {result['last_hash']}")
        return
    raise click.ClickException(
        f"Audit log BROKEN at entry {result['first_bad_id']}: {result['reason']} "
        f"({result['checked']} earlier entries are valid)"
    )


@click.command("purge-archived")
@with_appcontext
@click.option("--days", type=int, default=None, help="Retention period in days (default: RETENTION_DAYS)")
@click.option("--yes", is_flag=True, help="Do not ask for confirmation")
def purge_archived_command(days, yes):
    """Delete archived cases older than the retention period (UK GDPR storage limitation)."""
    days = days if days is not None else current_app.config["RETENTION_DAYS"]
    if days < 0:
        raise click.ClickException("--days must be zero or more.")
    cutoff = to_iso(utc_now() - timedelta(days=days))
    if not yes:
        click.confirm(f"Permanently delete cases archived before {cutoff}?", abort=True)
    removed = case_repo.purge_archived_before(cutoff)
    for case_id, reference in removed:
        record_event(AUDIT_CASE_PURGED, outcome=OUTCOME_SUCCESS, actor_email="cli", target_type="case",
                     target_id=case_id, details={"reference": reference, "retention_days": days})
    click.echo(f"Removed {len(removed)} archived case(s).")
