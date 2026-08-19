import json
import threading
import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from contextlib import AbstractContextManager
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.enums import AIConfidence, AIFailureCategory
from app.models.ticket import AIGenerationAudit, AIResponse, Ticket
from app.models.user import User
from app.services.ai import AIResult, AIService, AIServiceError
from tests.helpers import bearer_headers, create_ticket, register_user

AI_RESPONSE_TEXT = (
    "Likely issue: a local startup problem. Restart once, record the exact error, "
    "and tell us whether the power indicator appears."
)


class SuccessfulAI:
    def __init__(self, *, requires_human_assistance: bool = False) -> None:
        self.requires_human_assistance = requires_human_assistance
        self.calls: list[tuple[str, str]] = []

    def generate_ticket_response(self, title: str, description: str) -> AIResult:
        self.calls.append((title, description))
        return AIResult(
            AI_RESPONSE_TEXT,
            self.requires_human_assistance,
            "test",
            "stub",
        )


class FailingAI:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []

    def generate_ticket_response(self, title: str, description: str) -> AIResult:
        self.calls.append((title, description))
        raise AIServiceError("AI assistance is temporarily unavailable")


class ProviderResponse:
    def __init__(self, payload: object) -> None:
        self.payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> object:
        return self.payload


def completed_provider_payload(content: str | None = None) -> dict[str, object]:
    return {
        "status": "completed",
        "output": [
            {
                "type": "message",
                "role": "assistant",
                "status": "completed",
                "content": [
                    {
                        "type": "output_text",
                        "text": content
                        or json.dumps(
                            {
                                "response_text": AI_RESPONSE_TEXT,
                                "requires_human_assistance": False,
                                "confidence": "medium",
                                "category": "hardware",
                                "suggested_next_action": "Check the power indicator.",
                            }
                        ),
                    }
                ],
            }
        ],
    }


def openai_settings() -> Settings:
    return Settings(
        _env_file=None,
        database_url="sqlite+pysqlite:///:memory:",
        jwt_secret_key="provider-test-jwt-secret-at-least-32-characters",
        ai_mode="openai",
        openai_api_key="provider-test-api-key",
        openai_model="provider-test-model",
        ai_request_timeout_seconds=7,
    )


def test_ai_response_is_generated_and_persisted(
    client: TestClient,
    db_session: Session,
    override_ai_service: Callable[[object], AbstractContextManager[object]],
) -> None:
    register_user(client)
    headers = bearer_headers(client, "employee@example.com")
    ticket_id = create_ticket(client, headers).json()["id"]
    ai_service = SuccessfulAI()

    with override_ai_service(ai_service):
        response = client.post(
            f"/api/v1/tickets/{ticket_id}/ai-response", headers=headers
        )

    assert response.status_code == 201
    response_body = response.json()
    assert response_body["response_text"] == AI_RESPONSE_TEXT
    assert response_body["provider"] == "test"
    assert response_body["model"] == "stub"
    assert response_body["requires_human_assistance"] is False
    assert ai_service.calls == [
        ("Laptop issue", "The laptop will not start after applying an update.")
    ]

    persisted = db_session.get(AIResponse, uuid.UUID(response_body["id"]))
    persisted_ticket = db_session.get(Ticket, uuid.UUID(ticket_id))
    assert persisted is not None
    assert persisted.ticket_id == uuid.UUID(ticket_id)
    assert persisted.response_text == AI_RESPONSE_TEXT
    assert persisted_ticket is not None
    assert persisted_ticket.ai_assistance_provided is True
    assert persisted_ticket.human_assistance_required is False

    detail = client.get(f"/api/v1/tickets/{ticket_id}", headers=headers).json()
    assert detail["ai_responses"] == [response_body]
    assert detail["comments"] == []


