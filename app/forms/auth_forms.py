# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Forms for login, registration and password change.

Notice that the registration form has NO role field. The role of a
self-registered account is always set to "student" in the route, so a
tampered request that adds role=admin has nothing to bind to
(elevation of privilege protection).
"""

import re

from flask import current_app
from flask_login import current_user
from flask_wtf import FlaskForm
from wtforms import BooleanField, PasswordField, StringField, SubmitField
from wtforms.validators import DataRequired, Email, EqualTo, Length, Regexp, ValidationError

from ..security.passwords import MAX_LENGTH, check_password_policy
from . import strip_whitespace

# Letters from any language, with spaces, apostrophes, hyphens and dots
# between them (for example "Nithin Chandra", "O'Neil", "Anne-Marie").
NAME_PATTERN = re.compile(r"^[^\W\d_]+(?:[ .'\-]+[^\W\d_]+)*\.?$")
STUDENT_ID_PATTERN = r"^\d{7}$"
COURSE_PATTERN = r"^[\w &(),.'/\-]+$"


def validate_person_name(_form, field):
    if not NAME_PATTERN.match(field.data or ""):
        raise ValidationError("Use letters, spaces, apostrophes or hyphens only.")


class LoginForm(FlaskForm):
    email = StringField(
        "Email address",
        filters=[strip_whitespace],
        validators=[DataRequired(message="Enter your email address."), Length(max=254)],
    )
    password = PasswordField(
        "Password",
        validators=[DataRequired(message="Enter your password."), Length(max=128)],
    )
    submit = SubmitField("Log in")


class RegistrationForm(FlaskForm):
    full_name = StringField(
        "Full name",
        filters=[strip_whitespace],
        validators=[DataRequired(message="Enter your full name."), Length(min=2, max=100), validate_person_name],
    )
    email = StringField(
        "University email address",
        filters=[strip_whitespace],
        validators=[
            DataRequired(message="Enter your email address."),
            Length(max=254),
            Email(message="Enter a valid email address.", check_deliverability=False),
        ],
    )
    student_number = StringField(
        "Student ID",
        filters=[strip_whitespace],
        validators=[
            DataRequired(message="Enter your Student ID."),
            Regexp(STUDENT_ID_PATTERN, message="Student ID must be exactly 7 digits."),
        ],
    )
    course = StringField(
        "Course (programme of study)",
        filters=[strip_whitespace],
        validators=[
            DataRequired(message="Enter your course."),
            Length(min=2, max=100),
            Regexp(COURSE_PATTERN, message="Use letters, numbers and simple punctuation only."),
        ],
    )
    password = PasswordField(
        "Password",
        validators=[DataRequired(message="Choose a password."), Length(max=MAX_LENGTH + 8)],
    )
    confirm_password = PasswordField(
        "Confirm password",
        validators=[DataRequired(message="Type your password again."),
                    EqualTo("password", message="The two passwords do not match.")],
    )
    accept_privacy = BooleanField(
        "I have read the privacy notice and understand how my information will be used.",
        validators=[DataRequired(message="Please read and accept the privacy notice to continue.")],
    )
    submit = SubmitField("Create account")

    def validate_email(self, field):
        domain = current_app.config.get("STUDENT_EMAIL_DOMAIN")
        if domain and not field.data.lower().endswith("@" + domain):
            raise ValidationError(f"Use your university email address ending in @{domain}.")

    def validate_password(self, field):
        problems = check_password_policy(
            field.data,
            email=self.email.data,
            full_name=self.full_name.data,
            student_number=self.student_number.data,
        )
        if problems:
            raise ValidationError(" ".join(problems))


class ChangePasswordForm(FlaskForm):
    current_password = PasswordField(
        "Current password",
        validators=[DataRequired(message="Enter your current password."), Length(max=128)],
    )
    new_password = PasswordField(
        "New password",
        validators=[DataRequired(message="Choose a new password."), Length(max=MAX_LENGTH + 8)],
    )
    confirm_password = PasswordField(
        "Confirm new password",
        validators=[DataRequired(message="Type the new password again."),
                    EqualTo("new_password", message="The two passwords do not match.")],
    )
    submit = SubmitField("Change password")

    def validate_new_password(self, field):
        problems = check_password_policy(
            field.data,
            email=current_user.email,
            full_name=current_user.full_name,
            student_number=current_user.student_number,
        )
        if field.data and field.data == self.current_password.data:
            problems.append("The new password must be different from the current one.")
        if problems:
            raise ValidationError(" ".join(problems))
