from dataclasses import dataclass

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from ticket_triage.models.policy_chunk import POLICY_CHUNK_VECTOR_DIM, PolicyChunk
from ticket_triage.schemas.triage import PolicyCitation


@dataclass(frozen=True, slots=True)
class PolicyChunkRecord:
    chunk_id: str
    document_title: str
    content: str
    embedding: list[float] | None = None


class PolicyRepository:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        embedding_dimensions: int = POLICY_CHUNK_VECTOR_DIM,
    ) -> None:
        self._session_factory = session_factory
        self._embedding_dimensions = embedding_dimensions

    # Replace-by-document (delete + insert), not ON CONFLICT (chunk_id).
    # Fine for small policy markdown docs; switch to per-chunk upsert + delete
    # stale chunk_ids when ingest is frequent or chunk counts are large (embeddings
    # make HNSW churn costly on full replace).
    async def upsert_chunks(self, document_title: str, chunks: list[PolicyChunkRecord]) -> int:
        async with self._session_factory() as session, session.begin():
            await session.execute(
                delete(PolicyChunk).where(PolicyChunk.document_title == document_title)
            )
            for chunk in chunks:
                session.add(
                    PolicyChunk(
                        chunk_id=chunk.chunk_id,
                        document_title=chunk.document_title,
                        content=chunk.content,
                        embedding=chunk.embedding,
                    )
                )
        return len(chunks)

    async def similarity_search(
        self,
        query_embedding: list[float],
        *,
        top_k: int,
        similarity_threshold: float,
    ) -> list[PolicyCitation]:
        if len(query_embedding) != self._embedding_dimensions:
            return []

        distance = PolicyChunk.embedding.cosine_distance(query_embedding)
        max_distance = 1.0 - similarity_threshold

        stmt = (
            select(
                PolicyChunk.chunk_id,
                PolicyChunk.document_title,
                PolicyChunk.content,
                (1.0 - distance).label("similarity"),
            )
            .where(PolicyChunk.embedding.is_not(None))
            .where(distance <= max_distance)
            .order_by(distance)
            .limit(top_k)
        )

        async with self._session_factory() as session:
            rows = (await session.execute(stmt)).all()

        return [
            PolicyCitation(
                chunk_id=chunk_id,
                document_title=document_title,
                excerpt=content,
                similarity_score=float(similarity),
            )
            for chunk_id, document_title, content, similarity in rows
        ]

    async def get_chunks_by_ids(self, chunk_ids: list[str]) -> list[PolicyCitation]:
        if not chunk_ids:
            return []

        stmt = select(PolicyChunk).where(PolicyChunk.chunk_id.in_(chunk_ids))

        async with self._session_factory() as session:
            chunks = (await session.scalars(stmt)).all()

        return [
            PolicyCitation(
                chunk_id=chunk.chunk_id,
                document_title=chunk.document_title,
                excerpt=chunk.content,
                similarity_score=None,
            )
            for chunk in chunks
        ]
