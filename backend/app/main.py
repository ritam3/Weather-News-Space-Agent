"""FastAPI entrypoint for the CrewAI backend service."""

from __future__ import annotations

import asyncio
import logging
import os
from datetime import datetime, timezone
from typing import Any, AsyncIterator

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from starlette.responses import StreamingResponse

from app.crew.crew import run_crew


load_dotenv()


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("backend")


class ChatRequest(BaseModel):
    """Request body for the chat endpoint.

    Attributes:
        message: Latest user message to send through the crew.
        history: Prior conversation turns. Preserved for frontend compatibility
            even though the current crew entrypoint only consumes message.
    """

    message: str = Field(min_length=1)
    history: list[Any] = Field(default_factory=list)


def _build_cors_origins() -> list[str]:
    """Build the allow-list of frontend origins for CORS.

    Returns:
        List of allowed origins including localhost:3000 and the optional
        VITE_FRONTEND_URL environment variable.
    """

    origins = {"http://localhost:3000"}
    frontend_url = os.getenv("VITE_FRONTEND_URL")
    if frontend_url:
        origins.add(frontend_url.rstrip("/"))
    return sorted(origins)


def _truncate_query(query: str, limit: int = 120) -> str:
    """Truncate a query for concise structured request logging.

    Args:
        query: Original user query.
        limit: Maximum number of characters to retain before truncation.

    Returns:
        Truncated query string with an ellipsis when the limit is exceeded.
    """

    collapsed = " ".join(query.split())
    if len(collapsed) <= limit:
        return collapsed
    return f"{collapsed[:limit].rstrip()}..."


async def _stream_crew_response(message: str) -> AsyncIterator[str]:
    """Stream the crew output in small chunks suitable for a chat UI.

    Args:
        message: User message to send to the crew.

    Yields:
        Incremental text chunks from the crew response.
    """

    result = await asyncio.to_thread(run_crew, message)
    text = str(result)
    words = text.split()

    if not words:
        yield ""
        return

    for index, word in enumerate(words):
        suffix = " " if index < len(words) - 1 else ""
        yield f"{word}{suffix}"
        await asyncio.sleep(0)


app = FastAPI(title="Agentic Web App Backend", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=_build_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.post("/chat")
async def chat(request: ChatRequest) -> StreamingResponse:
    """Run the hierarchical crew for a chat message and stream the response.

    Args:
        request: Chat request containing the latest user message and history.

    Returns:
        StreamingResponse that emits the generated reply as text chunks.
    """

    timestamp = datetime.now(timezone.utc).isoformat()
    logger.info(
        "chat_request timestamp=%s query=%s",
        timestamp,
        _truncate_query(request.message),
    )

    return StreamingResponse(
        _stream_crew_response(request.message),
        media_type="text/plain; charset=utf-8",
    )


@app.get("/health")
async def health() -> dict[str, str]:
    """Return a lightweight backend health response.

    Returns:
        Dictionary with backend service health metadata.
    """

    return {"status": "ok", "service": "backend"}


def main() -> None:
    """Run the backend FastAPI server on the configured host and port.

    Environment:
        BACKEND_HOST: Interface to bind. Defaults to 0.0.0.0.
        BACKEND_PORT: Port to bind. Defaults to 8000.
    """

    host = os.getenv("BACKEND_HOST", "0.0.0.0")
    port = int(os.getenv("BACKEND_PORT", "8000"))
    uvicorn.run("app.main:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    main()
