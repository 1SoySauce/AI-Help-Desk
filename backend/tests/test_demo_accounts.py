import secrets
import sys
from contextlib import contextmanager
from typing import Any

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app import cli
from app.core.security import hash_password, verify_password
from app.models.enums import TicketCategory, TicketPriority, TicketStatus, UserRole
from app.models.ticket import Ticket
from app.models.user import User
from app.services.demo_seed import (
    DEMO_ADMIN_EMAIL,
    DEMO_EMPLOYEE_EMAIL,
    sync_demo_accounts,
)

INITIAL_EMPLOYEE_PASSWORD = secrets.token_urlsafe(24)
INITIAL_ADMIN_PASSWORD = secrets.token_urlsafe(24)
ROTATED_EMPLOYEE_PASSWORD = secrets.token_urlsafe(24)
ROTATED_ADMIN_PASSWORD = secrets.token_urlsafe(24)
UNRELATED_PASSWORD = secrets.token_urlsafe(24)


def _user_by_email(db: Session, email: str) -> User:
    user = db.scalar(select(User).where(User.email == email))
    assert user is not None
    return user


def _email_count(db: Session, email: str) -> int:
    return (
        db.scalar(select(func.count()).select_from(User).where(User.email == email))
        or 0
    )


def test_sync_demo_accounts_is_account_only_and_preserves_unrelated_data(
    db_session: Session,
) -> None:
    unrelated = User(
        email="unrelated.user@example.test",
        full_name="Unrelated User",
        password_hash=hash_password(UNRELATED_PASSWORD),
        role=UserRole.EMPLOYEE,
    )
    db_session.add(unrelated)
    db_session.flush()
    unrelated_ticket = Ticket(
        title="Unrelated production-style ticket",
        description="This row must survive demo-account synchronization unchanged.",
        status=TicketStatus.OPEN,
        priority=TicketPriority.MEDIUM,
        category=TicketCategory.SOFTWARE,
        creator_id=unrelated.id,
    )
    db_session.add(unrelated_ticket)
    db_session.commit()
    unrelated_id = unrelated.id
    unrelated_ticket_id = unrelated_ticket.id

    sync_demo_accounts(
        db_session,
        employee_password=INITIAL_EMPLOYEE_PASSWORD,
        administrator_password=INITIAL_ADMIN_PASSWORD,
    )

    employee = _user_by_email(db_session, DEMO_EMPLOYEE_EMAIL)
    administrator = _user_by_email(db_session, DEMO_ADMIN_EMAIL)
    assert employee.full_name == "Demo Employee"
    assert employee.role == UserRole.EMPLOYEE
    assert employee.is_active is True
    assert verify_password(INITIAL_EMPLOYEE_PASSWORD, employee.password_hash)
    assert administrator.full_name == "Demo Administrator"
    assert administrator.role == UserRole.ADMINISTRATOR
    assert administrator.is_active is True
    assert verify_password(INITIAL_ADMIN_PASSWORD, administrator.password_hash)
    assert _email_count(db_session, DEMO_EMPLOYEE_EMAIL) == 1
    assert _email_count(db_session, DEMO_ADMIN_EMAIL) == 1
    assert db_session.scalar(select(func.count()).select_from(User)) == 3
    assert db_session.scalar(select(func.count()).select_from(Ticket)) == 1

    employee_id = employee.id
    administrator_id = administrator.id
    employee.full_name = "Incorrect Employee Name"
    employee.role = UserRole.ADMINISTRATOR
    employee.is_active = False
    administrator.full_name = "Incorrect Administrator Name"
    administrator.role = UserRole.EMPLOYEE
    administrator.is_active = False
    db_session.commit()

    sync_demo_accounts(
        db_session,
        employee_password=ROTATED_EMPLOYEE_PASSWORD,
        administrator_password=ROTATED_ADMIN_PASSWORD,
    )
    db_session.expire_all()

    employee = _user_by_email(db_session, DEMO_EMPLOYEE_EMAIL)
    administrator = _user_by_email(db_session, DEMO_ADMIN_EMAIL)
    assert employee.id == employee_id
    assert administrator.id == administrator_id
    assert employee.full_name == "Demo Employee"
    assert employee.role == UserRole.EMPLOYEE
    assert employee.is_active is True
    assert verify_password(ROTATED_EMPLOYEE_PASSWORD, employee.password_hash)
    assert not verify_password(INITIAL_EMPLOYEE_PASSWORD, employee.password_hash)
    assert administrator.full_name == "Demo Administrator"
    assert administrator.role == UserRole.ADMINISTRATOR
    assert administrator.is_active is True
    assert verify_password(ROTATED_ADMIN_PASSWORD, administrator.password_hash)
    assert not verify_password(INITIAL_ADMIN_PASSWORD, administrator.password_hash)
    assert _email_count(db_session, DEMO_EMPLOYEE_EMAIL) == 1
    assert _email_count(db_session, DEMO_ADMIN_EMAIL) == 1
    assert db_session.scalar(select(func.count()).select_from(User)) == 3

    preserved_user = db_session.get(User, unrelated_id)
    preserved_ticket = db_session.get(Ticket, unrelated_ticket_id)
    assert preserved_user is not None
    assert preserved_user.full_name == "Unrelated User"
    assert preserved_user.role == UserRole.EMPLOYEE
    assert preserved_user.is_active is True
    assert verify_password(UNRELATED_PASSWORD, preserved_user.password_hash)
    assert preserved_ticket is not None
    assert preserved_ticket.creator_id == unrelated_id
    assert preserved_ticket.title == "Unrelated production-style ticket"
    assert preserved_ticket.description == (
        "This row must survive demo-account synchronization unchanged."
    )
    assert preserved_ticket.status == TicketStatus.OPEN
    assert db_session.scalar(select(func.count()).select_from(Ticket)) == 1


