from unittest.mock import MagicMock

import pytest
from sqlalchemy.engine import Connection

from app.migration_permissions import isolate_alembic_metadata


def test_isolate_alembic_metadata_revokes_runtime_access() -> None:
    connection = MagicMock(spec=Connection)
    connection.scalar.side_effect = [True, True]

    isolate_alembic_metadata(connection)

    executed_sql = str(connection.execute.call_args.args[0])
    assert executed_sql == (
        "REVOKE ALL PRIVILEGES ON TABLE public.alembic_version FROM ai_help_desk_app"
    )


@pytest.mark.parametrize(
    ("role_exists", "table_exists", "message"),
    [
        (False, True, "application database role"),
        (True, False, "Alembic version table"),
    ],
)
def test_isolate_alembic_metadata_fails_closed(
    role_exists: bool,
    table_exists: bool,
    message: str,
) -> None:
    connection = MagicMock(spec=Connection)
    connection.scalar.side_effect = [role_exists, table_exists]

    with pytest.raises(RuntimeError, match=message):
        isolate_alembic_metadata(connection)
