# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""WTForms classes. All validation runs on the server; browser checks such
as `required` and `maxlength` are only a convenience for the user."""


def strip_whitespace(value):
    """Filter used on text fields so '  name ' and 'name' are treated the same."""
    return value.strip() if isinstance(value, str) else value
