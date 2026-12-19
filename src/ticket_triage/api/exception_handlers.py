from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from ticket_triage.clients.gemini_embedding_client import GeminiEmbeddingError
from ticket_triage.clients.gemini_llm_client import GeminiLlmError


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(GeminiEmbeddingError)
    async def gemini_embedding_error_handler(
        _request: Request,
        exc: GeminiEmbeddingError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=503,
            content={"detail": str(exc)},
        )

    @app.exception_handler(GeminiLlmError)
    async def gemini_llm_error_handler(
        _request: Request,
        exc: GeminiLlmError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=503,
            content={"detail": str(exc)},
        )