def test_ai_recommendation_marks_human_help_without_escalating_ticket(
    client: TestClient,
    override_ai_service: Callable[[object], AbstractContextManager[object]],
) -> None:
    register_user(client)
    headers = bearer_headers(client, "employee@example.com")
    ticket_id = create_ticket(client, headers).json()["id"]

    with override_ai_service(SuccessfulAI(requires_human_assistance=True)):
        response = client.post(
            f"/api/v1/tickets/{ticket_id}/ai-response", headers=headers
        )

    assert response.status_code == 201
    assert response.json()["requires_human_assistance"] is True
    detail = client.get(f"/api/v1/tickets/{ticket_id}", headers=headers).json()
    assert detail["human_assistance_required"] is True
    assert detail["is_escalated"] is False


def test_ai_provider_failure_marks_human_help_required_and_persists_no_response(
    client: TestClient,
    db_session: Session,
    override_ai_service: Callable[[object], AbstractContextManager[object]],
) -> None:
    register_user(client)
    headers = bearer_headers(client, "employee@example.com")
    ticket_id = create_ticket(client, headers).json()["id"]
    ai_service = FailingAI()

    with override_ai_service(ai_service):
        response = client.post(
            f"/api/v1/tickets/{ticket_id}/ai-response", headers=headers
        )

    assert response.status_code == 502
    assert response.json()["detail"] == "AI assistance is temporarily unavailable"
    assert len(ai_service.calls) == 1
    persisted_count = db_session.scalar(
        select(func.count())
        .select_from(AIResponse)
        .where(AIResponse.ticket_id == uuid.UUID(ticket_id))
    )
    assert persisted_count == 0
    detail = client.get(f"/api/v1/tickets/{ticket_id}", headers=headers).json()
    assert detail["ai_assistance_provided"] is False
    assert detail["human_assistance_required"] is True
    assert detail["ai_responses"] == []


def test_unauthenticated_ai_request_is_rejected_before_calling_provider(
    client: TestClient,
    override_ai_service: Callable[[object], AbstractContextManager[object]],
) -> None:
    register_user(client)
    headers = bearer_headers(client, "employee@example.com")
    ticket_id = create_ticket(client, headers).json()["id"]
    client.cookies.clear()
    ai_service = SuccessfulAI()

    with override_ai_service(ai_service):
        response = client.post(f"/api/v1/tickets/{ticket_id}/ai-response")

    assert response.status_code == 401
    assert ai_service.calls == []


def test_user_cannot_generate_ai_for_another_users_ticket(
    client: TestClient,
    override_ai_service: Callable[[object], AbstractContextManager[object]],
) -> None:
    register_user(client, email="owner@example.com")
    ticket_id = create_ticket(
        client, bearer_headers(client, "owner@example.com")
    ).json()["id"]
    register_user(client, email="other@example.com")
    ai_service = SuccessfulAI()

    with override_ai_service(ai_service):
        response = client.post(
            f"/api/v1/tickets/{ticket_id}/ai-response",
            headers=bearer_headers(client, "other@example.com"),
        )

    assert response.status_code == 404
    assert ai_service.calls == []


def test_closed_ticket_rejects_ai_before_calling_provider(
    client: TestClient,
    create_administrator: Callable[[str, str, str], User],
    override_ai_service: Callable[[object], AbstractContextManager[object]],
) -> None:
    register_user(client)
    employee_headers = bearer_headers(client, "employee@example.com")
    ticket_id = create_ticket(client, employee_headers).json()["id"]
    create_administrator()
    admin_headers = bearer_headers(client, "admin@example.com", "AdminPass123!")
    assert (
        client.patch(
            f"/api/v1/admin/tickets/{ticket_id}",
            headers=admin_headers,
            json={"status": "closed"},
        ).status_code
        == 200
    )
    ai_service = SuccessfulAI()

    with override_ai_service(ai_service):
        response = client.post(
            f"/api/v1/tickets/{ticket_id}/ai-response", headers=employee_headers
        )

    assert response.status_code == 409
    assert ai_service.calls == []


