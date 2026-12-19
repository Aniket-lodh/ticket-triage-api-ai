import pytest
from httpx import ASGITransport, AsyncClient

from ticket_triage.config import Settings
from ticket_triage.main import create_app


@pytest.fixture
def test_settings() -> Settings:
    return Settings(
        database_url="postgresql+asyncpg://ticket_triage:ticket_triage_dev@localhost:5432/ticket_triage",
        llm_api_key="test-key",
    )


@pytest.fixture
async def client(test_settings: Settings) -> AsyncClient:
    app = create_app(test_settings)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.mark.asyncio
async def test_health_returns_ok(client: AsyncClient) -> None:
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}