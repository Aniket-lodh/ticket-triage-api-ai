from pathlib import Path

from ticket_triage.chunking.policy_chunker import chunk_policy_markdown
from ticket_triage.clients.gemini_embedding_client import GeminiEmbeddingClient
from ticket_triage.config import Settings
from ticket_triage.repositories.policy_repo import PolicyChunkRecord, PolicyRepository
from ticket_triage.schemas.triage import (
    PolicyIngestRequest,
    PolicyIngestResponse,
    PolicyIngestStatus,
)


class PolicyService:
    def __init__(
        self,
        settings: Settings,
        policy_repo: PolicyRepository,
        embedding_client: GeminiEmbeddingClient,
    ) -> None:
        self._settings = settings
        self._policy_repo = policy_repo
        self._embedding_client = embedding_client

    async def ingest(self, request: PolicyIngestRequest) -> PolicyIngestResponse:
        markdown = request.markdown
        if markdown is None and request.source_path:
            path = Path(request.source_path)
            if not path.is_file():
                path = Path.cwd() / "data" / request.source_path
            markdown = path.read_text(encoding="utf-8") if path.is_file() else None

        if not markdown or not markdown.strip():
            return PolicyIngestResponse(
                document_title=request.document_title,
                chunks_indexed=0,
                ingest_status=PolicyIngestStatus.NO_MARKDOWN,
            )

        chunks = chunk_policy_markdown(
            markdown,
            request.document_title,
            chunk_size=self._settings.policy_chunk_size,
            min_characters_per_chunk=self._settings.policy_chunk_min_chars,
            overlap_characters=self._settings.policy_chunk_overlap_chars,
            neural_model=self._settings.policy_neural_model,
        )
        if not chunks:
            return PolicyIngestResponse(
                document_title=request.document_title,
                chunks_indexed=0,
                ingest_status=PolicyIngestStatus.NO_MARKDOWN,
            )
        contents = [chunk.content for chunk in chunks]
        vectors = await self._embedding_client.embed_retrieval_documents(contents)
        embedded_chunks = [
            PolicyChunkRecord(
                chunk_id=chunk.chunk_id,
                document_title=chunk.document_title,
                content=chunk.content,
                embedding=vector,
            )
            for chunk, vector in zip(chunks, vectors, strict=True)
        ]
        count = await self._policy_repo.upsert_chunks(request.document_title, embedded_chunks)
        return PolicyIngestResponse(
            document_title=request.document_title,
            chunks_indexed=count,
            ingest_status=PolicyIngestStatus.INDEXED,
        )