def test_employee_cannot_set_escalation_through_either_update_route(
    client: TestClient,
) -> None:
    register_user(client)
    headers = bearer_headers(client, "employee@example.com")
    ticket_id = create_ticket(client, headers).json()["id"]

    employee_route = client.patch(
        f"/api/v1/tickets/{ticket_id}",
        headers=headers,
        json={"is_escalated": True},
    )
    administrator_route = client.patch(
        f"/api/v1/admin/tickets/{ticket_id}",
        headers=headers,
        json={"is_escalated": True},
    )

    assert employee_route.status_code == 422
    assert administrator_route.status_code == 403
    detail = client.get(f"/api/v1/tickets/{ticket_id}", headers=headers).json()
    assert detail["is_escalated"] is False
    assert detail["human_assistance_required"] is False


def test_administrator_can_escalate_ticket_and_owner_sees_persisted_state(
    client: TestClient,
    create_administrator: Callable[[str, str, str], User],
) -> None:
    register_user(client)
    employee_headers = bearer_headers(client, "employee@example.com")
    ticket_id = create_ticket(client, employee_headers).json()["id"]
    create_administrator()

    response = client.patch(
        f"/api/v1/admin/tickets/{ticket_id}",
        headers=bearer_headers(client, "admin@example.com", "AdminPass123!"),
        json={"is_escalated": True},
    )

    assert response.status_code == 200
    assert response.json()["is_escalated"] is True
    assert response.json()["human_assistance_required"] is True
    detail = client.get(f"/api/v1/tickets/{ticket_id}", headers=employee_headers).json()
    assert detail["is_escalated"] is True
    assert detail["human_assistance_required"] is True


def test_ai_cannot_clear_human_help_required_for_an_escalated_ticket(
    client: TestClient,
    create_administrator: Callable[[str, str, str], User],
    override_ai_service: Callable[[object], AbstractContextManager[object]],
) -> None:
    register_user(client)
    employee_headers = bearer_headers(client, "employee@example.com")
    ticket_id = create_ticket(client, employee_headers).json()["id"]
    create_administrator()
    admin_headers = bearer_headers(client, "admin@example.com", "AdminPass123!")
    assert (
        client.patch(
            f"/api/v1/admin/tickets/{ticket_id}",
            headers=admin_headers,
            json={"is_escalated": True},
        ).status_code
        == 200
    )

    with override_ai_service(SuccessfulAI(requires_human_assistance=False)):
        response = client.post(
            f"/api/v1/tickets/{ticket_id}/ai-response", headers=employee_headers
        )

    assert response.status_code == 201
    detail = client.get(f"/api/v1/tickets/{ticket_id}", headers=employee_headers).json()
    assert detail["is_escalated"] is True
    assert detail["human_assistance_required"] is True


def test_ai_and_human_messages_remain_distinct_for_employee_and_admin_views(
    client: TestClient,
    create_administrator: Callable[[str, str, str], User],
    override_ai_service: Callable[[object], AbstractContextManager[object]],
) -> None:
    register_user(client)
    employee_headers = bearer_headers(client, "employee@example.com")
    ticket_id = create_ticket(client, employee_headers).json()["id"]
    assert (
        client.post(
            f"/api/v1/tickets/{ticket_id}/comments",
            headers=employee_headers,
            json={"body": "Employee diagnostic details"},
        ).status_code
        == 201
    )
    create_administrator()
    admin_headers = bearer_headers(client, "admin@example.com", "AdminPass123!")
    assert (
        client.post(
            f"/api/v1/admin/tickets/{ticket_id}/comments",
            headers=admin_headers,
            json={"body": "Administrator follow-up"},
        ).status_code
        == 201
    )

    with override_ai_service(SuccessfulAI()):
        assert (
            client.post(
                f"/api/v1/tickets/{ticket_id}/ai-response", headers=employee_headers
            ).status_code
            == 201
        )

    for route, headers in (
        (f"/api/v1/tickets/{ticket_id}", employee_headers),
        (f"/api/v1/admin/tickets/{ticket_id}", admin_headers),
    ):
        detail = client.get(route, headers=headers).json()
        assert [
            (item["body"], item["author"]["role"]) for item in detail["comments"]
        ] == [
            ("Employee diagnostic details", "employee"),
            ("Administrator follow-up", "administrator"),
        ]
        assert [item["response_text"] for item in detail["ai_responses"]] == [
            AI_RESPONSE_TEXT
        ]
        assert AI_RESPONSE_TEXT not in {item["body"] for item in detail["comments"]}


