"""FastAPI server and tool implementations for the news MCP service."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, FastAPI
from pydantic import ValidationError

from .client import NewsApiClient, NewsApiError
from .schemas import (
    ExecuteRequest,
    NewsSourcesParams,
    SearchNewsParams,
    ToolResponse,
    TopHeadlinesParams,
)


router = APIRouter()


class NewsToolService:
    """Service layer implementing the three required news tools."""

    def __init__(self, client: NewsApiClient) -> None:
        """Create a news tool service.

        Args:
            client: Configured NewsAPI client used for upstream calls.
        """

        self.client = client

    async def search_news(
        self,
        q: str,
        search_in: str | None = None,
        from_date: str | None = None,
        to_date: str | None = None,
        language: str = "en",
        sort_by: str = "publishedAt",
        domains: str | None = None,
        exclude_domains: str | None = None,
        page_size: int = 10,
        page: int = 1,
    ) -> ToolResponse:
        """Search NewsAPI's /everything endpoint.

        Args:
            q: Search query up to 500 characters, supporting NewsAPI operators.
            search_in: Optional comma-separated field restriction.
            from_date: Optional ISO 8601 lower bound.
            to_date: Optional ISO 8601 upper bound.
            language: Two-letter ISO-639-1 language code.
            sort_by: Sort mode: relevancy, popularity, or publishedAt.
            domains: Optional comma-separated domain allow list.
            exclude_domains: Optional comma-separated domain block list.
            page_size: Number of articles per page, max 100.
            page: One-based result page number.

        Returns:
            ToolResponse: On success, data contains normalized articles and
            pagination metadata. On failure, success is False and error
            contains a clear message.
        """

        try:
            validate_iso8601(from_date, "from_date")
            validate_iso8601(to_date, "to_date")
            payload = await self.client.request(
                "/everything",
                compact_params(
                    {
                        "q": q,
                        "searchIn": search_in,
                        "from": from_date,
                        "to": to_date,
                        "language": language,
                        "sortBy": sort_by,
                        "domains": domains,
                        "excludeDomains": exclude_domains,
                        "pageSize": page_size,
                        "page": page,
                    }
                ),
            )
            return ToolResponse(
                success=True,
                data={
                    "total_results": payload.get("totalResults", 0),
                    "page": page,
                    "page_size": page_size,
                    "articles": normalize_articles(payload.get("articles", [])),
                },
                error=None,
            )
        except NewsApiError as exc:
            return ToolResponse(success=False, data={}, error=exc.message)

    async def get_top_headlines(
        self,
        country: str | None = "us",
        category: str | None = None,
        q: str | None = None,
        sources: str | None = None,
        page_size: int = 10,
        page: int = 1,
    ) -> ToolResponse:
        """Fetch breaking headlines from NewsAPI's /top-headlines endpoint.

        Args:
            country: Two-letter ISO 3166-1 country code. Cannot be combined
                with sources.
            category: Optional category. Cannot be combined with sources.
            q: Optional keyword filter.
            sources: Optional comma-separated source ids. Cannot be combined
                with country or category.
            page_size: Number of articles per page, max 100.
            page: One-based result page number.

        Returns:
            ToolResponse: On success, data contains normalized headline
            articles and pagination metadata. On failure, success is False and
            error contains a clear message.
        """

        if sources and (country or category):
            return ToolResponse(
                success=False,
                data={},
                error="sources cannot be combined with country or category parameters",
            )

        if not sources and country is None:
            country = "us"

        try:
            payload = await self.client.request(
                "/top-headlines",
                compact_params(
                    {
                        "country": country,
                        "category": category,
                        "q": q,
                        "sources": sources,
                        "pageSize": page_size,
                        "page": page,
                    }
                ),
            )
            return ToolResponse(
                success=True,
                data={
                    "total_results": payload.get("totalResults", 0),
                    "page": page,
                    "page_size": page_size,
                    "articles": normalize_articles(payload.get("articles", [])),
                },
                error=None,
            )
        except NewsApiError as exc:
            return ToolResponse(success=False, data={}, error=exc.message)

    async def get_news_sources(
        self,
        category: str | None = None,
        language: str | None = None,
        country: str | None = None,
    ) -> ToolResponse:
        """List available publishers from NewsAPI's sources endpoint.

        Args:
            category: Optional source category filter.
            language: Optional two-letter ISO-639-1 language code.
            country: Optional two-letter ISO 3166-1 country code.

        Returns:
            ToolResponse: On success, data contains normalized source metadata.
            On failure, success is False and error contains a clear message.
        """

        try:
            payload = await self.client.request(
                "/top-headlines/sources",
                compact_params(
                    {
                        "category": category,
                        "language": language,
                        "country": country,
                    }
                ),
            )
            return ToolResponse(
                success=True,
                data={"sources": normalize_sources(payload.get("sources", []))},
                error=None,
            )
        except NewsApiError as exc:
            return ToolResponse(success=False, data={}, error=exc.message)


def normalize_articles(articles: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Project NewsAPI article objects into the required response shape.

    Args:
        articles: Raw NewsAPI article list.

    Returns:
        List of dictionaries containing title, description, url, urlToImage,
        source, author, publishedAt, and content truncated to 200 characters.
    """

    normalized: list[dict[str, Any]] = []
    for article in articles:
        content = article.get("content")
        if isinstance(content, str) and len(content) > 200:
            content = f"{content[:200].rstrip()}..."

        normalized.append(
            {
                "title": article.get("title"),
                "description": article.get("description"),
                "url": article.get("url"),
                "urlToImage": article.get("urlToImage"),
                "source": {
                    "id": (article.get("source") or {}).get("id"),
                    "name": (article.get("source") or {}).get("name"),
                },
                "author": article.get("author"),
                "publishedAt": article.get("publishedAt"),
                "content": content,
            }
        )
    return normalized


