import pytest

from modelbench.core.passwords import (
    PasswordPolicyError,
    hash_password,
    validate_password_policy,
    verify_password,
)


def test_hash_and_verify_round_trip():
    digest = hash_password("correct horse battery staple")
    assert digest != "correct horse battery staple"
    assert digest.startswith("$argon2")
    assert verify_password("correct horse battery staple", digest)
    assert not verify_password("wrong password value", digest)


def test_verify_rejects_garbage_hash():
    assert not verify_password("anything at all", "not-a-hash")


def test_policy_requires_twelve_chars():
    validate_password_policy("twelve chars")
    validate_password_policy("123456789012")
    with pytest.raises(PasswordPolicyError):
        validate_password_policy("short")
