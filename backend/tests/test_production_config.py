import secrets

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.main import app


def _settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "_env_file": None,
        "database_url": "postgresql+psycopg://user:password@database.example/helpdesk",
        "jwt_secret_key": "development-only-secret-with-at-least-thirty-two-characters",
        "ai_mode": "mock",
    }
    values.update(overrides)
    return Settings(**values)


def _production_values() -> dict[str, object]:
    return {
        "environment": "production",
        "database_url": "postgresql://app_user:password@database.example/helpdesk?sslmode=require",
        "jwt_secret_key": "9bP4vK7sN2xQ8mR5tY1cD6fH3jL0wA7eS4uI9oZ2gV8nM5qT",
        "frontend_url": "https://ai-help-desk.example.vercel.app",
        "cors_origins": ["https://ai-help-desk.example.vercel.app"],
        "trusted_hosts": ["*.onrender.com"],
        "auth_cookie_secure": True,
        "ai_mode": "mock",
    }


@pytest.mark.parametrize("scheme", ["postgres", "postgresql"])
def test_neon_postgresql_urls_preserve_required_ssl_when_normalized(
    scheme: str,
) -> None:
    database_password = secrets.token_urlsafe(18)
    settings = _settings(
        database_url=(
            f"{scheme}://test_user:{database_password}@ep-test.neon.tech/"
            "test_database?sslmode=require"
        )
    )
    assert settings.database_url == (
        f"postgresql+psycopg://test_user:{database_password}@ep-test.neon.tech/"
        "test_database?sslmode=require"
    )


def test_boolean_environment_values_are_parsed_instead_of_truthy_strings() -> None:
    assert _settings(auth_cookie_secure="false").auth_cookie_secure is False
    assert _settings(auth_cookie_secure="true").auth_cookie_secure is True


@pytest.mark.parametrize(
    "field, value, expected",
    [
        ("auth_cookie_secure", False, "AUTH_COOKIE_SECURE"),
        ("debug", True, "DEBUG"),
        (
            "jwt_secret_key",
            "replace-with-a-long-placeholder-secret-value-123456789",
            "JWT_SECRET_KEY",
        ),
        ("frontend_url", "http://localhost:5173", "FRONTEND_URL"),
        ("cors_origins", ["http://localhost:5173"], "CORS_ORIGINS"),
        ("trusted_hosts", ["*"], "TRUSTED_HOSTS"),
    ],
)
def test_unsafe_production_configuration_fails_startup_validation(
    field: str, value: object, expected: str
) -> None:
    values = _production_values()
    values[field] = value
    with pytest.raises(ValidationError) as error:
        Settings(_env_file=None, **values)
    assert expected.lower() in str(error.value).lower()


def test_production_requires_an_explicit_ai_mode(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("AI_MODE", raising=False)
    values = _production_values()
    values.pop("ai_mode")
    with pytest.raises(ValidationError) as error:
        Settings(_env_file=None, **values)
    assert "AI_MODE" in str(error.value)


@pytest.mark.parametrize(
    "value, expected",
    [
        (
            "sqlite+pysqlite:///migration.db",
            "PostgreSQL",
        ),
        (
            "postgresql://app_user:password@database.example/helpdesk",
            "TLS",
        ),
        (
            "postgresql://app_user:password@database.example/?sslmode=require",
            "name a database",
        ),
    ],
)
def test_production_rejects_unsafe_application_connections(
    value: str, expected: str
) -> None:
    values = _production_values()
    values["database_url"] = value
    with pytest.raises(ValidationError) as error:
        Settings(_env_file=None, **values)
    assert expected.lower() in str(error.value).lower()


def test_valid_production_configuration_is_accepted() -> None:
    settings = Settings(_env_file=None, **_production_values())
    assert settings.environment == "production"
    assert settings.database_url.startswith("postgresql+psycopg://")
    assert settings.auth_cookie_samesite == "lax"


def test_public_registration_can_be_disabled(client: TestClient) -> None:
    settings = _settings(allow_public_registration=False)
    app.dependency_overrides[get_settings] = lambda: settings
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "visitor@example.com",
            "full_name": "Demo Visitor",
            "password": "StrongPass123!",
        },
    )
    assert response.status_code == 403
    assert response.json() == {
        "detail": "Public registration is disabled for this deployment"
    }


def test_health_response_includes_security_headers(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"


def test_oversized_request_is_rejected_before_route_processing(
    client: TestClient,
) -> None:
    response = client.post(
        "/api/v1/auth/register",
        content=b"x" * 1_048_577,
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 413
    assert response.json() == {"detail": "Request body is too large"}
