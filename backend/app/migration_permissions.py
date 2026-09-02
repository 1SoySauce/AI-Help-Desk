from sqlalchemy import Connection, create_engine, text
from sqlalchemy.pool import NullPool

from app.core.database_urls import get_migration_database_url

APPLICATION_ROLE = "ai_help_desk_app"
ALEMBIC_VERSION_TABLE = "public.alembic_version"


def isolate_alembic_metadata(connection: Connection) -> None:
    """Remove the runtime role's access to Alembic's migration state."""
    role_exists = connection.scalar(
        text("SELECT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = :role_name)"),
        {"role_name": APPLICATION_ROLE},
    )
    if not role_exists:
        raise RuntimeError("The restricted application database role does not exist")

    version_table_exists = connection.scalar(
        text("SELECT to_regclass(:table_name) IS NOT NULL"),
        {"table_name": ALEMBIC_VERSION_TABLE},
    )
    if not version_table_exists:
        raise RuntimeError("The Alembic version table does not exist after migration")

    connection.execute(
        text(
            "REVOKE ALL PRIVILEGES ON TABLE public.alembic_version "
            "FROM ai_help_desk_app"
        )
    )


def main() -> None:
    engine = create_engine(get_migration_database_url(), poolclass=NullPool)
    try:
        with engine.begin() as connection:
            isolate_alembic_metadata(connection)
    finally:
        engine.dispose()
    print("[migration] Runtime role isolated from Alembic metadata.")


if __name__ == "__main__":
    main()
