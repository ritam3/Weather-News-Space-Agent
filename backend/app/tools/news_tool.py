"""CrewAI BaseTool wrappers for the news MCP server."""

from __future__ import annotations

import json
import os
from typing import Any, Literal, Optional

import httpx
from crewai.tools import BaseTool
from dotenv import load_dotenv
from pydantic import BaseModel, Field, ConfigDict


load_dotenv()


AllowedNewsLanguage = Literal[
    "ar", "de", "en", "es", "fr", "he", "it", "nl", "no", "pt", "ru", "sv", "ud", "zh"
]
AllowedNewsSort = Literal["relevancy", "popularity", "publishedAt"]
AllowedNewsCategory = Literal[
    "business", "entertainment", "general", "health", "science", "sports", "technology"
]


class SearchNewsToolInput(BaseModel):
    q: str = Field(
        description="News search query supporting AND, OR, NOT, quotes, +required terms, and -excluded terms.",
    )
    search_in: Optional[str] = Field(
        default=None,
        description="Optional comma-separated fields to search in: title, description, content. Omit if not needed.",
    )
    from_date: Optional[str] = Field(
        default=None,
        description="Optional ISO 8601 start date or datetime. Omit if not needed.",
    )
    to_date: Optional[str] = Field(
        default=None,
        description="Optional ISO 8601 end date or datetime. Omit if not needed.",
    )
    language: AllowedNewsLanguage | None = Field(
        default=None,
        description="Language code such as en, fr, es, de, or zh. Omit to use default en.",
    )
    sort_by: AllowedNewsSort | None = Field(
        default=None,
        description="Sort mode: relevancy, popularity, or publishedAt. Omit to use default publishedAt.",
    )
    domains: Optional[str] = Field(
        default=None,
        description="Optional comma-separated domains to include. Omit if not needed.",
    )
    exclude_domains: Optional[str] = Field(
        default=None,
        description="Optional comma-separated domains to exclude. Omit if not needed.",
    )
    page_size: Optional[int] = Field(
        default=3,
        description="Do not go beyond 3. Omit to use default 3.",
    )
    page: Optional[int] = Field(
        default=None,
        description="One-based page number. Omit to use default 1.",
    )

    model_config = ConfigDict(json_schema_extra={"required": ["q"]})


class TopHeadlinesToolInput(BaseModel):
    country: Optional[str] = Field(
        default=None,
        description="Two-letter country code such as us, gb, or ca. Do not combine with sources. Omit to use default us.",
    )
    category: AllowedNewsCategory | None = Field(
        default=None,
        description="Optional category. Do not combine with sources. Omit if not needed.",
    )
    q: Optional[str] = Field(default=None, description="Optional keyword filter. Omit if not needed.")
    sources: Optional[str] = Field(
        default=None,
        description="Comma-separated source ids such as bbc-news or cnn. Do not combine with country or category. Omit if not needed.",
    )
    page_size: Optional[int] = Field(
        default=3,
        description="Do not go beyond 3. Omit to use default 3.",
    )
    page: Optional[int] = Field(
        default=None,
        description="One-based page number. Omit to use default 1.",
    )

    model_config = ConfigDict(json_schema_extra={"required": []})


class NewsSourcesToolInput(BaseModel):
    category: AllowedNewsCategory | None = Field(
        default=None,
        description="Optional source category filter. Omit if not needed.",
    )
    language: AllowedNewsLanguage | None = Field(
        default=None,
        description="Optional source language filter. Omit if not needed.",
    )
    country: Optional[str] = Field(
        default=None,
        description="Optional two-letter country code filter. Omit if not needed.",
    )

    model_config = ConfigDict(json_schema_extra={"required": []})


def _normalize_csv(value: str | None) -> str | None:
    if value is None:
        return None
    parts = [part.strip() for part in value.split(",") if part.strip()]
    return ",".join(parts) if parts else None


def _normalize_isoish(value: str | None) -> str | None:
    if value is None:
        return None
    return value.strip()