def _invoke_sync_cli(monkeypatch: pytest.MonkeyPatch) -> int:
    monkeypatch.setattr(sys, "argv", ["app.cli", "sync-demo-accounts"])
    return cli.main()


def _captured_text(capsys: pytest.CaptureFixture[str]) -> str:
    captured = capsys.readouterr()
    return captured.out + captured.err


@pytest.mark.parametrize(
    "missing_variable", ["DEMO_EMPLOYEE_PASSWORD", "DEMO_ADMIN_PASSWORD"]
)
def test_sync_demo_accounts_cli_requires_both_password_variables(
    missing_variable: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    employee_password = secrets.token_urlsafe(24)
    administrator_password = secrets.token_urlsafe(24)
    monkeypatch.setenv("DEMO_EMPLOYEE_PASSWORD", employee_password)
    monkeypatch.setenv("DEMO_ADMIN_PASSWORD", administrator_password)
    monkeypatch.delenv(missing_variable)
    monkeypatch.setattr(
        cli,
        "sync_demo_accounts",
        lambda *args, **kwargs: pytest.fail("sync must not run without both variables"),
    )

    assert _invoke_sync_cli(monkeypatch) == 1

    output = _captured_text(capsys)
    assert "DEMO_EMPLOYEE_PASSWORD" in output
    assert "DEMO_ADMIN_PASSWORD" in output
    assert employee_password not in output
    assert administrator_password not in output


def test_sync_demo_accounts_cli_succeeds_without_printing_passwords(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    employee_password = secrets.token_urlsafe(24)
    administrator_password = secrets.token_urlsafe(24)
    monkeypatch.setenv("DEMO_EMPLOYEE_PASSWORD", employee_password)
    monkeypatch.setenv("DEMO_ADMIN_PASSWORD", administrator_password)
    received: dict[str, Any] = {}

    @contextmanager
    def fake_session_local():
        session = object()
        received["session"] = session
        yield session

    def fake_sync(
        db: object,
        *,
        employee_password: str,
        administrator_password: str,
    ) -> None:
        received["db"] = db
        received["employee_password"] = employee_password
        received["administrator_password"] = administrator_password

    monkeypatch.setattr(cli, "SessionLocal", fake_session_local)
    monkeypatch.setattr(cli, "sync_demo_accounts", fake_sync)

    assert _invoke_sync_cli(monkeypatch) == 0

    output = _captured_text(capsys)
    assert "success" in output.lower()
    assert employee_password not in output
    assert administrator_password not in output
    assert received["db"] is received["session"]
    assert received["employee_password"] == employee_password
    assert received["administrator_password"] == administrator_password


def test_sync_demo_accounts_cli_failure_is_sanitized(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    employee_password = secrets.token_urlsafe(24)
    administrator_password = secrets.token_urlsafe(24)
    monkeypatch.setenv("DEMO_EMPLOYEE_PASSWORD", employee_password)
    monkeypatch.setenv("DEMO_ADMIN_PASSWORD", administrator_password)

    @contextmanager
    def fake_session_local():
        yield object()

    def failing_sync(*args: object, **kwargs: object) -> None:
        raise SQLAlchemyError(
            "simulated database parameters: "
            f"{employee_password} {administrator_password}"
        )

    monkeypatch.setattr(cli, "SessionLocal", fake_session_local)
    monkeypatch.setattr(cli, "sync_demo_accounts", failing_sync)

    assert _invoke_sync_cli(monkeypatch) == 1

    output = _captured_text(capsys)
    assert "fail" in output.lower()
    assert employee_password not in output
    assert administrator_password not in output
