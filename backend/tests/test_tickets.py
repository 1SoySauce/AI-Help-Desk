from collections.abc import Callable

from fastapi.testclient import TestClient

from app.models.user import User
from tests.helpers import bearer_headers, create_ticket, register_user


def test_create_ticket(client: TestClient) -> None:
    register_user(client)
    headers = bearer_headers(client, "employee@example.com")

    response = create_ticket(client, headers)

    assert response.status_code == 201
    body = response.json()
    assert body["ticket_number"].startswith("HD-")
    assert body["status"] == "open"
    assert body["priority"] == "high"
    assert body["creator"]["email"] == "employee@example.com"


def test_user_retrieves_only_their_own_tickets(client: TestClient) -> None:
    register_user(client, email="first@example.com", full_name="First User")
    first_headers = bearer_headers(client, "first@example.com")
    create_ticket(client, first_headers, title="First user's ticket")

    register_user(client, email="second@example.com", full_name="Second User")
    second_headers = bearer_headers(client, "second@example.com")
    create_ticket(client, second_headers, title="Second user's ticket")

    response = client.get("/api/v1/tickets", headers=second_headers)

    assert response.status_code == 200
    assert [ticket["title"] for ticket in response.json()] == ["Second user's ticket"]


def test_user_cannot_access_another_users_ticket(client: TestClient) -> None:
    register_user(client, email="owner@example.com", full_name="Ticket Owner")
    owner_headers = bearer_headers(client, "owner@example.com")
    ticket_id = create_ticket(client, owner_headers).json()["id"]

    register_user(client, email="intruder@example.com", full_name="Other Employee")
    intruder_headers = bearer_headers(client, "intruder@example.com")

    response = client.get(f"/api/v1/tickets/{ticket_id}", headers=intruder_headers)

    assert response.status_code == 404


def test_administrator_can_view_all_tickets(
    client: TestClient,
    create_administrator: Callable[[str, str, str], User],
) -> None:
    register_user(client)
    employee_headers = bearer_headers(client, "employee@example.com")
    create_ticket(client, employee_headers)
    create_administrator()
    admin_headers = bearer_headers(client, "admin@example.com", "AdminPass123!")

    response = client.get("/api/v1/admin/tickets", headers=admin_headers)

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["creator"]["email"] == "employee@example.com"


def test_employee_is_rejected_from_administrator_routes(client: TestClient) -> None:
    register_user(client)
    employee_headers = bearer_headers(client, "employee@example.com")

    response = client.get("/api/v1/admin/tickets", headers=employee_headers)

    assert response.status_code == 403
    assert response.json()["detail"] == "Administrator access is required"


def test_ticket_update_authorization(
    client: TestClient,
    create_administrator: Callable[[str, str, str], User],
) -> None:
    register_user(client, email="owner@example.com", full_name="Ticket Owner")
    owner_headers = bearer_headers(client, "owner@example.com")
    ticket_id = create_ticket(client, owner_headers).json()["id"]

    register_user(client, email="other@example.com", full_name="Other Employee")
    other_headers = bearer_headers(client, "other@example.com")
    forbidden = client.patch(
        f"/api/v1/tickets/{ticket_id}",
        headers=other_headers,
        json={"title": "Changed by another employee"},
    )
    assert forbidden.status_code == 404

    create_administrator()
    admin_headers = bearer_headers(client, "admin@example.com", "AdminPass123!")
    admin_update = client.patch(
        f"/api/v1/admin/tickets/{ticket_id}",
        headers=admin_headers,
        json={"status": "in_progress", "priority": "urgent"},
    )
    assert admin_update.status_code == 200
    assert admin_update.json()["status"] == "in_progress"
    assert admin_update.json()["priority"] == "urgent"

    owner_update = client.patch(
        f"/api/v1/tickets/{ticket_id}",
        headers=owner_headers,
        json={"title": "Owner can no longer edit this"},
    )
    assert owner_update.status_code == 409


def test_ticket_owner_can_add_comment(client: TestClient) -> None:
    register_user(client)
    headers = bearer_headers(client, "employee@example.com")
    ticket_id = create_ticket(client, headers).json()["id"]

    response = client.post(
        f"/api/v1/tickets/{ticket_id}/comments",
        headers=headers,
        json={"body": "The power light now blinks three times."},
    )

    assert response.status_code == 201
    detail = client.get(f"/api/v1/tickets/{ticket_id}", headers=headers)
    assert detail.json()["comments"][0]["body"].startswith("The power light")


def test_administrator_can_close_ticket_and_employee_sees_closed_state(
    client: TestClient,
    create_administrator: Callable[[str, str, str], User],
) -> None:
    register_user(client)
    employee_headers = bearer_headers(client, "employee@example.com")
    ticket_id = create_ticket(client, employee_headers).json()["id"]
    create_administrator()
    admin_headers = bearer_headers(client, "admin@example.com", "AdminPass123!")

    response = client.post(
        f"/api/v1/admin/tickets/{ticket_id}/close", headers=admin_headers
    )

    assert response.status_code == 200
    assert response.json()["status"] == "closed"
    employee_detail = client.get(
        f"/api/v1/tickets/{ticket_id}", headers=employee_headers
    )
    assert employee_detail.status_code == 200
    assert employee_detail.json()["status"] == "closed"
    assert (
        client.post(
            f"/api/v1/tickets/{ticket_id}/comments",
            headers=employee_headers,
            json={"body": "This should be rejected after closure."},
        ).status_code
        == 409
    )


def test_employee_cannot_use_administrator_close_route(client: TestClient) -> None:
    register_user(client)
    headers = bearer_headers(client, "employee@example.com")
    ticket_id = create_ticket(client, headers).json()["id"]

    response = client.post(f"/api/v1/admin/tickets/{ticket_id}/close", headers=headers)

    assert response.status_code == 403
    detail = client.get(f"/api/v1/tickets/{ticket_id}", headers=headers)
    assert detail.json()["status"] == "open"
