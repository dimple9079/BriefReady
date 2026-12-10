from __future__ import annotations

import os

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("JWT_SECRET", "test-secret-not-for-production-0123456789")
os.environ.setdefault("PASSWORD_HASH_ITERATIONS", "1000")
os.environ.setdefault("WEBHOOK_ALLOW_PRIVATE_TARGETS", "true")
for k in ("LLM_API_KEY", "LLM_BASE_URL", "LLM_MODEL"):
    os.environ.pop(k, None)

import asyncio  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db.session import configure_engine  # noqa: E402
from app.engines.lexicon import get_lexicon  # noqa: E402
from app.engines.pipeline import run_analysis  # noqa: E402
from app.main import create_app  # noqa: E402
from app.schemas.analysis import AnalyzeRequest  # noqa: E402
from app.services import analysis_service  # noqa: E402

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")  # e.g. postgresql://user:pass@localhost/briefready_test


async def _reset_schema(url: str) -> None:
    from sqlalchemy.ext.asyncio import create_async_engine

    import app.models  # noqa: F401
    from app.db.base import Base

    engine = create_async_engine(url)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest.fixture
def app(tmp_path):
    """Isolated database per test: a temp SQLite file, or a reset PostgreSQL schema when TEST_DATABASE_URL is set."""
    if TEST_DATABASE_URL:
        from app.core.config import Settings

        url = Settings(database_url=TEST_DATABASE_URL).database_url
        asyncio.run(_reset_schema(url))
        configure_engine(url)
    else:
        configure_engine(f"sqlite+aiosqlite:///{tmp_path / 'test.db'}")
    return create_app()


@pytest.fixture
def client(app):
    with TestClient(app) as c:
        yield c


@pytest.fixture
def lex():
    return get_lexicon()


def analyze_sync(raw: str | None = None, messages: list | None = None, project_type: str = "other", **kw):
    conv = {"raw_text": raw} if raw is not None else {"messages": messages}
    req = AnalyzeRequest(conversation=conv, project_type=project_type, **kw)
    return asyncio.run(run_analysis(req, get_lexicon(), None, llm_configured=False))


def sample(sample_id: str):
    s = analysis_service.get_sample(sample_id)
    assert s is not None
    return s


def auth_headers(client: TestClient, email: str = "owner@example.com", name: str = "Owner") -> dict[str, str]:
    r = client.post("/api/v1/auth/register", json={"email": email, "password": "correct-horse-1", "display_name": name})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def by_title(findings, title):
    return [f for f in findings if (f["title"] if isinstance(f, dict) else f.title) == title]
