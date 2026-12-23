"""Offline, deterministic fixtures. Set TEST_DATABASE_URL to run the same suite on PostgreSQL."""
import json
import os
import secrets
import tempfile

TMP = tempfile.mkdtemp()
TEST_PASSWORDS = {
    "admin": secrets.token_urlsafe(12),
    "developer": secrets.token_urlsafe(12),
    "enduser": secrets.token_urlsafe(12),
}
os.environ.update(
    DATABASE_URL=os.environ.get("TEST_DATABASE_URL", f"sqlite:///{TMP}/test.db"),
    LLM_PROVIDER="mock", OPENAI_API_KEY="", MOCK_FAULTS="false", TRACES_DIR=f"{TMP}/traces",
    RATE_LIMIT_PER_MINUTE="0",
    SEED_DEMO_USERS="true",
    DEMO_ADMIN_PASSWORD=TEST_PASSWORDS["admin"],
    DEMO_DEVELOPER_PASSWORD=TEST_PASSWORDS["developer"],
    DEMO_ENDUSER_PASSWORD=TEST_PASSWORDS["enduser"])

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.database.models import Base  # noqa: E402
from app.database.session import get_engine, get_sessionmaker  # noqa: E402
from app.main import app  # noqa: E402
from app.services.llm import MockProvider  # noqa: E402

CHUNKS = {"limits#0": "Each token may send 600 requests per minute. Excess requests receive status 429."}
GOOD = {"title": "Rate limits", "audience": "developer", "breaking": False,
        "summary": "Each token may send 600 requests per minute.", "citations": ["limits#0"],
        "changes": ["Each token may send 600 requests per minute. [limits#0]",
                    "Excess requests receive status 429. [limits#0]"]}


class ScriptedProvider(MockProvider):
    """Returns the given outputs in order and remembers every prompt it received."""

    def __init__(self, *outputs):
        super().__init__(faults=False)
        self.outputs, self.calls = list(outputs), []

    def complete(self, messages, temperature):
        self.calls.append(messages)
        item = self.outputs.pop(0) if len(self.outputs) > 1 else self.outputs[0]
        return item if isinstance(item, str) else json.dumps(item)


@pytest.fixture(autouse=True)
def fresh_db():
    Base.metadata.drop_all(get_engine())
    Base.metadata.create_all(get_engine())
    yield


@pytest.fixture
def db():
    with get_sessionmaker()() as session:
        yield session


@pytest.fixture
def settings():
    return get_settings()


@pytest.fixture
def client():
    from app.services.users import seed_demo_users

    with get_sessionmaker()() as session:
        seed_demo_users(session, get_settings())
    with TestClient(app) as test_client:
        login = test_client.post("/api/v1/auth/login",
                                 json={"username": "admin", "password": TEST_PASSWORDS["admin"]})
        token = login.json()["data"]["access_token"]
        test_client.headers["Authorization"] = f"Bearer {token}"
        yield test_client


@pytest.fixture
def anon_client():
    from app.services.users import seed_demo_users

    with get_sessionmaker()() as session:
        seed_demo_users(session, get_settings())
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def indexed(db):
    """One small document whose only chunk id is limits#0."""
    from app.services.documents import ingest

    ingest(db, MockProvider(), get_settings(), "limits.txt", CHUNKS["limits#0"].encode())
