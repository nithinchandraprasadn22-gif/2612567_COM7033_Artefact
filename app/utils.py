# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Small helper functions for dates and display formatting."""

from datetime import datetime, timezone
from zoneinfo import ZoneInfo


def utc_now():
    """Current time in UTC. All stored times are UTC to avoid daylight
    saving confusion; they are converted to UK time only for display."""
    return datetime.now(timezone.utc)


def to_iso(dt):
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")


def now_iso():
    return to_iso(utc_now())


def parse_iso(value):
    """Turn a stored ISO 8601 string back into an aware datetime."""
    if not value:
        return None
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def format_datetime(value, tz_name="Europe/London"):
    """Format a stored time for people to read, for example 06 Dec 2026, 18:55."""
    dt = parse_iso(value) if isinstance(value, str) else value
    if dt is None:
        return ""
    return dt.astimezone(ZoneInfo(tz_name)).strftime("%d %b %Y, %H:%M")


def format_date(value, tz_name="Europe/London"):
    dt = parse_iso(value) if isinstance(value, str) else value
    if dt is None:
        return ""
    return dt.astimezone(ZoneInfo(tz_name)).strftime("%d %b %Y")
