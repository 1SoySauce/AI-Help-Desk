from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User
from tests.helpers import DEFAULT_PASSWORD, bearer_headers, login_user, register_user


def test_successful_registration_hashes_password(
    client: TestClient, db_session: Session
) -> None:
    response = register_user(client, email="Person@Example.com")

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "person@example.com"
    assert body["role"] == "employee"
    assert "password" not in body
    assert "password_hash" not in body
    user = db_session.scalar(select(User).where(User.email == "person@example.com"))
    assert user is not None
    assert user.password_hash != DEFAULT_PASSWORD
    assert user.password_hash.startswith("$argon2")


def test_duplicate_registration_is_rejected_case_insensitively(
    client: TestClient,
) -> None:
    assert register_user(client, email="duplicate@example.com").status_code == 201

    response = register_user(client, email="DUPLICATE@example.com")

    assert response.status_code == 409
    assert response.json()["detail"] == "An account with that email already exists"


def test_successful_login_returns_access_token_and_httponly_cookie(
    client: TestClient,
) -> None:
    register_user(client)

    response = login_user(client)

    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    assert response.json()["expires_in"] == 1800
    assert response.json()["access_token"]
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "samesite=lax" in cookie


def test_incorrect_password_is_rejected(client: TestClient) -> None:
    register_user(client)

    response = login_user(client, password="WrongPassword123!")

    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect email or password"


def test_protected_endpoint_rejects_missing_authentication(client: TestClient) -> None:
    response = client.get("/api/v1/auth/me")

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_retrieve_current_user_with_bearer_token(client: TestClient) -> None:
    register_user(client)
    headers = bearer_headers(client, "employee@example.com")

    response = client.get("/api/v1/auth/me", headers=headers)

    assert response.status_code == 200
    assert response.json()["email"] == "employee@example.com"


def test_logout_clears_cookie_and_requires_authentication(client: TestClient) -> None:
    register_user(client)
    assert login_user(client).status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 200

    logout_response = client.post("/api/v1/auth/logout")

    assert logout_response.status_code == 204
    assert client.get("/api/v1/auth/me").status_code == 401


def test_short_password_is_rejected(client: TestClient) -> None:
    response = register_user(client, password="short")

    assert response.status_code == 422
    assert DEFAULT_PASSWORD not in response.text
