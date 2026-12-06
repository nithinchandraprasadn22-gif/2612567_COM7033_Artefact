# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Password hashing and password policy.

Hashing: bcrypt, as taught in the module (bcrypt.hashpw with gensalt).
bcrypt adds a random salt to every hash and is slow on purpose, so a stolen
identity.db cannot be cracked quickly. The cost factor (rounds) comes from
config: 12 in production, 4 in tests so the suite stays fast.

Policy: we follow the NIST SP 800-63B idea of "long and not common" rather
than forcing symbols. A password must be 12 to 64 characters, must not be a
well known password, and must not contain the user's own email name, name or
Student ID. Long passphrases are easy to remember and hard to guess.
"""

import re

import bcrypt
from flask import current_app

MIN_LENGTH = 12
MAX_LENGTH = 64
# bcrypt only uses the first 72 bytes. We refuse longer input instead of
# silently ignoring the extra part.
BCRYPT_MAX_BYTES = 72

# Small block list of passwords and base words that appear at the top of
# public breach lists. Checked in lower case.
COMMON_PASSWORDS = frozenset({
    "123456789012", "1234567890123", "12345678901234", "111111111111",
    "000000000000", "123123123123", "qwertyuiopas", "qwertyuiop12",
    "qwertyuiop123", "1q2w3e4r5t6y", "1qaz2wsx3edc", "zaq12wsxcde3",
    "password1234", "password12345", "password123456", "passwordpassword",
    "iloveyou1234", "letmein12345", "welcome12345", "admin1234567",
    "administrator", "abc123abc123", "football1234", "baseball1234",
    "sunshine1234", "princess1234", "trustno1trustno1", "changeme1234",
    "studentsupport", "universitypassword", "mypassword123", "secret123456",
})

# Common words that people decorate with numbers and symbols,
# for example "Password2026!" or "Welcome!!1234".
COMMON_BASE_WORDS = frozenset({
    "password", "passw0rd", "qwerty", "letmein", "welcome", "admin", "iloveyou",
    "monkey", "dragon", "football", "baseball", "sunshine", "princess",
    "student", "university", "support", "changeme", "secret", "login",
})


def _rounds():
    try:
        return int(current_app.config.get("BCRYPT_ROUNDS", 12))
    except RuntimeError:  # called outside an app context (for example a script)
        return 12


def hash_password(password, rounds=None):
    """Return a bcrypt hash string for a password."""
    salt = bcrypt.gensalt(rounds=rounds or _rounds())
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("ascii")


def verify_password(password, password_hash):
    """Check a password against a stored hash. Never raises on bad input."""
    if not password or not password_hash:
        return False
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("ascii"))
    except (ValueError, TypeError):
        # Wrong format or a password longer than 72 bytes: treat as a mismatch.
        return False


_DUMMY_HASHES = {}


def dummy_verify(password):
    """Spend the same time as a real check when the email is unknown.

    Without this, "unknown email" would return faster than "wrong
    password", and an attacker could time responses to find which emails
    have accounts (user enumeration). Always returns False.
    """
    rounds = _rounds()
    if rounds not in _DUMMY_HASHES:
        _DUMMY_HASHES[rounds] = hash_password("dummy-password-for-timing", rounds=rounds)
    verify_password(password or "x", _DUMMY_HASHES[rounds])
    return False


def _is_trivial_pattern(password):
    """Reject one repeated character or a simple run like 123456789012 / abcdefghijkl."""
    if len(set(password)) <= 2:
        return True
    lowered = password.lower()
    sequences = ("01234567890123456789", "abcdefghijklmnopqrstuvwxyz", "qwertyuiopasdfghjklzxcvbnm")
    return any(lowered in seq or lowered in seq[::-1] for seq in sequences)


def check_password_policy(password, email=None, full_name=None, student_number=None):
    """Return a list of problems. An empty list means the password is acceptable."""
    problems = []
    if password is None:
        return ["Enter a password."]
    if len(password) < MIN_LENGTH:
        problems.append(f"Use at least {MIN_LENGTH} characters. A short phrase of three or four words works well.")
    if len(password) > MAX_LENGTH or len(password.encode("utf-8")) > BCRYPT_MAX_BYTES:
        problems.append(f"Use no more than {MAX_LENGTH} characters.")
    if problems:
        return problems

    lowered = password.lower()
    if lowered in COMMON_PASSWORDS or _is_trivial_pattern(password):
        problems.append("This password is too common or too easy to guess.")
    else:
        # Remove digits and symbols at the ends, then compare with common words.
        core = re.sub(r"^[^a-z]+|[^a-z]+$", "", lowered)
        if core in COMMON_BASE_WORDS:
            problems.append("This password is a common word with numbers or symbols added. Choose something less predictable.")

    # Context specific words (NIST SP 800-63B): the user's own details.
    personal_parts = []
    if email:
        local_part = email.split("@", 1)[0].lower()
        personal_parts.extend(p for p in re.split(r"[._\-+]", local_part) if p)
        personal_parts.append(local_part)
    if full_name:
        personal_parts.extend(p.lower() for p in full_name.split())
    if student_number:
        personal_parts.append(student_number.lower())
    if any(len(part) >= 4 and part in lowered for part in personal_parts):
        problems.append("Do not use your name, email or Student ID inside your password.")
    return problems
