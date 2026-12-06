# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""End-to-end tests: real user journeys in a real browser (E2E-01 to E2E-06)."""

import re

import pytest
from playwright.sync_api import expect

from tests.e2e.conftest import log_in

pytestmark = pytest.mark.e2e


def test_e2e01_new_student_registers_and_submits_a_request(live_server, new_page):
    """E2E-01: register -> log in -> submit request -> see it on the dashboard."""
    page = new_page()
    page.goto(live_server.url + "/")
    page.get_by_role("link", name="Create a student account").click()
    page.get_by_label("Full name").fill("Divya Menon")
    page.get_by_label("University email address").fill("divya.menon@student.example.ac.uk")
    page.get_by_label("Student ID").fill("2100077")
    page.get_by_label("Course (programme of study)").fill("BA English Literature")
    page.get_by_label("Password", exact=True).fill("quiet-harbour-melon-58")
    page.get_by_label("Confirm password").fill("quiet-harbour-melon-58")
    page.get_by_label(re.compile("I have read the privacy notice")).check()
    page.get_by_role("button", name="Create account").click()
    expect(page.get_by_text("Your account has been created")).to_be_visible()

    log_in(page, live_server, "divya.menon@student.example.ac.uk", "quiet-harbour-melon-58")
    expect(page.get_by_role("heading", name="Hello, Divya")).to_be_visible()
    page.get_by_role("link", name="New support request").click()
    page.get_by_label("Support category").select_option("Financial")
    page.get_by_label("Subject").fill("Laptop broke before deadline")
    page.get_by_label("Describe what you need help with").fill(
        "My laptop stopped working and I cannot afford a repair before my essay deadline.")
    page.get_by_label(re.compile("I agree that the Student Support Service")).check()
    page.get_by_role("button", name="Submit request").click()
    expect(page.get_by_text(re.compile(r"Your request SSC-\d{4}-\d{5} has been submitted"))).to_be_visible()
    page.get_by_role("navigation").get_by_role("link", name="My requests").click()
    row = page.get_by_role("row", name=re.compile("Laptop broke before deadline"))
    expect(row).to_contain_text("New")
    expect(row).to_contain_text("Not yet assigned")


def test_e2e02_to_e2e04_full_case_lifecycle_across_three_roles(live_server, new_page):
    """E2E-02..04: student submits, admin assigns, staff works the case with a
    message and an internal note, the student sees the message but never the
    note, replies, staff closes and admin archives."""
    student, admin, staff = new_page(), new_page(), new_page()

    # Student submits a request.
    log_in(student, live_server, "chen")
    student.get_by_role("link", name="New support request").click()
    student.get_by_label("Support category").select_option("Accommodation")
    student.get_by_label("Subject").fill("Heating not working in flat")
    student.get_by_label("Describe what you need help with").fill(
        "The radiator in my room has not worked for five days and it is very cold.")
    student.get_by_label(re.compile("I agree that")).check()
    student.get_by_role("button", name="Submit request").click()
    reference = re.search(r"SSC-\d{4}-\d{5}", student.locator(".flash").inner_text()).group(0)
    case_url = student.url

    # E2E-02: admin finds the unassigned case and assigns it.
    log_in(admin, live_server, "admin")
    expect(admin.get_by_role("heading", name="Service overview")).to_be_visible()
    admin.get_by_role("link", name="Assign new cases").click()
    admin.get_by_role("link", name=reference).click()
    admin.get_by_label("Assign to").select_option(label="Kiran Rao")
    admin.get_by_role("button", name="Assign case").click()
    expect(admin.locator(".flash")).to_have_text(f"Case {reference} is now assigned to Kiran Rao.")

    # E2E-03: caseworker asks the student for information and adds a note.
    log_in(staff, live_server, "kiran")
    staff.get_by_role("link", name=reference).click()
    staff.get_by_label("New status").select_option("Awaiting Student")
    staff.get_by_label("Message to the student (optional)").fill("Which flat number and block are you in?")
    staff.get_by_role("button", name="Update case").click()
    expect(staff.locator(".flash")).to_have_text("Status changed from New to Awaiting Student.")
    staff.get_by_label("Internal note").fill("Estates already aware of boiler fault in Block C.")
    staff.get_by_role("button", name="Add internal note").click()
    expect(staff.get_by_text("Estates already aware of boiler fault in Block C.")).to_be_visible()

    # E2E-04: the student sees the message but never the internal note.
    student.goto(case_url)
    expect(student.get_by_text("Which flat number and block are you in?")).to_be_visible()
    expect(student.get_by_text("The support team is waiting for information from you.")).to_be_visible()
    assert "boiler fault" not in student.content()
    assert "Internal staff notes" not in student.content()
    student.get_by_label("Your reply").fill("Flat 12, Block C.")
    student.get_by_role("button", name="Send reply").click()
    expect(student.locator(".page-head .badge")).to_have_text("In Progress")

    # Staff closes, admin archives.
    staff.reload()
    staff.get_by_label("New status").select_option("Closed")
    staff.get_by_label("Message to the student (optional)").fill("Engineer fixed the boiler today.")
    staff.get_by_role("button", name="Update case").click()
    expect(staff.locator(".flash")).to_have_text("Status changed from In Progress to Closed.")
    admin.reload()
    admin.get_by_role("button", name="Archive this case").click()
    expect(admin.locator(".flash")).to_contain_text(f"Case {reference} has been archived")
    expect(admin.get_by_role("button", name="Update case")).to_have_count(0)

    # The archived case is read-only for the caseworker as well.
    staff.reload()
    expect(staff.get_by_role("button", name="Update case")).to_have_count(0)


