# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Unit tests for field-level encryption (UT-03, UT-04, UT-05)."""

import pytest
from cryptography.fernet import Fernet

from app.security.crypto import (DECRYPT_FAILED_TEXT, DecryptionError, FieldCipher,
                                 decrypt_text, encrypt_text, parse_keys)


@pytest.fixture
def key():
    return Fernet.generate_key().decode()


def test_ut03_round_trip_including_unicode(key):
    """UT-03: what is encrypted can be decrypted again, any language."""
    cipher = FieldCipher([key])
    for text in ["I need help with my rent.", "Mental health support needed", "నాకు సహాయం కావాలి", ""]:
        token = cipher.encrypt(text)
        assert token != text or text == ""
        assert cipher.decrypt(token) == text


def test_ut03_same_text_gives_different_tokens(key):
    """UT-03: random IV, so equal plaintexts are not visible as equal tokens."""
    cipher = FieldCipher([key])
    assert cipher.encrypt("same text") != cipher.encrypt("same text")


def test_ut03_none_passes_through(key):
    cipher = FieldCipher([key])
    assert cipher.encrypt(None) is None
    assert cipher.decrypt(None) is None
    assert cipher.rotate(None) is None


def test_ut03_app_helpers_use_configured_key(app):
    with app.app_context():
        token = encrypt_text("special category detail")
        assert "special category" not in token
        assert decrypt_text(token) == "special category detail"
        assert decrypt_text(None) is None


def test_ut04_tampered_token_is_detected(key):
    """UT-04: Fernet's HMAC catches any change to the stored token (integrity)."""
    cipher = FieldCipher([key])
    token = cipher.encrypt("original text")
    tampered = token[:-6] + ("A" if token[-6] != "A" else "B") + token[-5:]
    with pytest.raises(DecryptionError):
        cipher.decrypt(tampered)


def test_ut04_wrong_key_cannot_decrypt(key):
    """UT-04: a copied database is useless without the right key."""
    token = FieldCipher([key]).encrypt("secret")
    with pytest.raises(DecryptionError):
        FieldCipher([Fernet.generate_key().decode()]).decrypt(token)
    with pytest.raises(DecryptionError):
        FieldCipher([Fernet.generate_key().decode()]).rotate(token)


def test_ut04_display_helper_fails_securely(app):
    """UT-04: a bad token shows a neutral placeholder, never the token or a crash."""
    with app.app_context():
        assert decrypt_text("gAAAAA-not-a-real-token") == DECRYPT_FAILED_TEXT


def test_ut05_key_rotation_with_multifernet(key):
    """UT-05: add a new key first, rotate, then the old key can be removed."""
    old_cipher = FieldCipher([key])
    token = old_cipher.encrypt("rotate me")
    new_key = Fernet.generate_key().decode()
    both = FieldCipher([new_key, key])
    assert both.decrypt(token) == "rotate me"          # old data still readable
    rotated = both.rotate(token)
    assert FieldCipher([new_key]).decrypt(rotated) == "rotate me"   # works without the old key
    with pytest.raises(DecryptionError):
        old_cipher.decrypt(rotated)


def test_ut05_parse_keys_and_empty_list():
    assert parse_keys(" a , b ,, ") == ["a", "b"]
    assert parse_keys(None) == []
    with pytest.raises(ValueError):
        FieldCipher([])