def test_database_commit_failure_rolls_back_ai_response_and_ticket_flags(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    override_ai_service: Callable[[object], AbstractContextManager[object]],
) -> None:
    register_user(client)
    headers = bearer_headers(client, "employee@example.com")
    ticket_id = create_ticket(client, headers).json()["id"]
    original_commit = Session.commit

    failed_once = False

    def fail_ai_response_commit(db: Session) -> None:
        nonlocal failed_once
        if not failed_once and any(
            isinstance(instance, AIGenerationAudit) for instance in db.new
        ):
            failed_once = True
            raise OperationalError(
                "forced AI response insert failure", {}, RuntimeError("test failure")
            )
        original_commit(db)

    with override_ai_service(SuccessfulAI()), monkeypatch.context() as patch:
        patch.setattr(Session, "commit", fail_ai_response_commit)
        response = client.post(
            f"/api/v1/tickets/{ticket_id}/ai-response", headers=headers
        )

    assert response.status_code == 503

    detail = client.get(f"/api/v1/tickets/{ticket_id}", headers=headers).json()
    assert detail["ai_assistance_provided"] is False
    assert detail["human_assistance_required"] is True
    assert detail["ai_generation_in_progress"] is False
    assert detail["ai_responses"] == []


def test_concurrent_ai_requests_save_one_response_and_return_one_conflict(
    client: TestClient,
    tmp_path: Path,
    override_ai_service: Callable[[object], AbstractContextManager[object]],
) -> None:
    race_engine = create_engine(
        f"sqlite+pysqlite:///{tmp_path / 'ai-race.db'}",
        connect_args={"check_same_thread": False},
    )
    race_session_factory = sessionmaker(
        bind=race_engine, autoflush=False, expire_on_commit=False
    )
    Base.metadata.create_all(bind=race_engine)

    def race_database():
        with race_session_factory() as db:
            yield db

    class ConcurrentAI:
        def __init__(self) -> None:
            self.started = threading.Event()
            self.release = threading.Event()
            self.lock = threading.Lock()
            self.call_count = 0

        def generate_ticket_response(self, title: str, description: str) -> AIResult:
            del title, description
            with self.lock:
                call_number = self.call_count
                self.call_count += 1
            self.started.set()
            assert self.release.wait(timeout=5)
            return AIResult(
                f"Concurrent troubleshooting response number {call_number} is safely persisted.",
                False,
                "test",
                f"concurrent-{call_number}",
            )

    previous_database_override = app.dependency_overrides[get_db]
    app.dependency_overrides[get_db] = race_database
    ai_service = ConcurrentAI()
    try:
        register_user(client)
        headers = bearer_headers(client, "employee@example.com")
        ticket_id = create_ticket(client, headers).json()["id"]

        def request_once() -> httpx.Response:
            with TestClient(app) as concurrent_client:
                return concurrent_client.post(
                    f"/api/v1/tickets/{ticket_id}/ai-response", headers=headers
                )

        with (
            override_ai_service(ai_service),
            ThreadPoolExecutor(max_workers=2) as executor,
        ):
            first = executor.submit(request_once)
            assert ai_service.started.wait(timeout=5)
            second = executor.submit(request_once)
            second_response = second.result(timeout=5)
            ai_service.release.set()
            first_response = first.result(timeout=5)
            responses = [first_response, second_response]

        assert sorted(response.status_code for response in responses) == [201, 409]
        assert ai_service.call_count == 1
        detail = client.get(f"/api/v1/tickets/{ticket_id}", headers=headers).json()
        assert len(detail["ai_responses"]) == 1
        assert detail["ai_responses"][0]["model"] == "concurrent-0"
    finally:
        app.dependency_overrides[get_db] = previous_database_override
        race_engine.dispose()


