"""HTTP client for NewsAPI v2 endpoints used by the news MCP server."""

from __future__ import annotations

import os
from typing import Any

import httpx
from dotenv import load_dotenv


load_dotenv()


class NewsApiError(Exception):
    """Exception raised for handled NewsAPI failures.

    Attributes:
        message: Human-readable description of the failure.
        status_code: HTTP status code returned by the upstream API when known.
    """

    def __init__(self, message: str, status_code: int = 500) -> None:
        """Initialize a NewsAPI error.

        Args:
            message: Human-readable description of the failure.
            status_code: Upstream HTTP status code or an internal fallback code.
        """

        super().__init__(message)
        self.message = message
        self.status_code = status_code


class NewsApiClient:
    """Thin HTTP client for NewsAPI v2 requests.

    Attributes:
        api_key: API key loaded from NEWSAPI_KEY.
        base_url: Base URL for NewsAPI requests.
    """

    def __init__(self) -> None:
        """Load client configuration from environment variables.

        Raises:
            NewsApiError: If NEWSAPI_KEY is not configured.
        """

        self.api_key = os.getenv("NEWSAPI_KEY")
        self.base_url = os.getenv("NEWSAPI_BASE_URL", "https://newsapi.org/v2")
        if not self.api_key:
            raise NewsApiError(
                "Missing NEWSAPI_KEY environment variable.",
                status_code=500,
            )

    async def request(self, path: str, params: dict[str, Any]) -> dict[str, Any]:
        """Send a GET request to a NewsAPI endpoint.

        Args:
            path: Endpoint path beginning with a slash.
            params: Query parameters for the request.

        Returns:
            Parsed JSON payload from NewsAPI.

        Raises:
            NewsApiError: If NewsAPI returns an error or the request fails.
        """

        headers = {"X-Api-Key": self.api_key}
        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                response = await client.get(
                    f"{self.base_url}{path}",
                    params=params,
                    headers=headers,
                )
        except httpx.RequestError as exc:
            raise NewsApiError(
                f"Failed to reach NewsAPI: {exc}",
                status_code=502,
            ) from exc

        if response.status_code >= 400:
            raise self._map_error(response)

        payload = response.json()
        if payload.get("status") == "error":
            raise NewsApiError(
                payload.get("message", "NewsAPI returned an error."),
                status_code=response.status_code or 400,
            )
        return payload

    def _map_error(self, response: httpx.Response) -> NewsApiError:
        """Translate upstream HTTP failures into clear tool errors.

        Args:
            response: HTTP response returned by NewsAPI.

        Returns:
            NewsApiError with a clear message and status code.
        """

        try:
            payload = response.json()
        except ValueError:
            payload = {"message": response.text}

        details = str(payload.get("message") or payload.get("code") or "").strip()
        status_code = response.status_code
        if status_code == 400:
            message = "Bad request sent to NewsAPI. Check parameters."
        elif status_code == 401:
            message = "NewsAPI rejected the API key."
        elif status_code == 404:
            message = "Requested NewsAPI resource was not found."
        elif status_code == 429:
            message = "NewsAPI rate limit exceeded."
        elif 500 <= status_code <= 599:
            message = "NewsAPI server error."
        else:
            message = f"Unexpected NewsAPI error ({status_code})."

        if details:
            message = f"{message} Details: {details}"
        return NewsApiError(message, status_code=status_code)
