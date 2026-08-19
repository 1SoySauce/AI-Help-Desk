import json
import logging
from collections.abc import Callable
from contextlib import AbstractContextManager
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import AIMode, Settings, get_settings
from app.main import app
from app.models.enums import AIConfidence, AIFailureCategory
from app.services.ai import AIResult, AIService, AIServiceError, sanitize_ticket_text
from app.services.knowledge import KnowledgeExcerpt
from tests.helpers import bearer_headers, create_ticket, register_user


def settings_for(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "_env_file": None,
        "database_url": "sqlite+pysqlite:///:memory:",
        "jwt_secret_key": "phase-four-test-jwt-secret-at-least-32-characters",
        "ai_mode": "mock",
        "openai_api_key": None,
        "openai_model": None,
        "ai_request_cooldown_seconds": 0,
    }
    values.update(overrides)
    return Settings(**values)


class Phase4AIStub:
    def __init__(
        self,
        *,
        confidence: AIConfidence = AIConfidence.HIGH,
        requires_human_assistance: bool = False,
        category: str = "hardware",
    ) -> None:
        self.confidence = confidence
        self.requires_human_assistance = requires_human_assistance
        self.category = category
        self.calls: list[tuple[str, str, tuple[KnowledgeExcerpt, ...]]] = []

    def generate_ticket_response(
        self,
        title: str,
        description: str,
        knowledge_articles: tuple[KnowledgeExcerpt, ...] | list[KnowledgeExcerpt] = (),
    ) -> AIResult:
        self.calls.append((title, description, tuple(knowledge_articles)))
        return AIResult(
            response_text=(
                "Check the approved startup procedure, record the power indicator, and "
                "send the exact error text to the help desk if the laptop still fails."
            ),
            requires_human_assistance=self.requires_human_assistance,
            provider="mock",
            model="phase4-stub",
            confidence=self.confidence,
            category=self.category,
            suggested_next_action="Record the power indicator and exact error.",
        )


def test_mock_configuration_requires_no_provider_key() -> None:
    settings = settings_for()
    assert settings.ai_mode == AIMode.MOCK
    assert settings.openai_api_key is None


@pytest.mark.parametrize(
    "overrides, expected_message",
    [
        ({"ai_mode": "openai", "openai_model": "gpt-4.1-mini"}, "OPENAI_API_KEY"),
        (
            {"ai_mode": "openai", "openai_api_key": "test-key", "openai_model": ""},
            "OPENAI_MODEL",
        ),
        ({"ai_mode": "unsupported"}, "AI_MODE"),
        ({"ai_request_timeout_seconds": 0}, "AI_REQUEST_TIMEOUT_SECONDS"),
    ],
)
def test_invalid_live_configuration_fails_validation(
    overrides: dict[str, object], expected_message: str
) -> None:
    with pytest.raises(ValidationError) as error:
        settings_for(**overrides)
    assert expected_message.lower() in str(error.value).lower()


def test_compose_passes_authoritative_ai_environment_to_backend() -> None:
    compose = Path("../docker-compose.yml").read_text(encoding="utf-8")
    assert "AI_MODE: ${AI_MODE:?" in compose
    assert "AI_MODE: mock" not in compose
    for name in (
        "OPENAI_API_KEY",
        "OPENAI_MODEL",
        "AI_REQUEST_TIMEOUT_SECONDS",
        "AI_MAX_ATTEMPTS_PER_TICKET",
        "AI_REQUEST_COOLDOWN_SECONDS",
    ):
        assert f"{name}:" in compose


