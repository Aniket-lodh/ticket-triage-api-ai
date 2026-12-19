import asyncio
import math
from enum import StrEnum

import httpx

from ticket_triage.config import Settings

_EMBED_BATCH_SIZE = 100
_RETRYABLE_STATUS = frozenset[int]({429, 500, 502, 503, 504})
_DEFAULT_VECTOR_DIM = 3072


class GeminiEmbeddingTaskType(StrEnum):
    RETRIEVAL_DOCUMENT = "RETRIEVAL_DOCUMENT"
    RETRIEVAL_QUERY = "RETRIEVAL_QUERY"


class GeminiEmbeddingError(RuntimeError):
    pass


class GeminiEmbeddingClient:
    def __init__(self, http_client: httpx.AsyncClient, settings: Settings) -> None:
        self._http = http_client
        self._settings = settings

    async def embed_retrieval_documents(self, texts: list[str]) -> list[list[float]]:
        return await self._embed_texts(texts, GeminiEmbeddingTaskType.RETRIEVAL_DOCUMENT)

    async def embed_retrieval_query(self, text: str) -> list[float]:
        vectors = await self._embed_texts([text], GeminiEmbeddingTaskType.RETRIEVAL_QUERY)
        return vectors[0]

    async def _embed_texts(
        self,
        texts: list[str],
        task_type: GeminiEmbeddingTaskType,
    ) -> list[list[float]]:
        if not texts:
            return []
        self._require_api_key()

        if len(texts) == 1:
            raw = await self._post_embed_content(texts[0], task_type)
            return [self._finalize_vector(raw)]

        all_vectors: list[list[float]] = []
        for start in range(0, len(texts), _EMBED_BATCH_SIZE):
            batch = texts[start : start + _EMBED_BATCH_SIZE]
            batch_vectors = await self._post_batch_embed_contents(batch, task_type)
            all_vectors.extend(self._finalize_vector(values) for values in batch_vectors)
        return all_vectors

    def _require_api_key(self) -> None:
        if not self._settings.gemini_api_key.strip():
            raise GeminiEmbeddingError("GEMINI_API_KEY is not set")

    def _model_path(self) -> str:
        model = self._settings.embedding_model
        if model.startswith("models/"):
            return model.removeprefix("models/")
        return model

    def _model_resource(self) -> str:
        return f"models/{self._model_path()}"

    def _embed_url(self, method: str) -> str:
        base = self._settings.gemini_api_base.rstrip("/")
        return f"{base}/models/{self._model_path()}:{method}"

    def _embed_payload(self, text: str, task_type: GeminiEmbeddingTaskType) -> dict[str, object]:
        return {
            "content": {"parts": [{"text": text}]},
            "taskType": task_type,
            "outputDimensionality": self._settings.embedding_dimensions,
        }

    def _batch_request_entry(
        self, text: str, task_type: GeminiEmbeddingTaskType
    ) -> dict[str, object]:
        return {
            "model": self._model_resource(),
            **self._embed_payload(text, task_type),
        }

    async def _post_embed_content(
        self,
        text: str,
        task_type: GeminiEmbeddingTaskType,
    ) -> list[float]:
        data = await self._request_json(
            "POST",
            self._embed_url("embedContent"),
            json=self._embed_payload(text, task_type),
        )
        return self._parse_single_embedding(data)

    async def _post_batch_embed_contents(
        self,
        texts: list[str],
        task_type: GeminiEmbeddingTaskType,
    ) -> list[list[float]]:
        data = await self._request_json(
            "POST",
            self._embed_url("batchEmbedContents"),
            json={"requests": [self._batch_request_entry(t, task_type) for t in texts]},
        )
        return self._parse_batch_embeddings(data, expected_count=len(texts))

    async def _request_json(
        self,
        method: str,
        url: str,
        *,
        json: dict[str, object],
    ) -> dict[str, object]:
        last_error: Exception | None = None
        for attempt in range(self._settings.llm_max_retries + 1):
            try:
                response = await self._http.request(
                    method,
                    url,
                    json=json,
                    headers={"x-goog-api-key": self._settings.gemini_api_key},
                )
                retriable = response.status_code in _RETRYABLE_STATUS
                if retriable and attempt < self._settings.llm_max_retries:
                    await asyncio.sleep(2**attempt)
                    continue
                if response.is_error:
                    detail = response.text[:500]
                    raise GeminiEmbeddingError(
                        f"Gemini embeddings HTTP {response.status_code}: {detail}"
                    )
                body = response.json()
                if not isinstance(body, dict):
                    raise GeminiEmbeddingError("Gemini embeddings response was not a JSON object")
                return body
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_error = exc
                if attempt < self._settings.llm_max_retries:
                    await asyncio.sleep(2**attempt)
                    continue
                raise GeminiEmbeddingError("Gemini embeddings request failed") from exc
        raise GeminiEmbeddingError("Gemini embeddings request failed") from last_error

    def _parse_single_embedding(self, data: dict[str, object]) -> list[float]:
        embedding = data.get("embedding")
        if not isinstance(embedding, dict):
            raise GeminiEmbeddingError("Gemini embedContent response missing embedding")
        return self._values_from_embedding_obj(embedding)

    def _parse_batch_embeddings(
        self,
        data: dict[str, object],
        *,
        expected_count: int,
    ) -> list[list[float]]:
        embeddings = data.get("embeddings")
        if not isinstance(embeddings, list):
            raise GeminiEmbeddingError("Gemini batchEmbedContents response missing embeddings")
        if len(embeddings) != expected_count:
            raise GeminiEmbeddingError(
                f"Gemini returned {len(embeddings)} embeddings, expected {expected_count}"
            )
        vectors: list[list[float]] = []
        for item in embeddings:
            if not isinstance(item, dict):
                raise GeminiEmbeddingError("Gemini batch embedding entry was not an object")
            vectors.append(self._values_from_embedding_obj(item))
        return vectors

    def _values_from_embedding_obj(self, embedding: dict[str, object]) -> list[float]:
        values = embedding.get("values")
        if not isinstance(values, list) or not values:
            raise GeminiEmbeddingError("Gemini embedding values missing or empty")
        vector = [float(v) for v in values]
        if len(vector) != self._settings.embedding_dimensions:
            raise GeminiEmbeddingError(
                f"Gemini embedding length {len(vector)} != "
                f"EMBEDDING_DIMENSIONS {self._settings.embedding_dimensions}"
            )
        return vector

    def _finalize_vector(self, values: list[float]) -> list[float]:
        if self._settings.embedding_dimensions >= _DEFAULT_VECTOR_DIM:
            return values
        return _l2_normalize(values)


def _l2_normalize(values: list[float]) -> list[float]:
    norm = math.sqrt(sum(x * x for x in values))
    if norm == 0:
        return values
    return [x / norm for x in values]
