from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings
from app.core.security import create_access_token, hash_password, verify_password

Register = Callable[[str], dict[str, str]]
VALID = {"email": "ada@example.com", "full_name": "Ada", "password": "correct horse"}


def me(client: TestClient, token: str) -> int:
    headers = {"Authorization": f"Bearer {token}"}
    return client.get("/api/v1/auth/me", headers=headers).status_code


def test_register_login_me(client: TestClient, register: Register) -> None:
    headers = register("Ada@Example.com")  # stored lowercase; login works with any case
    body = client.get("/api/v1/auth/me", headers=headers).json()
    assert body == {"id": 1, "email": "ada@example.com", "full_name": "Test User"}


def test_new_user_gets_starter_data(client: TestClient, register: Register) -> None:
    headers = register("ada@example.com")
    assert client.get("/api/v1/accounts", headers=headers).json()["total"] == 6
    assert client.get("/api/v1/categories", headers=headers).json()["total"] == 10


def test_duplicate_email(client: TestClient, register: Register) -> None:
    register("ada@example.com")
    response = client.post("/api/v1/auth/register", json=VALID | {"email": "ADA@example.com"})
    assert (response.status_code, response.json()["code"]) == (409, "conflict")


@pytest.mark.parametrize(
    "change", [{"email": "nope"}, {"password": "short"}, {"full_name": "  "}, {"is_admin": True}]
)
def test_register_validation(client: TestClient, change: dict[str, object]) -> None:
    response = client.post("/api/v1/auth/register", json=VALID | change)
    assert response.status_code == 422
    assert next(iter(change)) in response.json()["detail"]


def test_wrong_password_and_unknown_email_look_the_same(
    client: TestClient, register: Register
) -> None:
    register("ada@example.com")
    responses = [
        client.post("/api/v1/auth/login", data={"username": email, "password": "wrong"})
        for email in ("ada@example.com", "ghost@example.com")
    ]
    assert [response.status_code for response in responses] == [401, 401]
    assert responses[0].json() == responses[1].json()


def test_bad_tokens(client: TestClient, register: Register, settings: Settings) -> None:
    register("ada@example.com")
    now = datetime.now(UTC)
    claims = {"sub": "1", "exp": now + timedelta(hours=1)}

    def sign(payload: dict[str, object], secret: str = settings.jwt_secret) -> str:
        return jwt.encode(payload, secret, algorithm="HS256")

    assert me(client, sign(claims)) == 200
    assert me(client, sign(claims | {"exp": now - timedelta(seconds=1)})) == 401
    assert me(client, sign(claims, "another-secret-that-is-long-enough-to-use")) == 401
    assert me(client, sign({"sub": "1"})) == 401  # never expires
    assert me(client, sign(claims | {"sub": "abc"})) == 401
    assert me(client, jwt.encode(claims, None, algorithm="none")) == 401
    assert me(client, create_access_token(999, settings)) == 401  # deleted user
    assert me(client, "garbage") == 401


def test_password_hashing() -> None:
    hashed = hash_password("secret")
    assert "secret" not in hashed
    assert verify_password("secret", hashed)
    assert not verify_password("Secret", hashed)
    assert not verify_password("secret", None)


def test_production_requires_a_real_secret() -> None:
    with pytest.raises(ValidationError, match="LEDGER_JWT_SECRET"):
        Settings(_env_file=None, environment="production", jwt_secret="")
    Settings(_env_file=None, environment="production", jwt_secret="x" * 32)