def test_e2e05_student_cannot_open_another_students_case(live_server, new_page):
    """E2E-05: changing the case number in the address bar shows 'Page not found'."""
    page = new_page()
    log_in(page, live_server, "ben")
    response = page.goto(live_server.url + "/student/cases/1")     # Asha's case
    assert response.status == 404
    expect(page.get_by_role("heading", name="Page not found")).to_be_visible()
    assert "clinical placement" not in page.content()
    assert page.goto(live_server.url + "/admin/").status == 403


def test_e2e05_account_lockout_in_the_browser(live_server, new_page):
    """E2E-05: five wrong passwords lock the account; the right one is then refused."""
    page = new_page()
    for _ in range(5):
        log_in(page, live_server, "lee", "not-the-right-password")
        expect(page.get_by_text(re.compile("Login failed"))).to_be_visible()
    log_in(page, live_server, "lee")
    expect(page.get_by_text(re.compile("Login failed"))).to_be_visible()
    expect(page.get_by_role("button", name="Log in")).to_be_visible()

    admin = new_page()
    log_in(admin, live_server, "admin")
    admin.goto(live_server.url + "/admin/users?q=lee.park")
    admin.get_by_role("link", name="Lee Park").click()
    expect(admin.get_by_text(re.compile("Locked until"))).to_be_visible()
    admin.get_by_role("button", name="Unlock account").click()
    expect(admin.get_by_text("Lee Park's account has been unlocked.")).to_be_visible()
    log_in(page, live_server, "lee")
    expect(page.get_by_role("heading", name="My assigned cases")).to_be_visible()


def test_e2e06_logout_and_back_button_do_not_reveal_data(live_server, new_page):
    """E2E-06: after logout on a shared PC, Back does not show the previous user's case."""
    page = new_page()
    log_in(page, live_server, "asha")
    page.goto(live_server.url + "/student/cases/2")
    expect(page.get_by_text("Feeling anxious before exams").first).to_be_visible()
    page.get_by_role("button", name="Log out").click()
    expect(page.get_by_text("You have been logged out.")).to_be_visible()
    page.go_back()
    assert "Feeling anxious before exams" not in page.content()
    expect(page.get_by_role("button", name="Log in")).to_be_visible()


def test_e2e06_admin_verifies_audit_integrity(live_server, new_page):
    page = new_page()
    log_in(page, live_server, "admin")
    page.get_by_role("link", name="Audit log", exact=True).click()
    page.get_by_role("button", name="Verify integrity").click()
    expect(page.get_by_text(re.compile(r"Integrity check passed: all \d+ entries"))).to_be_visible()


def test_e2e06_layout_works_on_a_phone(live_server, new_page):
    page = new_page(width=390, height=844)
    log_in(page, live_server, "asha")
    expect(page.get_by_role("heading", name="Hello, Asha")).to_be_visible()
    page.wait_for_load_state("load")          # stylesheet applied before measuring
    scroll_width = page.evaluate("document.documentElement.scrollWidth")
    assert scroll_width <= 390, "page must not scroll sideways on a phone"
