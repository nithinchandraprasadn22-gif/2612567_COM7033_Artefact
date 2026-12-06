# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Field-level encryption for sensitive case text.

Why: the scenario asks for encryption, and support requests can contain
special category data (health, disability, money problems). If someone
copies cases.db or a backup, the encrypted columns are useless without the
key, which lives in an environment variable and not in the database file.

How: Fernet from the `cryptography` library, which the module taught.
Fernet is authenticated encryption (AES-128-CBC with an HMAC-SHA256 tag and
a random IV), so it also detects any change to the stored token. MultiFernet
holds a list of keys: the first key encrypts new data and every key can
decrypt. That lets us add a new key, re-encrypt everything, and later retire
the old key (key rotation) without losing any record.
"""

from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from flask import current_app

DECRYPT_FAILED_TEXT = "[This text could not be decrypted. Please contact the system administrator.]"


class DecryptionError(Exception):
    """Raised when a token was changed, is corrupt or was made with an unknown key."""


def parse_keys(value):
    """Split the comma separated FIELD_ENCRYPTION_KEYS setting into a list."""
    return [part.strip() for part in (value or "").split(",") if part.strip()]


class FieldCipher:
    """Encrypts and decrypts text fields with one or more Fernet keys."""

    def __init__(self, keys):
        if not keys:
            raise ValueError("At least one encryption key is required.")
        fernets = [Fernet(k.encode("ascii") if isinstance(k, str) else k) for k in keys]
        self._multi = MultiFernet(fernets)

    @classmethod
    def from_setting(cls, value):
        return cls(parse_keys(value))

    def encrypt(self, plaintext):
        """Return a Fernet token (ASCII text) for the given string."""
        if plaintext is None:
            return None
        return self._multi.encrypt(plaintext.encode("utf-8")).decode("ascii")

    def decrypt(self, token):
        """Return the original string, or raise DecryptionError if the token is bad."""
        if token is None:
            return None
        try:
            return self._multi.decrypt(token.encode("ascii")).decode("utf-8")
        except (InvalidToken, ValueError, UnicodeError) as exc:
            # Do not include the token or any text in the message.
            raise DecryptionError("Stored value could not be decrypted.") from exc

    def rotate(self, token):
        """Re-encrypt an existing token with the current primary (first) key."""
        if token is None:
            return None
        try:
            return self._multi.rotate(token.encode("ascii")).decode("ascii")
        except (InvalidToken, ValueError, UnicodeError) as exc:
            raise DecryptionError("Stored value could not be re-encrypted.") from exc


def init_app(app):
    """Build one cipher at start-up and keep it on the app object."""
    app.extensions["sscms_cipher"] = FieldCipher.from_setting(app.config["FIELD_ENCRYPTION_KEYS"])


def get_cipher():
    return current_app.extensions["sscms_cipher"]


def encrypt_text(plaintext):
    return get_cipher().encrypt(plaintext)


def decrypt_text(token):
    """Decrypt for display. Fails securely: if decryption fails we log the
    problem (without the data) and show a neutral placeholder instead of
    crashing the page or showing the raw token."""
    if token is None:
        return None
    try:
        return get_cipher().decrypt(token)
    except DecryptionError:
        current_app.logger.error("A stored field could not be decrypted (possible tampering or wrong key).")
        return DECRYPT_FAILED_TEXT
