"""HTTP client for OpenWeatherMap endpoints used by the weather MCP server."""

from __future__ import annotations

import os
from typing import Any

import httpx
from dotenv import load_dotenv


load_dotenv()


class OpenWeatherError(Exception):
    """Exception raised for handled OpenWeatherMap API failures.

    Attributes:
        message: Human-readable description of the failure.
        status_code: HTTP status code returned by the upstream API when known.
    """

    def __init__(self, message: str, status_code: int = 500) -> None:
        """Initialize an OpenWeather API error.

        Args:
            message: Human-readable description of the failure.
            status_code: Upstream HTTP status code or an internal fallback code.
        """

        super().__init__(message)
        self.message = message
        self.status_code = status_code


class OpenWeatherClient:
    """Thin HTTP client for OpenWeatherMap geocoding and One Call APIs.

    Attributes:
        api_key: API key loaded from OPENWEATHER_API_KEY.
        geo_base_url: Base URL for geocoding requests.
        onecall_base_url: Base URL for One Call 3.0 requests.
    """

    def __init__(self) -> None:
        """Load configuration from environment variables.

        Raises:
            OpenWeatherError: If OPENWEATHER_API_KEY is not configured.
        """

        self.api_key = os.getenv("OPENWEATHER_API_KEY")
        self.geo_base_url = os.getenv(
            "OPENWEATHER_GEO_BASE_URL",
            "https://api.openweathermap.org/geo/1.0",
        )
        self.onecall_base_url = os.getenv(
            "OPENWEATHER_ONECALL_BASE_URL",
            "https://api.openweathermap.org/data/3.0",
        )

        if not self.api_key:
            raise OpenWeatherError(
                "Missing OPENWEATHER_API_KEY environment variable.",
                status_code=500,
            )

    async def request(
        self,
        path: str,
        params: dict[str, Any],
        *,
        use_geo_base: bool = False,
    ) -> Any:
        """Send a GET request to an OpenWeather endpoint.

        Args:
            path: Endpoint path beginning with a slash.
            params: Query parameters excluding the API key.
            use_geo_base: When True, use the geocoding base URL instead of the
                One Call base URL.

        Returns:
            Parsed JSON payload from OpenWeatherMap.

        Raises:
            OpenWeatherError: If the API returns a handled HTTP error or the
                request fails unexpectedly.
        """

        base_url = self.geo_base_url if use_geo_base else self.onecall_base_url
        request_params = {**params, "appid": self.api_key}

        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                response = await client.get(f"{base_url}{path}", params=request_params)
        except httpx.RequestError as exc:
            raise OpenWeatherError(
                f"Failed to reach OpenWeatherMap: {exc}",
                status_code=502,
            ) from exc

        if response.status_code >= 400:
            raise self._map_error(response)

        return response.json()

    def _map_error(self, response: httpx.Response) -> OpenWeatherError:
        """Translate upstream HTTP failures into clear tool errors.

        Args:
            response: HTTP response returned by OpenWeatherMap.

        Returns:
            OpenWeatherError with a clear message and status code.
        """

        payload: dict[str, Any] | list[Any] | str
        try:
            payload = response.json()
        except ValueError:
            payload = response.text

        details = ""
        if isinstance(payload, dict):
            details = str(payload.get("message") or payload.get("cod") or "").strip()
        elif isinstance(payload, str):
            details = payload.strip()

        status_code = response.status_code
        if status_code == 400:
            message = "Bad request sent to OpenWeatherMap. Check parameters."
        elif status_code == 401:
            message = "OpenWeatherMap rejected the API key."
        elif status_code == 404:
            message = "Requested OpenWeatherMap resource was not found."
        elif status_code == 429:
            message = "OpenWeatherMap rate limit exceeded."
        elif 500 <= status_code <= 599:
            message = "OpenWeatherMap server error."
        else:
            message = f"Unexpected OpenWeatherMap error ({status_code})."

        if details:
            message = f"{message} Details: {details}"

        return OpenWeatherError(message, status_code=status_code)