def test_openai_provider_receives_only_truncated_ticket_fields(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, object] = {}

    def fake_post(url: str, **kwargs: object) -> ProviderResponse:
        captured["url"] = url
        captured.update(kwargs)
        return ProviderResponse(completed_provider_payload())

    monkeypatch.setattr("app.services.ai.httpx.post", fake_post)
    result = AIService(openai_settings()).generate_ticket_response(
        "T" * 200, "D" * 11000
    )

    assert result.response_text == AI_RESPONSE_TEXT
    assert result.provider == "openai"
    assert result.model == "provider-test-model"
    assert result.confidence == AIConfidence.MEDIUM
    assert captured["url"] == "https://api.openai.com/v1/responses"
    assert captured["headers"] == {"Authorization": "Bearer provider-test-api-key"}
    assert captured["timeout"] == 7
    provider_payload = captured["json"]
    assert isinstance(provider_payload, dict)
    assert provider_payload["model"] == "provider-test-model"
    assert provider_payload["store"] is False
    text_format = provider_payload["text"]["format"]
    assert text_format["type"] == "json_schema"
    assert text_format["strict"] is True
    assert text_format["schema"]["additionalProperties"] is False
    assert set(text_format["schema"]["required"]) == {
        "response_text",
        "requires_human_assistance",
        "confidence",
        "category",
        "suggested_next_action",
    }
    assert set(text_format["schema"]["properties"]) == {
        "response_text",
        "requires_human_assistance",
        "confidence",
        "category",
        "suggested_next_action",
    }
    input_items = provider_payload["input"]
    assert isinstance(input_items, list)
    user_input = next(item for item in input_items if item["role"] == "user")
    user_content = user_input["content"]
    if isinstance(user_content, list):
        assert [item["type"] for item in user_content] == ["input_text"]
        user_content = user_content[0]["text"]
    user_payload = json.loads(user_content)
    assert set(user_payload) == {"ticket", "approved_reference_articles"}
    assert user_payload["ticket"]["title"] == "T" * 160
    assert user_payload["ticket"]["description"] == "D" * 10000
    assert user_payload["approved_reference_articles"] == []