def test_admin_ai_status_is_protected_and_never_exposes_a_key(
    client: TestClient,
    create_administrator: Callable[..., object],
) -> None:
    assert client.get("/api/v1/admin/ai/status").status_code == 401
    register_user(client)
    assert (
        client.get(
            "/api/v1/admin/ai/status",
            headers=bearer_headers(client, "employee@example.com"),
        ).status_code
        == 403
    )

    create_administrator()
    response = client.get(
        "/api/v1/admin/ai/status",
        headers=bearer_headers(client, "admin@example.com", "AdminPass123!"),
    )
    assert response.status_code == 200
    assert response.json() == {
        "mode": "mock",
        "model": "deterministic-tier-1",
        "key_configured": False,
        "provider_status": "offline_mock_ready",
    }
    assert "secret" not in response.text.lower()


def test_startup_logs_mode_without_secret_values(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="app.main")
    with TestClient(app):
        pass
    assert "AI provider mode: mock" in caplog.text
    assert "OPENAI_API_KEY" not in caplog.text


def test_administrator_manages_articles_and_employee_only_sees_approved_active(
    client: TestClient,
    create_administrator: Callable[..., object],
) -> None:
    create_administrator()
    admin_headers = bearer_headers(client, "admin@example.com", "AdminPass123!")
    approved = client.post(
        "/api/v1/admin/knowledge-articles",
        headers=admin_headers,
        json={
            "title": "Laptop startup recovery",
            "content": "Record the power light and use the approved startup recovery checklist.",
            "category": "hardware",
            "tags": ["Laptop", "startup"],
            "approved_for_ai": True,
        },
    )
    assert approved.status_code == 201
    unapproved = client.post(
        "/api/v1/admin/knowledge-articles",
        headers=admin_headers,
        json={
            "title": "Draft internal procedure",
            "content": "This draft procedure is not yet approved for employee or AI use.",
            "category": "draft",
            "tags": [],
            "approved_for_ai": False,
        },
    )
    assert unapproved.status_code == 201

    register_user(client)
    employee_headers = bearer_headers(client, "employee@example.com")
    visible = client.get("/api/v1/knowledge-articles", headers=employee_headers)
    assert [item["id"] for item in visible.json()] == [approved.json()["id"]]
    assert (
        client.post(
            "/api/v1/admin/knowledge-articles",
            headers=employee_headers,
            json={
                "title": "Forbidden change",
                "content": "Employees must not be able to create approved internal articles.",
                "category": "security",
                "tags": [],
                "approved_for_ai": True,
            },
        ).status_code
        == 403
    )

    archived = client.patch(
        f"/api/v1/admin/knowledge-articles/{approved.json()['id']}",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert archived.status_code == 200
    assert archived.json()["is_active"] is False
    assert (
        client.get("/api/v1/knowledge-articles", headers=employee_headers).json() == []
    )


def test_grounding_sources_are_sent_and_persisted_for_employee_and_admin(
    client: TestClient,
    create_administrator: Callable[..., object],
    override_ai_service: Callable[[object], AbstractContextManager[object]],
) -> None:
    create_administrator()
    admin_headers = bearer_headers(client, "admin@example.com", "AdminPass123!")
    article = client.post(
        "/api/v1/admin/knowledge-articles",
        headers=admin_headers,
        json={
            "title": "Laptop startup recovery",
            "content": "When a laptop will not start after an update, record the power indicator.",
            "category": "hardware",
            "tags": ["laptop", "startup", "update"],
            "approved_for_ai": True,
        },
    ).json()
    register_user(client)
    employee_headers = bearer_headers(client, "employee@example.com")
    ticket_id = create_ticket(client, employee_headers).json()["id"]
    service = Phase4AIStub()

    with override_ai_service(service):
        response = client.post(
            f"/api/v1/tickets/{ticket_id}/ai-response", headers=employee_headers
        )

    assert response.status_code == 201
    assert [source["article_id"] for source in response.json()["sources"]] == [
        article["id"]
    ]
    assert service.calls[0][2][0].title == "Laptop startup recovery"
    employee_detail = client.get(
        f"/api/v1/tickets/{ticket_id}", headers=employee_headers
    ).json()
    assert employee_detail["ai_responses"][0]["sources"][0]["title"] == article["title"]
    admin_detail = client.get(
        f"/api/v1/admin/tickets/{ticket_id}", headers=admin_headers
    ).json()
    assert admin_detail["ai_generation_audits"][0]["knowledge_article_ids"] == [
        article["id"]
    ]


def test_security_rule_escalates_even_when_model_does_not(
    client: TestClient,
    override_ai_service: Callable[[object], AbstractContextManager[object]],
) -> None:
    register_user(client)
    headers = bearer_headers(client, "employee@example.com")
    ticket_id = create_ticket(client, headers, title="Possible phishing email").json()[
        "id"
    ]
    with override_ai_service(Phase4AIStub()):
        response = client.post(
            f"/api/v1/tickets/{ticket_id}/ai-response", headers=headers
        )
    assert response.status_code == 201
    assert response.json()["requires_human_assistance"] is True
    detail = client.get(f"/api/v1/tickets/{ticket_id}", headers=headers).json()
    assert detail["escalation_reason"] == "security_sensitive"


def test_attempt_limit_escalates_after_configured_number_of_requests(
    client: TestClient,
    override_ai_service: Callable[[object], AbstractContextManager[object]],
) -> None:
    register_user(client)
    headers = bearer_headers(client, "employee@example.com")
    ticket_id = create_ticket(client, headers).json()["id"]
    settings = settings_for(ai_max_attempts_per_ticket=2)
    previous = app.dependency_overrides.get(get_settings)
    app.dependency_overrides[get_settings] = lambda: settings
    try:
        with override_ai_service(Phase4AIStub()):
            first = client.post(
                f"/api/v1/tickets/{ticket_id}/ai-response", headers=headers
            )
            second = client.post(
                f"/api/v1/tickets/{ticket_id}/ai-response", headers=headers
            )
            third = client.post(
                f"/api/v1/tickets/{ticket_id}/ai-response", headers=headers
            )
        assert [first.status_code, second.status_code, third.status_code] == [
            201,
            201,
            409,
        ], [
            first.json(),
            second.json(),
            third.json(),
        ]
        detail = client.get(f"/api/v1/tickets/{ticket_id}", headers=headers).json()
        assert detail["ai_attempt_count"] == 2
        assert detail["human_assistance_required"] is True
        assert detail["escalation_reason"] == "repeated_ai_attempts"
    finally:
        if previous is None:
            app.dependency_overrides.pop(get_settings, None)
        else:
            app.dependency_overrides[get_settings] = previous


def test_daily_user_limit_blocks_ai_across_multiple_tickets(
    client: TestClient,
    override_ai_service: Callable[[object], AbstractContextManager[object]],
) -> None:
    register_user(client)
    headers = bearer_headers(client, "employee@example.com")
    first_ticket = create_ticket(client, headers, title="First laptop issue").json()[
        "id"
    ]
    second_ticket = create_ticket(client, headers, title="Second laptop issue").json()[
        "id"
    ]
    settings = settings_for(ai_max_requests_per_user_per_day=1)
    previous = app.dependency_overrides.get(get_settings)
    app.dependency_overrides[get_settings] = lambda: settings
    try:
        with override_ai_service(Phase4AIStub()):
            first = client.post(
                f"/api/v1/tickets/{first_ticket}/ai-response", headers=headers
            )
            second = client.post(
                f"/api/v1/tickets/{second_ticket}/ai-response", headers=headers
            )
        assert first.status_code == 201
        assert second.status_code == 429
        assert "daily AI assistance limit" in second.json()["detail"]
        detail = client.get(f"/api/v1/tickets/{second_ticket}", headers=headers).json()
        assert detail["human_assistance_required"] is True
        assert detail["escalation_reason"] == "repeated_ai_attempts"
    finally:
        if previous is None:
            app.dependency_overrides.pop(get_settings, None)
        else:
            app.dependency_overrides[get_settings] = previous


def test_admin_review_note_is_not_exposed_to_employee(
    client: TestClient,
    create_administrator: Callable[..., object],
    override_ai_service: Callable[[object], AbstractContextManager[object]],
) -> None:
    register_user(client)
    employee_headers = bearer_headers(client, "employee@example.com")
    ticket_id = create_ticket(client, employee_headers).json()["id"]
    with override_ai_service(Phase4AIStub()):
        response_id = client.post(
            f"/api/v1/tickets/{ticket_id}/ai-response", headers=employee_headers
        ).json()["id"]
    create_administrator()
    admin_headers = bearer_headers(client, "admin@example.com", "AdminPass123!")
    review = client.put(
        f"/api/v1/admin/ai/responses/{response_id}/review",
        headers=admin_headers,
        json={"rating": "unsafe", "internal_note": "Do not expose this internal note."},
    )
    assert review.status_code == 200
    admin_detail = client.get(
        f"/api/v1/admin/tickets/{ticket_id}", headers=admin_headers
    ).json()
    assert admin_detail["ai_responses"][0]["review"]["rating"] == "unsafe"
    assert admin_detail["is_escalated"] is True
    employee_detail = client.get(
        f"/api/v1/tickets/{ticket_id}", headers=employee_headers
    )
    assert "internal_note" not in employee_detail.text
    assert "Do not expose" not in employee_detail.text


@pytest.mark.parametrize(
    "status_code, body, category",
    [
        (401, {}, AIFailureCategory.AUTHENTICATION),
        (403, {}, AIFailureCategory.PERMISSION),
        (429, {"error": {"code": "insufficient_quota"}}, AIFailureCategory.QUOTA),
        (429, {"error": {"code": "rate_limit_exceeded"}}, AIFailureCategory.RATE_LIMIT),
        (
            400,
            {"error": {"message": "model is not available"}},
            AIFailureCategory.MODEL_ACCESS,
        ),
        (500, {}, AIFailureCategory.PROVIDER_HTTP),
    ],
)
def test_provider_http_failures_are_categorized(
    monkeypatch: pytest.MonkeyPatch,
    status_code: int,
    body: dict[str, object],
    category: AIFailureCategory,
) -> None:
    response = httpx.Response(
        status_code,
        request=httpx.Request("POST", "https://api.openai.com/v1/responses"),
        json=body,
    )
    monkeypatch.setattr("app.services.ai.httpx.post", lambda *args, **kwargs: response)
    live = settings_for(
        ai_mode="openai",
        openai_api_key="provider-test-key",
        openai_model="provider-test-model",
    )
    with pytest.raises(AIServiceError) as error:
        AIService(live).generate_ticket_response(
            "Laptop issue", "The laptop will not start"
        )
    assert error.value.category == category


def test_live_provider_failure_never_returns_mock_result(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "app.services.ai.httpx.post",
        lambda *args, **kwargs: (_ for _ in ()).throw(httpx.ConnectError("offline")),
    )
    live = settings_for(
        ai_mode="openai",
        openai_api_key="provider-test-key",
        openai_model="provider-test-model",
    )
    with pytest.raises(AIServiceError) as error:
        AIService(live).generate_ticket_response(
            "Laptop issue", "The laptop will not start"
        )
    assert error.value.category == AIFailureCategory.CONNECTION


def test_redaction_covers_keys_private_material_and_connection_strings() -> None:
    title, description, changed = sanitize_ticket_text(
        "Database password=SuperSecret!",
        (
            "Use sk-proj-abcdefghijklmnop and postgresql://user:pass@db/internal. "
            "-----BEGIN PRIVATE KEY-----\nprivate-material\n-----END PRIVATE KEY-----"
        ),
    )
    serialized = json.dumps({"title": title, "description": description})
    assert changed is True
    assert "SuperSecret" not in serialized
    assert "sk-proj" not in serialized
    assert "user:pass" not in serialized
    assert "private-material" not in serialized
