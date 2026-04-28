"""HTTP client for NASA public APIs used by the NASA MCP server."""

from __future__ import annotations

import os
from typing import Any

import httpx
from dotenv import load_dotenv


load_dotenv()


class NasaApiError(Exception):
    """Exception raised for handled NASA API failures.

    Attributes:
        message: Human-readable description of the failure.
        status_code: HTTP status code returned by the upstream API when known.
    """

    def __init__(self, message: str, status_code: int = 500) -> None:
        """Initialize a NASA API error.

        Args:
            message: Human-readable description of the failure.
            status_code: Upstream HTTP status code or an internal fallback code.
        """

        super().__init__(message)
        self.message = message
        self.status_code = status_code


class NasaApiClient:
    """Thin HTTP client for NASA public API requests.

    Attributes:
        api_key: API key loaded from NASA_API_KEY.
        base_url: Base URL for api.nasa.gov.
        mars_base_url: Base URL for Mars rover photo API calls.
    """

    def __init__(self) -> None:
        """Load client configuration from environment variables.

        Raises:
            NasaApiError: If NASA_API_KEY is not configured.
        """

        self.api_key = os.getenv("NASA_API_KEY")
        self.base_url = os.getenv("NASA_API_BASE_URL", "https://api.nasa.gov")
        self.mars_base_url = os.getenv(
            "NASA_MARS_API_BASE_URL",
            "https://api.nasa.gov/mars-photos",
        )
        if not self.api_key:
            raise NasaApiError(
                "Missing NASA_API_KEY environment variable.",
                status_code=500,
            )

    async def request(
        self,
        path: str,
        params: dict[str, Any],
        *,
        use_mars_base: bool = False,
    ) -> dict[str, Any]:
        """Send a GET request to a NASA endpoint.

        Args:
            path: Endpoint path beginning with a slash.
            params: Query parameters excluding the API key.
            use_mars_base: When True, use the Mars rover API base URL.

        Returns:
            Parsed JSON payload from NASA.

        Raises:
            NasaApiError: If NASA returns an error or the request fails.
        """

        base_url = self.mars_base_url if use_mars_base else self.base_url
        request_params = {**params, "api_key": self.api_key}
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(f"{base_url}{path}", params=request_params)
        except httpx.RequestError as exc:
            raise NasaApiError(
                f"Failed to reach NASA API: {exc}",
                status_code=502,
            ) from exc

        if response.status_code >= 400:
            raise self._map_error(response)

        return response.json()

    def _map_error(self, response: httpx.Response) -> NasaApiError:
        """Translate upstream HTTP failures into clear tool errors.

        Args:
            response: HTTP response returned by NASA.

        Returns:
            NasaApiError with a clear message and status code.
        """

        try:
            payload = response.json()
        except ValueError:
            payload = {"msg": response.text}

        details = ""
        if isinstance(payload, dict):
            details = str(
                payload.get("msg")
                or payload.get("error", {}).get("message")
                or payload.get("message")
                or ""
            ).strip()

        status_code = response.status_code
        if status_code == 400:
            message = "Bad request sent to NASA API. Check parameters."
        elif status_code == 401:
            message = "NASA API rejected the API key."
        elif status_code == 403:
            message = "NASA API request forbidden."
        elif status_code == 404:
            message = "Requested NASA resource was not found."
        elif status_code == 429:
            message = "NASA API rate limit exceeded."
        elif 500 <= status_code <= 599:
            message = "NASA API server error."
        else:
            message = f"Unexpected NASA API error ({status_code})."

        if details:
            message = f"{message} Details: {details}"
        return NasaApiError(message, status_code=status_code)
