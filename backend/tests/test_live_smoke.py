"""Small smoke suite for live running services."""

from __future__ import annotations

import os

import httpx
import pytest


LIVE_TARGETS = [
    ("frontend", os.getenv("FRONTEND_URL", "http://localhost:3000"), "/"),
    ("backend", os.getenv("BACKEND_URL", "http://localhost:8000"), "/health"),
    ("weather", os.getenv("WEATHER_MCP_URL", "http://localhost:8001"), "/health"),
    ("news", os.getenv("NEWS_MCP_URL", "http://localhost:8002"), "/health"),
    ("nasa", os.getenv("NASA_MCP_URL", "http://localhost:8003"), "/health"),
]


@pytest.mark.smoke
@pytest.mark.parametrize(("service_name", "base_url", "path"), LIVE_TARGETS)
def test_live_service_responds(service_name: str, base_url: str, path: str) -> None:
    """Verify each live service responds successfully on its public endpoint."""

    response = httpx.get(f"{base_url.rstrip('/')}{path}", timeout=10.0)
    assert response.status_code == 200, service_name

