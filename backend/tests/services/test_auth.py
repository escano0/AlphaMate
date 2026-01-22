"""Tests for auth service."""
import pytest
from app.services.auth import (
    hash_password,
    verify_password,
    create_access_token,
    decode_access_token,
)


def test_hash_password():
    """hash_password should return a different string."""
    password = "test123"
    hashed = hash_password(password)
    assert hashed != password
    assert len(hashed) > 20


def test_verify_password_correct():
    """verify_password should return True for correct password."""
    password = "test123"
    hashed = hash_password(password)
    assert verify_password(password, hashed) is True


def test_verify_password_incorrect():
    """verify_password should return False for incorrect password."""
    hashed = hash_password("test123")
    assert verify_password("wrong", hashed) is False


def test_create_access_token():
    """create_access_token should return a JWT string."""
    token = create_access_token({"sub": "testuser", "user_id": 1})
    assert isinstance(token, str)
    assert len(token) > 50


def test_decode_access_token():
    """decode_access_token should return payload."""
    token = create_access_token({"sub": "testuser", "user_id": 1})
    payload = decode_access_token(token)
    assert payload["sub"] == "testuser"
    assert payload["user_id"] == 1


def test_decode_invalid_token():
    """decode_access_token should return None for invalid token."""
    payload = decode_access_token("invalid.token.here")
    assert payload is None
