import os

from sqlalchemy import make_url
from sqlalchemy.exc import ArgumentError


def normalize_database_url(value: str) -> str:
    """Normalize provider PostgreSQL URLs to the installed psycopg driver."""
    if value.startswith("postgres://"):
        return "postgresql+psycopg://" + value.removeprefix("postgres://")
    if value.startswith("postgresql://"):
        return "postgresql+psycopg://" + value.removeprefix("postgresql://")
    return value


def validate_production_database_url(value: str, variable_name: str) -> str:
    """Require a valid TLS PostgreSQL URL without exposing its contents."""
    normalized = normalize_database_url(value)
    try:
        database = make_url(normalized)
    except ArgumentError as exc:
        raise ValueError(f"{variable_name} must be a valid database URL") from exc
    if database.get_backend_name() != "postgresql":
        raise ValueError(f"{variable_name} must use PostgreSQL in production")
    if database.query.get("sslmode") not in {"require", "verify-ca", "verify-full"}:
        raise ValueError(f"{variable_name} must require TLS in production")
    if not database.database:
        raise ValueError(f"{variable_name} must name a database")
    if not database.username:
        raise ValueError(f"{variable_name} must include a database role")
    return normalized


def get_migration_database_url() -> str:
    """Resolve Alembic's isolated credential without loading application settings."""
    environment = os.environ.get("ENVIRONMENT", "development").strip().lower()
    migration_url = os.environ.get("MIGRATION_DATABASE_URL", "").strip()
    if not migration_url:
        if environment == "production":
            raise RuntimeError(
                "MIGRATION_DATABASE_URL is required for production migrations"
            )
        migration_url = os.environ.get("DATABASE_URL", "").strip()
    if not migration_url:
        raise RuntimeError("A database URL is required to run migrations")
    if environment == "production":
        return validate_production_database_url(migration_url, "MIGRATION_DATABASE_URL")
    return normalize_database_url(migration_url)
