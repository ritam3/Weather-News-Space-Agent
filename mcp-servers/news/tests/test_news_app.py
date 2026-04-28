"""HTTP tests for the news MCP FastAPI app."""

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

from app import server as news_server  # noqa: E402


class FakeNewsClient:
    """Fake NewsAPI client for app endpoint tests."""

    async def request(self, path, params):  # noqa: ANN001, ARG002
        if path == "/top-headlines":
            return {
                "totalResults": 1,
                "articles": [
                    {
                        "title": "Top story",
                        "description": "Latest update",
                        "url": "https://example.com/story",
                        "urlToImage": None,
                        "source": {"id": "bbc-news", "name": "BBC News"},
                        "author": "Reporter",
                        "publishedAt": "2026-04-26T10:00:00Z",
                        "content": "Content",
                    }
                ],
            }
        return {"sources": []}


def create_test_client() -> TestClient:
    """Create a news test client with the upstream client mocked."""

    news_server.NewsApiClient = FakeNewsClient  # type: ignore[assignment]
    return TestClient(news_server.create_app())


def test_news_health() -> None:
    client = create_test_client()
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "news-mcp"}


def test_news_tools() -> None:
    client = create_test_client()
    response = client.get("/tools")
    names = {tool["name"] for tool in response.json()["tools"]}
    assert response.status_code == 200
    assert {"search_news", "get_top_headlines", "get_news_sources"} <= names


def test_news_execute() -> None:
    client = create_test_client()
    response = client.post("/execute", json={"tool": "get_top_headlines", "params": {}})
    payload = response.json()
    assert response.status_code == 200
    assert payload["success"] is True
    assert payload["data"]["articles"][0]["title"] == "Top story"