def test_openai_provider_payload_redacts_secrets_from_ticket_text(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured_payload: dict[str, object] = {}

    def fake_post(url: str, **kwargs: object) -> ProviderResponse:
        del url
        captured_payload.update(kwargs["json"])
        return ProviderResponse(completed_provider_payload())

    monkeypatch.setattr("app.services.ai.httpx.post", fake_post)
    result = AIService(openai_settings()).generate_ticket_response(
        "VPN login fails; password=TitleSecret123!",
        (
            "The login page rejects Authorization: Bearer "
            "eyJhbGciOiJIUzI1NiJ9.ticket-secret.signature and "
            "OPENAI_API_KEY=sk-proj-ticket-secret-123456."
        ),
    )

    assert result.response_text == AI_RESPONSE_TEXT
    serialized_payload = json.dumps(captured_payload)
    assert "TitleSecret123!" not in serialized_payload
    assert "eyJhbGciOiJIUzI1NiJ9.ticket-secret.signature" not in serialized_payload
    assert "sk-proj-ticket-secret-123456" not in serialized_payload
    assert "VPN login fails" in serialized_payload


@pytest.mark.parametrize(
    "provider_error, expected_category",
    [
        (httpx.ReadTimeout("provider timed out"), AIFailureCategory.TIMEOUT),
        (
            httpx.HTTPStatusError(
                "rate limited",
                request=httpx.Request("POST", "https://provider.invalid"),
                response=httpx.Response(429),
            ),
            AIFailureCategory.RATE_LIMIT,
        ),
    ],
    ids=["timeout", "http-error"],
)
def test_openai_transport_failures_are_sanitized(
    monkeypatch: pytest.MonkeyPatch,
    provider_error: httpx.HTTPError,
    expected_category: AIFailureCategory,
) -> None:
    def fail_post(*args: object, **kwargs: object) -> None:
        del args, kwargs
        raise provider_error

    monkeypatch.setattr("app.services.ai.httpx.post", fail_post)

    with pytest.raises(AIServiceError) as error:
        AIService(openai_settings()).generate_ticket_response(
            "Laptop issue", "It will not start"
        )
    assert error.value.category == expected_category


@pytest.mark.parametrize(
    "payload, expected_category",
    [
        ({}, AIFailureCategory.INVALID_RESPONSE),
        (
            {**completed_provider_payload(), "status": "incomplete"},
            AIFailureCategory.INCOMPLETE,
        ),
        ({"status": "completed", "output": []}, AIFailureCategory.INVALID_RESPONSE),
        (
            {
                "status": "completed",
                "output": [
                    {
                        "type": "message",
                        "role": "assistant",
                        "status": "completed",
                        "content": [],
                    }
                ],
            },
            AIFailureCategory.INVALID_RESPONSE,
        ),
        (
            {
                "status": "completed",
                "output": [
                    {
                        "type": "message",
                        "role": "assistant",
                        "status": "completed",
                        "content": [
                            {"type": "refusal", "refusal": "I cannot help with that."}
                        ],
                    }
                ],
            },
            AIFailureCategory.REFUSAL,
        ),
        (completed_provider_payload("not JSON"), AIFailureCategory.INVALID_RESPONSE),
        (
            completed_provider_payload(
                json.dumps(
                    {
                        "response_text": "too short",
                        "requires_human_assistance": False,
                    }
                )
            ),
            AIFailureCategory.INVALID_RESPONSE,
        ),
        (
            completed_provider_payload(
                json.dumps(
                    {
                        "response_text": AI_RESPONSE_TEXT,
                        "requires_human_assistance": False,
                        "confidence": "medium",
                        "category": "hardware",
                        "suggested_next_action": "Check the power indicator.",
                        "unexpected": "field",
                    }
                )
            ),
            AIFailureCategory.INVALID_RESPONSE,
        ),
    ],
    ids=[
        "missing-status",
        "incomplete",
        "missing-output",
        "missing-content",
        "refusal",
        "invalid-json",
        "short-text",
        "extra-field",
    ],
)
def test_invalid_openai_responses_are_sanitized(
    monkeypatch: pytest.MonkeyPatch,
    payload: object,
    expected_category: AIFailureCategory,
) -> None:
    monkeypatch.setattr(
        "app.services.ai.httpx.post", lambda *args, **kwargs: ProviderResponse(payload)
    )

    with pytest.raises(AIServiceError) as error:
        AIService(openai_settings()).generate_ticket_response(
            "Laptop issue", "It will not start"
        )
    assert error.value.category == expected_category


def test_mock_mode_is_deterministic_and_never_calls_external_provider(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = openai_settings().model_copy(
        update={"ai_mode": "mock", "openai_api_key": None}
    )

    def unexpected_network_call(*args: object, **kwargs: object) -> None:
        del args, kwargs
        pytest.fail("mock AI mode attempted an external provider call")

    monkeypatch.setattr("app.services.ai.httpx.post", unexpected_network_call)
    service = AIService(settings)

    normal = service.generate_ticket_response(
        "Printer offline", "The printer is unavailable"
    )
    sensitive = service.generate_ticket_response(
        "Possible phishing", "I may have entered my password into a suspicious page"
    )

    assert normal.provider == "mock"
    assert normal.model == "deterministic-tier-1"
    assert normal.requires_human_assistance is False
    assert sensitive.requires_human_assistance is True
    assert "Do not send passwords" in sensitive.response_text
