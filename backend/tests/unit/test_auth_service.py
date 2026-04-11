import pytest
from unittest.mock import AsyncMock, MagicMock
from jose import JWTError

from app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    create_refresh_token,
    decode_token,
    ACCESS_TOKEN_TYPE,
    REFRESH_TOKEN_TYPE,
)


class TestPasswordHashing:
    def test_hash_password_returns_bcrypt_hash(self):
        hashed = hash_password("mypassword")
        assert hashed.startswith("$2b$")

    def test_two_hashes_of_same_password_differ(self):
        h1 = hash_password("mypassword")
        h2 = hash_password("mypassword")
        assert h1 != h2

    def test_verify_correct_password_returns_true(self):
        hashed = hash_password("secret123")
        assert verify_password("secret123", hashed) is True

    def test_verify_wrong_password_returns_false(self):
        hashed = hash_password("secret123")
        assert verify_password("wrongpass", hashed) is False


class TestJWT:
    def test_access_token_has_correct_type(self):
        token = create_access_token("user-123")
        payload = decode_token(token)
        assert payload["type"] == ACCESS_TOKEN_TYPE
        assert payload["sub"] == "user-123"

    def test_refresh_token_has_correct_type(self):
        token = create_refresh_token("user-123")
        payload = decode_token(token)
        assert payload["type"] == REFRESH_TOKEN_TYPE
        assert payload["sub"] == "user-123"

    def test_token_contains_jti(self):
        token = create_access_token("user-456")
        payload = decode_token(token)
        assert "jti" in payload
        assert len(payload["jti"]) > 0

    def test_two_tokens_have_different_jti(self):
        t1 = create_access_token("user-123")
        t2 = create_access_token("user-123")
        p1 = decode_token(t1)
        p2 = decode_token(t2)
        assert p1["jti"] != p2["jti"]

    def test_invalid_token_raises_jwt_error(self):
        with pytest.raises(JWTError):
            decode_token("not.a.valid.token")

    def test_tampered_token_raises_jwt_error(self):
        token = create_access_token("user-123")
        tampered = token[:-5] + "XXXXX"
        with pytest.raises(JWTError):
            decode_token(tampered)
