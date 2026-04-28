"""Unit tests for backend MCP tool wrappers."""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

pytest.importorskip("crewai")

from app.tools.nasa_tool import AstronomyPictureTool
from app.tools.news_tool import SearchNewsTool, TopHeadlinesTool
from app.tools.weather_tool import GeocodeCityTool


class _FakeResponse:
    """Simple fake HTTP response object for wrapper tests."""

    def __init__(self, payload: dict[str, Any], status_code: int = 200) -> None:
        self._payload = payload
        self.status_code = status_code

    def raise_for_status(self) -> None:
        """Mimic successful status handling for httpx responses."""

        if self.status_code >= 400:
            request = httpx.Request("POST", "http://example.com/execute")
            response = httpx.Response(self.status_code, request=request)
            raise httpx.HTTPStatusError(
                "error",
                request=request,
                response=response,
            )

    def json(self) -> dict[str, Any]:
        """Return the configured JSON payload."""

        return self._payload


class _FakeClient:
    """Context-manager-friendly fake httpx client."""

    def __init__(self, response: _FakeResponse | None = None, error: Exception | None = None) -> None:
        self.response = response
        self.error = error
        self.requests: list[dict[str, Any]] = []

    def __enter__(self) -> "_FakeClient":
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> bool:
        return False

    def post(self, url: str, json: dict[str, Any]) -> _FakeResponse:
        """Return the configured response or raise the configured error."""

        self.requests.append({"url": url, "json": json})
        if self.error is not None:
            raise self.error
        assert self.response is not None
        return self.response


@pytest.mark.parametrize(
    ("tool", "env_var", "kwargs"),
    [
        (GeocodeCityTool(), "WEATHER_MCP_URL", {"city_name": "Paris"}),
        (SearchNewsTool(), "NEWS_MCP_URL", {"q": "Meta layoffs"}),
        (AstronomyPictureTool(), "NASA_MCP_URL", {}),
    ],
)
def test_tool_wrapper_returns_env_error_when_url_missing(
    monkeypatch: pytest.MonkeyPatch,
    tool: object,
    env_var: str,
    kwargs: dict[str, Any],
) -> None:
    """Each wrapper should fail cleanly when its MCP URL is not configured."""

    monkeypatch.delenv(env_var, raising=False)
    result = json.loads(tool._run(**kwargs))  # type: ignore[attr-defined]
    assert result["success"] is False
    assert env_var in result["error"]


@pytest.mark.parametrize(
    ("tool", "env_var", "url", "kwargs"),
    [
        (GeocodeCityTool(), "WEATHER_MCP_URL", "http://weather", {"city_name": "Paris"}),
        (SearchNewsTool(), "NEWS_MCP_URL", "http://news", {"q": "Meta layoffs"}),
        (AstronomyPictureTool(), "NASA_MCP_URL", "http://nasa", {}),
    ],
)
def test_tool_wrapper_returns_json_payload_from_mcp(
    monkeypatch: pytest.MonkeyPatch,
    tool: object,
    env_var: str,
    url: str,
    kwargs: dict[str, Any],
) -> None:
    """Each wrapper should forward the MCP JSON response as a string."""

    monkeypatch.setenv(env_var, url)
    fake_client = _FakeClient(
        response=_FakeResponse({"success": True, "data": {"ok": True}, "error": None})
    )
    monkeypatch.setattr(
        httpx,
        "Client",
        lambda timeout=20.0: fake_client,  # noqa: ARG005
    )
    result = json.loads(tool._run(**kwargs))  # type: ignore[attr-defined]
    assert result == {"success": True, "data": {"ok": True}, "error": None}


@pytest.mark.parametrize(
    ("tool", "env_var", "url", "kwargs"),
    [
        (GeocodeCityTool(), "WEATHER_MCP_URL", "http://weather", {"city_name": "Paris"}),
        (SearchNewsTool(), "NEWS_MCP_URL", "http://news", {"q": "Meta layoffs"}),
        (AstronomyPictureTool(), "NASA_MCP_URL", "http://nasa", {}),
    ],
)
def test_tool_wrapper_handles_timeout(
    monkeypatch: pytest.MonkeyPatch,
    tool: object,
    env_var: str,
    url: str,
    kwargs: dict[str, Any],
) -> None:
    """Each wrapper should return a structured timeout error."""

    monkeypatch.setenv(env_var, url)
    monkeypatch.setattr(
        httpx,
        "Client",
        lambda timeout=20.0: _FakeClient(error=httpx.TimeoutException("timed out")),  # noqa: ARG005
    )
    result = json.loads(tool._run(**kwargs))  # type: ignore[attr-defined]
    assert result["success"] is False
    assert "Timed out" in result["error"]


def test_search_news_uses_default_values_when_optional_fields_are_omitted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """search_news should send runtime defaults when optional fields are omitted."""

    monkeypatch.setenv("NEWS_MCP_URL", "http://news")
    fake_client = _FakeClient(
        response=_FakeResponse({"success": True, "data": {}, "error": None})
    )
    monkeypatch.setattr(httpx, "Client", lambda timeout=20.0: fake_client)  # noqa: ARG005

    SearchNewsTool()._run(q="Meta layoffs")

    posted = fake_client.requests[0]["json"]
    assert posted["tool"] == "search_news"
    assert posted["params"]["language"] == "en"
    assert posted["params"]["sort_by"] == "publishedAt"
    assert posted["params"]["page_size"] == 2
    assert posted["params"]["page"] == 1
    assert "search_in" not in posted["params"]
    assert "domains" not in posted["params"]
    assert "exclude_domains" not in posted["params"]


def test_top_headlines_defaults_country_only_when_sources_are_omitted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """top headlines should not inject country when using source-based queries."""

    monkeypatch.setenv("NEWS_MCP_URL", "http://news")
    fake_client = _FakeClient(
        response=_FakeResponse({"success": True, "data": {}, "error": None})
    )
    monkeypatch.setattr(httpx, "Client", lambda timeout=20.0: fake_client)  # noqa: ARG005

    tool = TopHeadlinesTool()
    tool._run(q="markets")
    first_posted = fake_client.requests[0]["json"]["params"]
    assert first_posted["country"] == "us"
    assert first_posted["page_size"] == 2
    assert first_posted["page"] == 1

    tool._run(sources="bbc-news, cnn")
    second_posted = fake_client.requests[1]["json"]["params"]
    assert "country" not in second_posted
    assert second_posted["sources"] == "bbc-news,cnn"
