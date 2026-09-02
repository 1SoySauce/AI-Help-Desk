import pytest

from app.core.database_urls import get_migration_database_url


def test_local_migrations_fall_back_to_runtime_database_url(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.delenv("MIGRATION_DATABASE_URL", raising=False)
    monkeypatch.setenv("DATABASE_URL", "postgresql://local:password@db/helpdesk")

    assert get_migration_database_url() == (
        "postgresql+psycopg://local:password@db/helpdesk"
    )


def test_production_migrations_require_an_isolated_tls_url(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://app_user:password@database.example/helpdesk?sslmode=require",
    )
    monkeypatch.delenv("MIGRATION_DATABASE_URL", raising=False)

    with pytest.raises(RuntimeError, match="MIGRATION_DATABASE_URL"):
        get_migration_database_url()


def test_production_migration_url_is_normalized(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv(
        "MIGRATION_DATABASE_URL",
        "postgres://migration_user:password@ep-test.neon.tech/helpdesk?sslmode=require",
    )

    assert get_migration_database_url() == (
        "postgresql+psycopg://migration_user:password@ep-test.neon.tech/"
        "helpdesk?sslmode=require"
    )


@pytest.mark.parametrize(
    "migration_url, expected",
    [
        ("sqlite+pysqlite:///migration.db", "PostgreSQL"),
        (
            "postgresql://migration_user:password@database.example/helpdesk",
            "TLS",
        ),
    ],
)
def test_production_rejects_unsafe_migration_urls(
    migration_url: str,
    expected: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("MIGRATION_DATABASE_URL", migration_url)

    with pytest.raises(ValueError) as error:
        get_migration_database_url()
    assert expected.lower() in str(error.value).lower()
