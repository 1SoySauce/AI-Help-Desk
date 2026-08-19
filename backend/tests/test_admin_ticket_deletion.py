import uuid
from collections.abc import Callable
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.knowledge import KnowledgeArticle
from app.models.ticket import (
    AIGenerationAudit,
    AIResponse,
    AIResponseReview,
    AIResponseSource,
    Ticket,
    TicketComment,
)
from app.models.user import User
from tests.helpers import bearer_headers, create_ticket, register_user


def _count(db: Session, model: type[object]) -> int:
    return db.scalar(select(func.count()).select_from(model)) or 0


def _create_ticket_with_dependencies(
    client: TestClient,
    create_administrator: Callable[..., User],
) -> tuple[str, dict[str, str], dict[str, str]]:
    create_administrator()
    admin_headers = bearer_headers(client, "admin@example.com", "AdminPass123!")
    article = client.post(
        "/api/v1/admin/knowledge-articles",
        headers=admin_headers,
        json={
            "title": "Laptop startup recovery",
            "content": "Record the laptop power light and exact startup error after an update.",
            "category": "hardware",
            "tags": ["laptop", "startup", "update"],
            "approved_for_ai": True,
        },
    )
    assert article.status_code == 201

    assert register_user(client).status_code == 201
    employee_headers = bearer_headers(client, "employee@example.com")
    ticket = create_ticket(client, employee_headers)
    assert ticket.status_code == 201
    ticket_id = ticket.json()["id"]
    assert (
        client.post(
            f"/api/v1/tickets/{ticket_id}/comments",
            headers=employee_headers,
            json={"body": "The power light flashes twice."},
        ).status_code
        == 201
    )
    ai_response = client.post(
        f"/api/v1/tickets/{ticket_id}/ai-response", headers=employee_headers
    )
    assert ai_response.status_code == 201
    assert (
        client.post(
            f"/api/v1/admin/tickets/{ticket_id}/comments",
            headers=admin_headers,
            json={"body": "Administrator follow-up before cleanup."},
        ).status_code
        == 201
    )
    assert (
        client.put(
            f"/api/v1/admin/ai/responses/{ai_response.json()['id']}/review",
            headers=admin_headers,
            json={"rating": "helpful", "internal_note": "Safe fake review note."},
        ).status_code
        == 200
    )
    return ticket_id, employee_headers, admin_headers


def test_administrator_deletes_ticket_and_all_ticket_owned_records(
    client: TestClient,
    create_administrator: Callable[..., User],
    db_session: Session,
) -> None:
    ticket_id, employee_headers, admin_headers = _create_ticket_with_dependencies(
        client, create_administrator
    )

    response = client.delete(
        f"/api/v1/admin/tickets/{ticket_id}", headers=admin_headers
    )

    assert response.status_code == 200
    assert response.json() == {
        "message": "Ticket permanently deleted",
        "ticket_id": ticket_id,
    }
    assert client.get("/api/v1/tickets", headers=employee_headers).json() == []
    assert (
        client.get(f"/api/v1/tickets/{ticket_id}", headers=employee_headers).status_code
        == 404
    )
    assert client.get("/api/v1/admin/tickets", headers=admin_headers).json() == []
    assert (
        client.get(
            f"/api/v1/admin/tickets/{ticket_id}", headers=admin_headers
        ).status_code
        == 404
    )

    assert db_session.get(Ticket, uuid.UUID(ticket_id)) is None
    for model in (
        TicketComment,
        AIResponse,
        AIResponseSource,
        AIResponseReview,
        AIGenerationAudit,
    ):
        assert _count(db_session, model) == 0
    assert _count(db_session, KnowledgeArticle) == 1


def test_employee_and_unauthenticated_user_cannot_delete_ticket(
    client: TestClient,
    create_administrator: Callable[..., User],
) -> None:
    ticket_id, employee_headers, _ = _create_ticket_with_dependencies(
        client, create_administrator
    )

    client.cookies.clear()
    assert client.delete(f"/api/v1/admin/tickets/{ticket_id}").status_code == 401
    assert (
        client.delete(
            f"/api/v1/admin/tickets/{ticket_id}", headers=employee_headers
        ).status_code
        == 403
    )
    assert (
        client.get(f"/api/v1/tickets/{ticket_id}", headers=employee_headers).status_code
        == 200
    )


def test_deleting_nonexistent_ticket_returns_not_found(
    client: TestClient,
    create_administrator: Callable[..., User],
) -> None:
    create_administrator()
    admin_headers = bearer_headers(client, "admin@example.com", "AdminPass123!")
    response = client.delete(
        f"/api/v1/admin/tickets/{uuid.uuid4()}", headers=admin_headers
    )
    assert response.status_code == 404
    assert response.json() == {"detail": "Ticket not found"}


def test_failed_deletion_rolls_back_the_transaction(
    client: TestClient,
    create_administrator: Callable[..., User],
) -> None:
    ticket_id, employee_headers, admin_headers = _create_ticket_with_dependencies(
        client, create_administrator
    )
    original_commit = Session.commit

    def fail_deletion_commit(session: Session) -> None:
        if session.deleted:
            raise SQLAlchemyError("simulated deletion failure")
        original_commit(session)

    with patch.object(Session, "commit", fail_deletion_commit):
        response = client.delete(
            f"/api/v1/admin/tickets/{ticket_id}", headers=admin_headers
        )

    assert response.status_code == 500
    assert response.json() == {"detail": "Ticket could not be deleted"}
    detail = client.get(f"/api/v1/tickets/{ticket_id}", headers=employee_headers)
    assert detail.status_code == 200
    assert len(detail.json()["comments"]) == 2
    assert len(detail.json()["ai_responses"]) == 1
