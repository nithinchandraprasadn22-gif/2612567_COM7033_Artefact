# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Forms for support requests, replies, status changes, notes and assignment.

SelectField only accepts values from its own choice list (WTForms checks
this on the server), so a tampered request with status "Approved" or
category "Admin" is rejected. Length limits stop very large inputs.
"""

from flask_wtf import FlaskForm
from wtforms import BooleanField, SelectField, StringField, SubmitField, TextAreaField
from wtforms.fields.choices import SelectChoice
from wtforms.validators import DataRequired, Length, Optional

from ..constants import CATEGORIES, STATUSES
from . import strip_whitespace

SUBJECT_MAX = 120
DESCRIPTION_MAX = 4000
MESSAGE_MAX = 2000


class CaseForm(FlaskForm):
    category = SelectField(
        "Support category",
        choices=[SelectChoice("", "Choose a category")] + [SelectChoice(c, c) for c in CATEGORIES],
        validators=[DataRequired(message="Choose the category that fits best.")],
    )
    subject = StringField(
        "Subject",
        filters=[strip_whitespace],
        validators=[DataRequired(message="Give your request a short subject."), Length(min=5, max=SUBJECT_MAX)],
    )
    description = TextAreaField(
        "Describe what you need help with",
        filters=[strip_whitespace],
        validators=[DataRequired(message="Please describe your situation."), Length(min=20, max=DESCRIPTION_MAX)],
    )
    consent = BooleanField(
        "I agree that the Student Support Service may store and use the information in this request, "
        "including any health or disability information, to provide me with support.",
        validators=[DataRequired(message="We need your consent before we can store your request.")],
    )
    submit = SubmitField("Submit request")


class ReplyForm(FlaskForm):
    message = TextAreaField(
        "Your reply",
        filters=[strip_whitespace],
        validators=[DataRequired(message="Write a message before sending."), Length(min=2, max=MESSAGE_MAX)],
    )
    submit = SubmitField("Send reply")


class StatusForm(FlaskForm):
    status = SelectField("New status", choices=[SelectChoice(s, s) for s in STATUSES], validators=[DataRequired()])
    message = TextAreaField(
        "Message to the student (optional)",
        filters=[strip_whitespace],
        validators=[Optional(), Length(max=MESSAGE_MAX)],
    )
    submit = SubmitField("Update case")


class NoteForm(FlaskForm):
    note = TextAreaField(
        "Internal note",
        filters=[strip_whitespace],
        validators=[DataRequired(message="Write a note before saving."), Length(min=2, max=MESSAGE_MAX)],
    )
    submit = SubmitField("Add internal note")


class AssignForm(FlaskForm):
    # Choices are filled in by the route with the current active staff.
    staff_id = SelectField("Assign to", coerce=int, validators=[DataRequired(message="Choose a caseworker.")])
    submit = SubmitField("Assign case")


class ConfirmForm(FlaskForm):
    """An empty form used for one-click POST actions (archive, unlock, ...).
    It exists only to carry and check the CSRF token."""
    submit = SubmitField("Confirm")
