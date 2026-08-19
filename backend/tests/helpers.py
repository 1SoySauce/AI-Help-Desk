from fastapi.testclient import TestClient

DEFAULT_PASSWORD = "StrongPass123!"


def register_user(
    client: TestClient,
    email: str = "employee@example.com",
    password: str = DEFAULT_PASSWORD,
    full_name: str = "Example Employee",
):
    return client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "full_name": full_name},
    )


def login_user(
    client: TestClient,
    email: str = "employee@example.com",
    password: str = DEFAULT_PASSWORD,
):
    return client.post(
        "/api/v1/auth/login",
        data={"username": email, "password": password},
    )


def bearer_headers(client: TestClient, email: str, password: str = DEFAULT_PASSWORD):
    login_response = login_user(client, email, password)
    assert login_response.status_code == 200
    return {"Authorization": f"Bearer {login_response.json()['access_token']}"}


def create_ticket(
    client: TestClient, headers: dict[str, str], title: str = "Laptop issue"
):
    return client.post(
        "/api/v1/tickets",
        headers=headers,
        json={
            "title": title,
            "description": "The laptop will not start after applying an update.",
            "category": "hardware",
            "priority": "high",
        },
    )
