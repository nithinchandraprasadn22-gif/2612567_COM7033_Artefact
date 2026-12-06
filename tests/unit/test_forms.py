# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Unit tests for server-side form validation (UT-10, UT-11).

Written with unittest.TestCase and a setUp method, the style used in the
module's Week 9 testing labs. pytest runs these tests as well.
"""

import shutil
import tempfile
import unittest
from pathlib import Path

from werkzeug.datastructures import MultiDict

from app import create_app
from app.forms.admin_forms import AdminUserForm
from app.forms.auth_forms import RegistrationForm
from app.forms.case_forms import CaseForm, StatusForm

VALID_REGISTRATION = {
    "full_name": "Asha Verma",
    "email": "asha@student.example.ac.uk",
    "student_number": "2100001",
    "course": "BSc Nursing",
    "password": "copper-meadow-violin-77",
    "confirm_password": "copper-meadow-violin-77",
    "accept_privacy": "y",
}


class FormTestCase(unittest.TestCase):
    def setUp(self):
        # A fresh app with temporary databases for each test.
        self.tmp = Path(tempfile.mkdtemp())
        self.app = create_app("testing", {
            "IDENTITY_DB_PATH": str(self.tmp / "i.db"),
            "CASES_DB_PATH": str(self.tmp / "c.db"),
            "AUDIT_DB_PATH": str(self.tmp / "a.db"),
        })
        self.ctx = self.app.test_request_context("/", method="POST")
        self.ctx.push()

    def tearDown(self):
        self.ctx.pop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def form(self, form_class, data):
        return form_class(formdata=MultiDict(data))


class TestRegistrationForm(FormTestCase):
    """UT-10: registration validation rules."""

    def test_valid_registration_passes(self):
        self.assertTrue(self.form(RegistrationForm, VALID_REGISTRATION).validate())

    def test_student_id_must_be_seven_digits(self):
        for bad in ("123456", "12345678", "21000A1", ""):
            form = self.form(RegistrationForm, dict(VALID_REGISTRATION, student_number=bad))
            self.assertFalse(form.validate(), bad)
            self.assertTrue(form.student_number.errors)

    def test_invalid_email_rejected(self):
        form = self.form(RegistrationForm, dict(VALID_REGISTRATION, email="not-an-email"))
        self.assertFalse(form.validate())
        self.assertIn("valid email", " ".join(form.email.errors))

    def test_passwords_must_match(self):
        form = self.form(RegistrationForm, dict(VALID_REGISTRATION, confirm_password="different-phrase-99"))
        self.assertFalse(form.validate())
        self.assertTrue(form.confirm_password.errors)

    def test_weak_password_rejected_with_policy_message(self):
        form = self.form(RegistrationForm, dict(VALID_REGISTRATION, password="Password2026!",
                                                confirm_password="Password2026!"))
        self.assertFalse(form.validate())
        self.assertIn("common word", " ".join(form.password.errors))

    def test_privacy_notice_must_be_accepted(self):
        data = dict(VALID_REGISTRATION)
        data.pop("accept_privacy")
        form = self.form(RegistrationForm, data)
        self.assertFalse(form.validate())
        self.assertTrue(form.accept_privacy.errors)

    def test_name_allows_international_names_but_not_markup(self):
        self.assertTrue(self.form(RegistrationForm, dict(VALID_REGISTRATION, full_name="José O'Neil-Kumar")).validate())
        form = self.form(RegistrationForm, dict(VALID_REGISTRATION, full_name="<b>Asha</b>"))
        self.assertFalse(form.validate())

    def test_university_domain_enforced_when_configured(self):
        self.app.config["STUDENT_EMAIL_DOMAIN"] = "student.example.ac.uk"
        self.assertTrue(self.form(RegistrationForm, VALID_REGISTRATION).validate())
        form = self.form(RegistrationForm, dict(VALID_REGISTRATION, email="asha@gmail.example.com"))
        self.assertFalse(form.validate())

    def test_whitespace_is_stripped(self):
        form = self.form(RegistrationForm, dict(VALID_REGISTRATION, email="  asha@student.example.ac.uk  "))
        self.assertTrue(form.validate())
        self.assertEqual(form.email.data, "asha@student.example.ac.uk")


class TestCaseForms(FormTestCase):
    """UT-11: support request and status form validation."""

    VALID = {"category": "Wellbeing", "subject": "Need someone to talk to",
             "description": "I have been feeling very low for a few weeks.", "consent": "y"}

    def test_valid_case_passes(self):
        self.assertTrue(self.form(CaseForm, self.VALID).validate())

    def test_category_must_be_on_allow_list(self):
        form = self.form(CaseForm, dict(self.VALID, category="Admin"))
        self.assertFalse(form.validate())

    def test_description_length_limits(self):
        self.assertFalse(self.form(CaseForm, dict(self.VALID, description="too short")).validate())
        self.assertFalse(self.form(CaseForm, dict(self.VALID, description="x" * 4001)).validate())

    def test_consent_required(self):
        data = dict(self.VALID)
        data.pop("consent")
        self.assertFalse(self.form(CaseForm, data).validate())

    def test_status_must_be_one_of_four(self):
        self.assertTrue(self.form(StatusForm, {"status": "Awaiting Student"}).validate())
        self.assertFalse(self.form(StatusForm, {"status": "Approved"}).validate())

    def test_admin_user_form_requires_student_fields_for_students(self):
        base = {"full_name": "New Person", "email": "new@example.ac.uk", "role": "student"}
        form = self.form(AdminUserForm, base)
        self.assertFalse(form.validate())
        self.assertTrue(form.student_number.errors and form.course.errors)
        self.assertTrue(self.form(AdminUserForm, dict(base, role="staff")).validate())
        self.assertFalse(self.form(AdminUserForm, dict(base, role="superuser")).validate())


if __name__ == "__main__":
    unittest.main(verbosity=2)
