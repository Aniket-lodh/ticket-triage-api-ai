import math

import pytest
from sqlalchemy import delete, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from ticket_triage.config import Settings, get_settings
from ticket_triage.db import create_db_engine, create_session_factory
from ticket_triage.models.policy_chunk import PolicyChunk
from ticket_triage.repositories.policy_repo import PolicyChunkRecord, PolicyRepository

_INTEGRATION_DOC = "_integration_test_policy"


def _unit_vector(dimensions: int, index: int) -> list[float]:
    values = [0.0] * dimensions
    values[index] = 1.0
    return values


def _normalized(values: list[float]) -> list[float]:
    norm = math.sqrt(sum(value * value for value in values))
    if norm == 0:
        return values
    return [value / norm for value in values]


@pytest.fixture
async def policy_repo_integration() -> PolicyRepository:
    settings = get_settings()
    engine = create_db_engine(settings)
    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
    except OSError as exc:
        await engine.dispose()
        pytest.skip(f"Postgres not reachable: {exc}")
    except Exception as exc:
        await engine.dispose()
        pytest.skip(f"Postgres not ready: {exc}")

    session_factory: async_sessionmaker[AsyncSession] = create_session_factory(engine)
    try:
        async with session_factory() as session:
            await session.execute(text("SELECT 1 FROM policy_chunks LIMIT 1"))
    except Exception as exc:
        await engine.dispose()
        pytest.skip(f"policy_chunks missing (run migration 001): {exc}")

    repo = PolicyRepository(session_factory, settings.embedding_dimensions)
    yield repo
    async with session_factory() as session, session.begin():
        await session.execute(
            delete(PolicyChunk).where(PolicyChunk.document_title == _INTEGRATION_DOC)
        )
    await engine.dispose()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_similarity_search_ranks_nearest_chunk(
    policy_repo_integration: PolicyRepository,
) -> None:
    settings: Settings = get_settings()
    dimensions = settings.embedding_dimensions
    query = _normalized(_unit_vector(dimensions, 0))
    near = query
    far = _normalized(_unit_vector(dimensions, 1))

    chunks = [
        PolicyChunkRecord(
            chunk_id=f"{_INTEGRATION_DOC}:far",
            document_title=_INTEGRATION_DOC,
            content="Shipping and hardware delivery windows.",
            embedding=far,
        ),
        PolicyChunkRecord(
            chunk_id=f"{_INTEGRATION_DOC}:near",
            document_title=_INTEGRATION_DOC,
            content="Duplicate invoice charges refunded within 3 business days.",
            embedding=near,
        ),
    ]
    await policy_repo_integration.upsert_chunks(_INTEGRATION_DOC, chunks)

    matches = await policy_repo_integration.similarity_search(
        query,
        top_k=2,
        similarity_threshold=0.5,
    )

    assert matches
    assert matches[0].chunk_id == f"{_INTEGRATION_DOC}:near"
    assert matches[0].similarity_score is not None
    assert matches[0].similarity_score >= 0.99