# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Capture real screenshots of the running application for the documents.

It starts the app on 127.0.0.1 with temporary databases and the synthetic
demo data (flask seed-demo), then drives a headless Chromium browser with
Playwright through the main student, staff and admin pages, including the
security behaviour (lockout message, IDOR 'not found', audit integrity).

Usage:
    python scripts/capture_screenshots.py            # writes docs/screenshots/*.png
"""

import os
import re
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from playwright.sync_api import sync_playwright  # noqa: E402
from werkzeug.serving import make_server  # noqa: E402

from app import create_app  # noqa: E402
from app.cli import DEMO_PASSWORDS  # noqa: E402

OUT = ROOT / "docs" / "screenshots"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    data_dir = Path(tempfile.mkdtemp())
    app = create_app("testing", {
        "IDENTITY_DB_PATH": str(data_dir / "identity.db"),
        "CASES_DB_PATH": str(data_dir / "cases.db"),
        "AUDIT_DB_PATH": str(data_dir / "audit.db"),
        "WTF_CSRF_ENABLED": True,
    })
    print(app.test_cli_runner().invoke(args=["seed-demo"]).output.splitlines()[0])
    server = make_server("127.0.0.1", 0, app, threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"

    with sync_playwright() as p:
        browser = p.chromium.launch()

        def page(width=1366, height=820):
            return browser.new_context(viewport={"width": width, "height": height}).new_page()

        def login(pg, email, password):
            pg.goto(base + "/auth/login")
            pg.get_by_label("Email address").fill(email)
            pg.get_by_label("Password", exact=True).fill(password)
            pg.get_by_role("button", name="Log in").click()

        def shot(pg, name, full=True):
            pg.wait_for_load_state("load")
            pg.screenshot(path=str(OUT / f"{name}.png"), full_page=full)
            print("saved", name)

        public = page()
        public.goto(base + "/")
        shot(public, "01_landing")
        public.goto(base + "/auth/register")
        shot(public, "02_register")
        public.get_by_role("button", name="Create account").click()
        shot(public, "03_register_validation")

        # Student journey
        student = page()
        login(student, "asha.verma@student.example.ac.uk", DEMO_PASSWORDS["student"])
        shot(student, "04_student_dashboard")
        student.goto(base + "/student/cases/new")
        student.get_by_label("Support category").select_option("Wellbeing")
        student.get_by_label("Subject").fill("Struggling to keep up after illness")
        student.get_by_label("Describe what you need help with").fill(
            "I was ill for two weeks and I am behind on two modules. I would like advice on extensions.")
        shot(student, "05_student_new_request")
        student.get_by_label(re.compile("I agree that")).check()
        student.get_by_role("button", name="Submit request").click()
        shot(student, "06_student_request_submitted")
        student.goto(base + "/student/cases/2")
        shot(student, "07_student_case_awaiting")
        student.goto(base + "/student/my-data")
        shot(student, "08_student_my_data")
        response = student.goto(base + "/student/cases/3")       # Ben's case: IDOR attempt
        print("IDOR status", response.status)
        shot(student, "09_idor_not_found")

        # Staff journey
        staff = page()
        login(staff, "kiran.rao@example.ac.uk", DEMO_PASSWORDS["staff"])
        shot(staff, "10_staff_dashboard")
        staff.goto(base + "/staff/cases/2")
        shot(staff, "11_staff_case_with_notes")
        response = staff.goto(base + "/staff/cases/3")           # assigned to Lee, not Kiran
        print("staff unassigned status", response.status)
        shot(staff, "12_staff_access_denied")

        # Admin journey
        admin = page()
        login(admin, "admin@example.ac.uk", DEMO_PASSWORDS["admin"])
        shot(admin, "13_admin_overview")
        admin.goto(base + "/admin/cases")
        shot(admin, "14_admin_all_cases")
        admin.goto(base + "/admin/cases/7")
        admin.get_by_label("Assign to").select_option(label="Lee Park")
        admin.get_by_role("button", name="Assign case").click()
        shot(admin, "15_admin_case_assigned")
        admin.goto(base + "/admin/users")
        shot(admin, "16_admin_users")

        # Lockout as seen by the user, then by the admin
        attacker = page()
        for _ in range(5):
            login(attacker, "ben.cole@student.example.ac.uk", "wrong-password-guess")
        login(attacker, "ben.cole@student.example.ac.uk", DEMO_PASSWORDS["student"])
        shot(attacker, "17_login_locked_generic_message")
        admin.goto(base + "/admin/users?q=ben")
        admin.get_by_role("link", name="Ben Cole").click()
        shot(admin, "18_admin_user_locked")
        admin.goto(base + "/admin/audit")
        admin.get_by_role("button", name="Verify integrity").click()
        shot(admin, "19_admin_audit_verified")

        # Phone layout
        phone = page(390, 844)
        login(phone, "asha.verma@student.example.ac.uk", DEMO_PASSWORDS["student"])
        shot(phone, "20_mobile_student_dashboard")
        browser.close()
    server.shutdown()


if __name__ == "__main__":
    os.environ.setdefault("FLASK_CONFIG", "testing")
    main()