def normalize_sources(sources: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Project NewsAPI source objects into the required response shape.

    Args:
        sources: Raw NewsAPI source list.

    Returns:
        List of dictionaries containing id, name, description, url, category,
        language, and country.
    """

    return [
        {
            "id": source.get("id"),
            "name": source.get("name"),
            "description": source.get("description"),
            "url": source.get("url"),
            "category": source.get("category"),
            "language": source.get("language"),
            "country": source.get("country"),
        }
        for source in sources
    ]


def compact_params(params: dict[str, Any]) -> dict[str, Any]:
    """Remove None values from a query parameter mapping.

    Args:
        params: Raw parameter dictionary.

    Returns:
        Dictionary containing only keys whose values are not None.
    """

    return {key: value for key, value in params.items() if value is not None}


def validate_iso8601(value: str | None, field_name: str) -> None:
    """Validate ISO 8601 date or datetime strings accepted by NewsAPI.

    Args:
        value: Optional string in YYYY-MM-DD or YYYY-MM-DDTHH:MM:SS format.
        field_name: Field name used in error messages.

    Raises:
        NewsApiError: If the provided value is not a valid ISO 8601 string.
    """

    if value is None:
        return

    candidates = (value, value.replace("Z", "+00:00"))
    for candidate in candidates:
        try:
            if "T" in candidate:
                datetime.fromisoformat(candidate)
            else:
                datetime.fromisoformat(f"{candidate}T00:00:00")
            return
        except ValueError:
            continue

    raise NewsApiError(
        f"{field_name} must be ISO 8601 format like YYYY-MM-DD or YYYY-MM-DDTHH:MM:SS.",
        status_code=400,
    )


def get_tool_metadata() -> list[dict[str, Any]]:
    """Return tool definitions advertised by GET /tools.

    Returns:
        List of dictionaries containing each tool's name, description, and
        accepted parameters.
    """

    return [
        {
            "name": "search_news",
            "description": "Search NewsAPI's everything endpoint with keyword operators, field restrictions, date filters, domains, and paging.",
            "parameters": {
                "q": {"type": "string", "required": True, "max_length": 500},
                "search_in": {"type": "string", "required": False},
                "from_date": {"type": "string", "required": False},
                "to_date": {"type": "string", "required": False},
                "language": {"type": "string", "required": False, "default": "en"},
                "sort_by": {
                    "type": "string",
                    "required": False,
                    "enum": ["relevancy", "popularity", "publishedAt"],
                    "default": "publishedAt",
                },
                "domains": {"type": "string", "required": False},
                "exclude_domains": {"type": "string", "required": False},
                "page_size": {"type": "integer", "required": False, "default": 10, "max": 100},
                "page": {"type": "integer", "required": False, "default": 1},
            },
        },
        {
            "name": "get_top_headlines",
            "description": "Return breaking headlines. sources cannot be combined with country or category.",
            "parameters": {
                "country": {"type": "string", "required": False, "default": "us"},
                "category": {"type": "string", "required": False},
                "q": {"type": "string", "required": False},
                "sources": {"type": "string", "required": False},
                "page_size": {"type": "integer", "required": False, "default": 10, "max": 100},
                "page": {"type": "integer", "required": False, "default": 1},
            },
        },
        {
            "name": "get_news_sources",
            "description": "List available publishers and source ids for use in other news tools.",
            "parameters": {
                "category": {"type": "string", "required": False},
                "language": {"type": "string", "required": False},
                "country": {"type": "string", "required": False},
            },
        },
    ]


def create_app() -> FastAPI:
    """Create and configure the FastAPI application.

    Returns:
        FastAPI application exposing /tools, /execute, and /health endpoints.
    """

    client = NewsApiClient()
    tool_service = NewsToolService(client)
    app = FastAPI(title="News MCP Server", version="1.0.0")

    @router.get("/tools")
    async def list_tools() -> dict[str, Any]:
        """List all available MCP tools and their parameters.

        Returns:
            Dictionary containing the list of tool metadata objects.
        """

        return {"tools": get_tool_metadata()}

    @router.post("/execute", response_model=ToolResponse)
    async def execute_tool(request: ExecuteRequest) -> ToolResponse:
        """Execute a named tool with structured parameters.

        Args:
            request: Request body containing the tool name and parameters.

        Returns:
            ToolResponse with either the tool payload or a clear error.
        """

        try:
            if request.tool == "search_news":
                params = SearchNewsParams(**request.params)
                return await tool_service.search_news(**params.model_dump())
            if request.tool == "get_top_headlines":
                params = TopHeadlinesParams(**request.params)
                return await tool_service.get_top_headlines(**params.model_dump(exclude_none=True))
            if request.tool == "get_news_sources":
                params = NewsSourcesParams(**request.params)
                return await tool_service.get_news_sources(**params.model_dump())

            return ToolResponse(
                success=False,
                data={},
                error=f"Unknown tool: {request.tool}",
            )
        except ValidationError as exc:
            if request.tool == "get_top_headlines":
                errors = exc.errors()
                for error in errors:
                    if "sources cannot be combined with country or category parameters" in str(error.get("msg")):
                        return ToolResponse(
                            success=False,
                            data={},
                            error="sources cannot be combined with country or category parameters",
                        )
            return ToolResponse(
                success=False,
                data={},
                error=f"Invalid parameters for {request.tool}: {exc.errors()}",
            )
        except NewsApiError as exc:
            return ToolResponse(success=False, data={}, error=exc.message)

    @router.get("/health")
    async def health_check() -> dict[str, str]:
        """Return a lightweight service health response.

        Returns:
            Dictionary with status and service identifier.
        """

        return {"status": "ok", "service": "news-mcp"}

    app.include_router(router)
    return app
