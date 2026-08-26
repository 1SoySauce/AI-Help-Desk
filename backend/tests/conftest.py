import os
from collections.abc import Callable, Generator
from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

os.environ["JWT_SECRET_KEY"] = (
    "test-only-jwt-secret-that-is-not-used-outside-the-test-suite"
)
os.environ["DATABASE_URL"] = "sqlite+pysqlite:///:memory:"
os.environ["ENVIRONMENT"] = "testing"
os.environ["DEBUG"] = "false"
os.environ["AI_MODE"] = "mock"
os.environ["AUTH_COOKIE_SECURE"] = "false"

from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models import User
from app.models.enums import UserRole
from app.services.ai import get_ai_service

engine = create_engine(
    "sqlite+pysqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def override_get_db() -> Generator[Session, None, None]:
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(autouse=True)
def reset_database() -> Generator[None, None, None]:
    app.dependency_overrides.clear()
    app.dependency_overrides[get_db] = override_get_db
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    try:
        yield
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def db_session() -> Generator[Session, None, None]:
    with TestingSessionLocal() as db:
        yield db


@pytest.fixture
def override_ai_service():
    @contextmanager
    def _override(service: object):
        previous = app.dependency_overrides.get(get_ai_service)
        app.dependency_overrides[get_ai_service] = lambda: service
        try:
            yield service
        finally:
            if previous is None:
                app.dependency_overrides.pop(get_ai_service, None)
            else:
                app.dependency_overrides[get_ai_service] = previous

    return _override


@pytest.fixture
def create_administrator() -> Callable[[str, str, str], User]:
    def _create(
        email: str = "admin@example.com",
        password: str = "AdminPass123!",
        full_name: str = "Help Desk Admin",
    ) -> User:
        with TestingSessionLocal() as db:
            user = User(
                email=email,
                full_name=full_name,
                password_hash=hash_password(password),
                role=UserRole.ADMINISTRATOR,
            )
            db.add(user)
            db.commit()
            db.refresh(user)
            db.expunge(user)
            return user

    return _create
