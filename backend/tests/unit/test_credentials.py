import secrets

import pytest

from app.core.security.credentials import hash_password, verify_password


def test_password_policy() -> None:
    random = secrets.token_urlsafe(24)
    for weak in [random[:9], "password" + random, random[:2] * 8, "a" * 12]:
        with pytest.raises(ValueError):
            hash_password(weak, "demo")
    encoded = hash_password(random, "demo")
    assert encoded.startswith("$argon2id$") and verify_password(encoded, random)
    assert not verify_password(encoded, secrets.token_urlsafe(24))
