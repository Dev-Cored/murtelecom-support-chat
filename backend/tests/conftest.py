import logging
from collections.abc import AsyncGenerator, Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.db import get_db
from app.main import app

BACKEND_DIR = Path(__file__).resolve().parent.parent

# тесты не пишут в настоящий файл логов, только в консоль pytest
_logger = logging.getLogger("murtelecom")
for _handler in list(_logger.handlers):
    if isinstance(_handler, logging.FileHandler):
        _logger.removeHandler(_handler)
        _handler.close()


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    """Клиент API с чистой временной базой, созданной миграциями."""
    db_url = f"sqlite+aiosqlite:///{(tmp_path / 'test.db').as_posix()}"

    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    alembic_cfg.attributes["database_url"] = db_url
    command.upgrade(alembic_cfg, "head")

    engine = create_async_engine(db_url, poolclass=NullPool)
    TestSession = async_sessionmaker(engine, expire_on_commit=False)

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with TestSession() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def register_and_login(client: TestClient, username: str) -> dict[str, str]:
    client.post("/auth/register", json={"username": username, "password": "murmur123"})
    response = client.post("/auth/login", json={"username": username, "password": "murmur123"})
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def auth_headers(client: TestClient) -> dict[str, str]:
    return register_and_login(client, "kitten")


@pytest.fixture
def other_headers(client: TestClient) -> dict[str, str]:
    return register_and_login(client, "stranger")


@pytest.fixture
def session_id(client: TestClient, auth_headers: dict[str, str]) -> int:
    return client.post("/chat/session", headers=auth_headers).json()["id"]