class NewsMCPBaseTool(BaseTool):
    """Shared BaseTool implementation for news MCP operations."""

    mcp_tool_name: str = ""

    def _execute(self, params: dict[str, Any]) -> str:
        base_url = os.getenv("NEWS_MCP_URL")
        if not base_url:
            return json.dumps(
                {"success": False, "data": {}, "error": "NEWS_MCP_URL is not configured."}
            )

        try:
            with httpx.Client(timeout=20.0) as client:
                response = client.post(
                    f"{base_url.rstrip('/')}/execute",
                    json={"tool": self.mcp_tool_name, "params": params},
                )
                response.raise_for_status()
                return json.dumps(response.json())
        except httpx.TimeoutException:
            return json.dumps(
                {
                    "success": False,
                    "data": {},
                    "error": f"Timed out while calling news MCP tool '{self.mcp_tool_name}'.",
                }
            )
        except httpx.ConnectError:
            return json.dumps(
                {
                    "success": False,
                    "data": {},
                    "error": "Could not connect to the news MCP server.",
                }
            )
        except httpx.HTTPStatusError as exc:
            return json.dumps(
                {
                    "success": False,
                    "data": {},
                    "error": f"News MCP server returned HTTP {exc.response.status_code}.",
                }
            )
        except httpx.RequestError as exc:
            return json.dumps(
                {
                    "success": False,
                    "data": {},
                    "error": f"News MCP request failed: {exc}",
                }
            )


def _compact_params(params: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in params.items() if value is not None}


class SearchNewsTool(NewsMCPBaseTool):
    name: str = "search_news"
    description: str = (
        "Use this to search news articles by keyword, exact phrase, boolean "
        "operators, date range, language, domains, and sort order."
    )
    args_schema: type[BaseModel] = SearchNewsToolInput
    mcp_tool_name: str = "search_news"

    def _run(
        self,
        q: str,
        search_in: str | None = None,
        from_date: str | None = None,
        to_date: str | None = None,
        language: str | None = None,
        sort_by: str | None = None,
        domains: str | None = None,
        exclude_domains: str | None = None,
        page_size: int | None = None,
        page: int | None = None,
    ) -> str:
        return self._execute(
            _compact_params(
                {
                    "q": q.strip(),
                    "search_in": _normalize_csv(search_in),
                    "from_date": _normalize_isoish(from_date),
                    "to_date": _normalize_isoish(to_date),
                    "language": language if language is not None else "en",
                    "sort_by": sort_by if sort_by is not None else "publishedAt",
                    "domains": _normalize_csv(domains),
                    "exclude_domains": _normalize_csv(exclude_domains),
                    "page_size": page_size if page_size is not None else 3,
                    "page": page if page is not None else 1,
                }
            )
        )


class TopHeadlinesTool(NewsMCPBaseTool):
    name: str = "get_top_headlines"
    description: str = (
        "Use this for live top headlines and breaking news. Use either "
        "country and category, or sources, but not both together."
        "Use page_size as 3"
    )
    args_schema: type[BaseModel] = TopHeadlinesToolInput
    mcp_tool_name: str = "get_top_headlines"

    def _run(
        self,
        country: str | None = None,
        category: str | None = None,
        q: str | None = None,
        sources: str | None = None,
        page_size: int | None = None,
        page: int | None = None,
    ) -> str:
        return self._execute(
            _compact_params(
                {
                    "country": country.strip().lower() if country else ("us" if not sources else None),
                    "category": category,
                    "q": q.strip() if q else None,
                    "sources": _normalize_csv(sources),
                    "page_size": page_size if page_size is not None else 3,
                    "page": page if page is not None else 1,
                }
            )
        )


class NewsSourcesTool(NewsMCPBaseTool):
    name: str = "get_news_sources"
    description: str = (
        "Use this to discover valid publishers and source ids before using "
        "source-based filtering in other news tools."
    )
    args_schema: type[BaseModel] = NewsSourcesToolInput
    mcp_tool_name: str = "get_news_sources"

    def _run(
        self,
        category: str | None = None,
        language: str | None = None,
        country: str | None = None,
    ) -> str:
        return self._execute(
            _compact_params(
                {
                    "category": category,
                    "language": language,
                    "country": country.strip().lower() if country else None,
                }
            )
        )
