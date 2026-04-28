"""HTTP tests for the NASA MCP FastAPI app."""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient


SERVICE_ROOT = Path(__file__).resolve().parents[1]
if str(SERVICE_ROOT) not in sys.path:
    sys.path.insert(0, str(SERVICE_ROOT))

for module_name in list(sys.modules):
    if module_name == "app" or module_name.startswith("app."):
        del sys.modules[module_name]

from app import server as nasa_server  # noqa: E402


class FakeNasaClient:
    """Fake NASA client for app endpoint tests."""

    api_key = "demo"
    base_url = "https://api.nasa.gov"

    async def request(self, path, params, use_mars_base=False):  # noqa: ANN001, ARG002
        if path == "/planetary/apod":
            return {
                "date": "2026-04-26",
                "title": "APOD",
                "explanation": "A nice space image",
                "url": "https://example.com/apod.jpg",
                "hdurl": "https://example.com/apod-hd.jpg",
                "media_type": "image",
                "copyright": "NASA",
            }
        return {}


def create_test_client() -> TestClient:
    """Create a NASA test client with the upstream client mocked."""

    nasa_server.NasaApiClient = FakeNasaClient  # type: ignore[assignment]
    return TestClient(nasa_server.create_app())


def test_nasa_health() -> None:
    client = create_test_client()
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "nasa-mcp"}


def test_nasa_tools() -> None:
    client = create_test_client()
    response = client.get("/tools")
    names = {tool["name"] for tool in response.json()["tools"]}
    assert response.status_code == 200
    assert "get_astronomy_picture" in names
    assert "get_earth_imagery" in names


def test_nasa_execute() -> None:
    client = create_test_client()
    response = client.post("/execute", json={"tool": "get_astronomy_picture", "params": {}})
    payload = response.json()
    assert response.status_code == 200
    assert payload["success"] is True
    assert payload["data"]["title"] == "APOD"
