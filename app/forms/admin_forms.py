# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Forms used by administrators to manage accounts."""

from flask_wtf import FlaskForm
from wtforms import SelectField, StringField, SubmitField
from wtforms.fields.choices import SelectChoice
from wtforms.validators import DataRequired, Email, Length, Optional, Regexp

from ..constants import ROLE_LABELS, ROLE_STUDENT, ROLES, STAFF_ROLES
from . import strip_whitespace
from .auth_forms import COURSE_PATTERN, STUDENT_ID_PATTERN, validate_person_name


class AdminUserForm(FlaskForm):
    """Create an account. There is no password field: the system generates
    a strong temporary password and the user must change it at first login,
    so an administrator never chooses (or knows for long) a weak password."""

    full_name = StringField(
        "Full name", filters=[strip_whitespace],
        validators=[DataRequired(), Length(min=2, max=100), validate_person_name],
    )
    email = StringField(
        "Email address", filters=[strip_whitespace],
        validators=[DataRequired(), Length(max=254), Email(check_deliverability=False)],
    )
    role = SelectField("Role", choices=[SelectChoice(r, ROLE_LABELS[r]) for r in ROLES], validators=[DataRequired()])
    student_number = StringField(
        "Student ID (students only)", filters=[strip_whitespace],
        validators=[Optional(), Regexp(STUDENT_ID_PATTERN, message="Student ID must be exactly 7 digits.")],
    )
    course = StringField(
        "Course (students only)", filters=[strip_whitespace],
        validators=[Optional(), Length(min=2, max=100), Regexp(COURSE_PATTERN)],
    )
    submit = SubmitField("Create account")

    def validate(self, extra_validators=None):
        """Cross-field rule: students need a Student ID and a course.

        This cannot be an inline validate_<field> method, because the
        Optional() validator stops the chain when the field is empty, so an
        inline check would never run. Found by unit test UT-11."""
        valid = super().validate(extra_validators)
        if self.role.data == ROLE_STUDENT:
            if not self.student_number.data:
                self.student_number.errors.append("A Student ID is required for student accounts.")
                valid = False
            if not self.course.data:
                self.course.errors.append("A course is required for student accounts.")
                valid = False
        return valid


class RoleForm(FlaskForm):
    # Only staff <-> admin changes are offered. Student accounts belong to
    # students and are never promoted (separation of duties).
    role = SelectField("New role", choices=[SelectChoice(r, ROLE_LABELS[r]) for r in STAFF_ROLES], validators=[DataRequired()])
    submit = SubmitField("Change role")
