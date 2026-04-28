"""Pydantic schemas for the news MCP server."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator


LanguageCode = Literal["ar", "de", "en", "es", "fr", "he", "it", "nl", "no", "pt", "ru", "sv", "ud", "zh"]
SortBy = Literal["relevancy", "popularity", "publishedAt"]
SearchIn = Literal["title", "description", "content"]
Category = Literal["business", "entertainment", "general", "health", "science", "sports", "technology"]


class ToolResponse(BaseModel):
    """Common JSON response wrapper returned by tool executions.

    Attributes:
        success: Indicates whether the tool completed successfully.
        data: Tool-specific payload. Empty when success is False.
        error: Human-readable error string, or None on success.
    """

    success: bool
    data: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None


class ExecuteRequest(BaseModel):
    """Request body for POST /execute.

    Attributes:
        tool: Exact tool name to execute.
        params: Arbitrary parameter mapping forwarded to the tool.
    """

    tool: str
    params: dict[str, Any] = Field(default_factory=dict)


class SearchNewsParams(BaseModel):
    """Parameters for search_news.

    Attributes:
        q: Search query up to 500 characters. Supports NewsAPI operators.
        search_in: Optional field restriction using title, description,
            content, or a comma-separated combination of those values.
        from_date: Optional ISO 8601 lower bound.
        to_date: Optional ISO 8601 upper bound.
        language: Two-letter ISO-639-1 language code.
        sort_by: Sort mode for the results.
        domains: Optional comma-separated domain allow list.
        exclude_domains: Optional comma-separated domain block list.
        page_size: Result count per page, max 100.
        page: One-based result page number.
    """

    q: str = Field(min_length=1, max_length=500)
    search_in: str | None = None
    from_date: str | None = None
    to_date: str | None = None
    language: LanguageCode = "en"
    sort_by: SortBy = "publishedAt"
    domains: str | None = None
    exclude_domains: str | None = None
    page_size: int = Field(default=10, ge=1, le=100)
    page: int = Field(default=1, ge=1)

    @field_validator("search_in")
    @classmethod
    def validate_search_in(cls, value: str | None) -> str | None:
        """Validate the search_in field combination.

        Args:
            value: Optional comma-separated field list.

        Returns:
            The original value when valid.

        Raises:
            ValueError: If any field is outside title, description, content.
        """

        if value is None:
            return value
        allowed = {"title", "description", "content"}
        parts = {part.strip() for part in value.split(",") if part.strip()}
        if not parts or not parts.issubset(allowed):
            raise ValueError(
                "search_in must be title, description, content, or a comma-separated combination of those values."
            )
        return ",".join(parts)


class TopHeadlinesParams(BaseModel):
    """Parameters for get_top_headlines.

    Attributes:
        country: Two-letter ISO 3166-1 country code. Cannot be combined with
            sources.
        category: Optional category. Cannot be combined with sources.
        q: Optional keyword filter.
        sources: Optional comma-separated source ids. Cannot be combined with
            country or category.
        page_size: Result count per page, max 100.
        page: One-based result page number.
    """

    country: str | None = None
    category: Category | None = None
    q: str | None = None
    sources: str | None = None
    page_size: int = Field(default=10, ge=1, le=100)
    page: int = Field(default=1, ge=1)

    @model_validator(mode="after")
    def validate_exclusive_params(self) -> "TopHeadlinesParams":
        """Enforce the NewsAPI mutual exclusivity rule for sources.

        Returns:
            The validated model instance.

        Raises:
            ValueError: If sources is combined with country or category.
        """

        if self.sources and (self.country or self.category):
            raise ValueError(
                "sources cannot be combined with country or category parameters"
            )
        return self


class NewsSourcesParams(BaseModel):
    """Parameters for get_news_sources.

    Attributes:
        category: Optional source category filter.
        language: Optional 2-letter ISO-639-1 language code.
        country: Optional 2-letter ISO 3166-1 country code.
    """

    category: Category | None = None
    language: LanguageCode | None = None
    country: str | None = None
