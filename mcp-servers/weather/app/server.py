"""FastAPI server and tool implementations for the weather MCP service."""

from __future__ import annotations

import re
from datetime import UTC, date, datetime, timedelta
from typing import Any

from fastapi import APIRouter, FastAPI
from pydantic import ValidationError

from .client import OpenWeatherClient, OpenWeatherError
from .schemas import (
    DailyAggregationParams,
    ExecuteRequest,
    ForecastParams,
    GeocodeCityParams,
    HistoricalWeatherParams,
    ToolResponse,
    WeatherOverviewParams,
)


router = APIRouter()


class WeatherToolService:
    """Service layer implementing the five required weather tools."""

    def __init__(self, client: OpenWeatherClient) -> None:
        """Create a weather tool service.

        Args:
            client: Configured OpenWeather HTTP client used for upstream calls.
        """

        self.client = client

    async def geocode_city(self, city_name: str) -> ToolResponse:
        """Resolve a city name into latitude and longitude.

        Args:
            city_name: Human-readable city query passed to the direct geocoding
                API with a result limit of 1.

        Returns:
            ToolResponse: On success, data contains the matched city, country,
            optional state, latitude, and longitude. On failure, success is
            False and error contains a clear message.
        """

        try:
            payload = await self.client.request(
                "/direct",
                {"q": city_name, "limit": 1},
                use_geo_base=True,
            )
            if not payload:
                return ToolResponse(
                    success=False,
                    data={},
                    error=f"City not found: {city_name}",
                )

            city = payload[0]
            return ToolResponse(
                success=True,
                data={
                    "city_name": city.get("name"),
                    "country": city.get("country"),
                    "state": city.get("state"),
                    "lat": city.get("lat"),
                    "lon": city.get("lon"),
                },
                error=None,
            )
        except OpenWeatherError as exc:
            return ToolResponse(success=False, data={}, error=exc.message)

    async def get_current_and_forecast(
        self,
        lat: float | None = None,
        lon: float | None = None,
        units: str = "metric",
        exclude: str | None = None,
        city_name: str | None = None,
    ) -> ToolResponse:
        """Fetch current, minutely, hourly, daily, and alert forecast data.

        Args:
            lat: Latitude for the location, or None when city_name is used.
            lon: Longitude for the location, or None when city_name is used.
            units: Unit system: standard, metric, or imperial.
            exclude: Optional comma-separated sections to exclude.
            city_name: Optional city name used to geocode when coordinates are
                not supplied.

        Returns:
            ToolResponse: On success, data contains the resolved location and
            One Call 3.0 payload. On failure, success is False and error
            contains a clear message.
        """

        try:
            resolved = await self._resolve_location(lat=lat, lon=lon, city_name=city_name)
            params: dict[str, Any] = {
                "lat": resolved["lat"],
                "lon": resolved["lon"],
                "units": units,
            }
            if exclude:
                params["exclude"] = exclude

            payload = await self.client.request("/onecall", params)
            return ToolResponse(
                success=True,
                data={"location": resolved, "forecast": payload},
                error=None,
            )
        except OpenWeatherError as exc:
            return ToolResponse(success=False, data={}, error=exc.message)

    async def get_historical_weather(
        self,
        lat: float | None = None,
        lon: float | None = None,
        timestamp: int = 0,
        units: str = "metric",
        city_name: str | None = None,
    ) -> ToolResponse:
        """Fetch weather data for one exact Unix UTC timestamp.

        Args:
            lat: Latitude for the location, or None when city_name is used.
            lon: Longitude for the location, or None when city_name is used.
            timestamp: Unix UTC timestamp. OpenWeather supports data from
                1979-01-01 through up to 4 days ahead.
            units: Unit system: standard, metric, or imperial.
            city_name: Optional city name used to geocode when coordinates are
                not supplied.

        Returns:
            ToolResponse: On success, data contains the resolved location,
            requested timestamp, and timemachine payload. On failure, success is
            False and error contains a clear message.
        """

        try:
            validate_historical_timestamp(timestamp)
            resolved = await self._resolve_location(lat=lat, lon=lon, city_name=city_name)
            payload = await self.client.request(
                "/onecall/timemachine",
                {
                    "lat": resolved["lat"],
                    "lon": resolved["lon"],
                    "dt": timestamp,
                    "units": units,
                },
            )
            return ToolResponse(
                success=True,
                data={
                    "location": resolved,
                    "timestamp": timestamp,
                    "weather": payload,
                },
                error=None,
            )
        except OpenWeatherError as exc:
            return ToolResponse(success=False, data={}, error=exc.message)

    async def get_daily_aggregation(
        self,
        lat: float | None = None,
        lon: float | None = None,
        date: str = "",
        units: str = "metric",
        tz: str | None = None,
        city_name: str | None = None,
    ) -> ToolResponse:
        """Fetch aggregated daily weather metrics for a single date.

        Args:
            lat: Latitude for the location, or None when city_name is used.
            lon: Longitude for the location, or None when city_name is used.
            date: Date in YYYY-MM-DD format. OpenWeather supports dates from
                1979-01-02 through roughly 1.5 years ahead.
            units: Unit system: standard, metric, or imperial.
            tz: Optional timezone offset in ±HH:MM format.
            city_name: Optional city name used to geocode when coordinates are
                not supplied.

        Returns:
            ToolResponse: On success, data contains the resolved location,
            requested date, and summary payload. On failure, success is False
            and error contains a clear message.
        """

        try:
            validate_daily_date(date)
            validate_timezone_offset(tz)
            resolved = await self._resolve_location(lat=lat, lon=lon, city_name=city_name)
            params: dict[str, Any] = {
                "lat": resolved["lat"],
                "lon": resolved["lon"],
                "date": date,
                "units": units,
            }
            if tz:
                params["tz"] = tz

            payload = await self.client.request("/onecall/day_summary", params)
            return ToolResponse(
                success=True,
                data={
                    "location": resolved,
                    "date": date,
                    "summary": payload,
                },
                error=None,
            )
        except OpenWeatherError as exc:
            return ToolResponse(success=False, data={}, error=exc.message)

    async def get_weather_overview(
        self,
        lat: float | None = None,
        lon: float | None = None,
        date: str | None = None,
        units: str = "metric",
        city_name: str | None = None,
    ) -> ToolResponse:
        """Fetch the human-readable weather overview for today or tomorrow.

        Args:
            lat: Latitude for the location, or None when city_name is used.
            lon: Longitude for the location, or None when city_name is used.
            date: Optional date in YYYY-MM-DD format. Only today or tomorrow is
                expected by the upstream endpoint.
            units: Unit system: standard, metric, or imperial.
            city_name: Optional city name used to geocode when coordinates are
                not supplied.

        Returns:
            ToolResponse: On success, data contains the resolved location and
            overview payload. On failure, success is False and error contains a
            clear message.
        """

        try:
            validate_overview_date(date)
            resolved = await self._resolve_location(lat=lat, lon=lon, city_name=city_name)
            params: dict[str, Any] = {
                "lat": resolved["lat"],
                "lon": resolved["lon"],
            }
            if date:
                params["date"] = date

            payload = await self.client.request("/onecall/overview", params)
            return ToolResponse(
                success=True,
                data={
                    "location": resolved,
                    "date": date,
                    "overview": payload,
                },
                error=None,
            )
        except OpenWeatherError as exc:
            return ToolResponse(success=False, data={}, error=exc.message)

    async def _resolve_location(
        self,
        *,
        lat: float | None,
        lon: float | None,
        city_name: str | None,
    ) -> dict[str, Any]:
        """Resolve a location to coordinates, geocoding a city when needed.

        Args:
            lat: Latitude if already known.
            lon: Longitude if already known.
            city_name: Optional city name to geocode when coordinates are not
                supplied.

        Returns:
            Dictionary containing lat, lon, and optional city metadata.

        Raises:
            OpenWeatherError: If the location cannot be resolved.
        """

        if lat is not None and lon is not None:
            return {"lat": lat, "lon": lon, "city_name": city_name}

        if not city_name:
            raise OpenWeatherError(
                "Location is required. Provide city_name or both lat and lon.",
                status_code=400,
            )

        geocoded = await self.geocode_city(city_name)
        if not geocoded.success:
            raise OpenWeatherError(geocoded.error or "Failed to geocode city.", 404)

        return geocoded.data


def get_tool_metadata() -> list[dict[str, Any]]:
    """Return tool definitions advertised by GET /tools.

    Returns:
        List of dictionaries containing each tool's name, description, and
        accepted parameters.
    """

    return [
        {
            "name": "geocode_city",
            "description": "Resolve a city name to latitude and longitude using OpenWeatherMap direct geocoding.",
            "parameters": {
                "city_name": {"type": "string", "required": True},
            },
        },
        {
            "name": "get_current_and_forecast",
            "description": "Return current weather and the One Call 3.0 forecast payload, including minutely, hourly, daily, and alerts unless excluded.",
            "parameters": {
                "lat": {"type": "number", "required": False},
                "lon": {"type": "number", "required": False},
                "city_name": {"type": "string", "required": False},
                "units": {
                    "type": "string",
                    "required": False,
                    "enum": ["standard", "metric", "imperial"],
                    "default": "metric",
                },
                "exclude": {"type": "string", "required": False},
            },
        },
        {
            "name": "get_historical_weather",
            "description": "Return weather for a specific Unix UTC timestamp from 1979-01-01 through up to 4 days ahead.",
            "parameters": {
                "lat": {"type": "number", "required": False},
                "lon": {"type": "number", "required": False},
                "city_name": {"type": "string", "required": False},
                "timestamp": {"type": "integer", "required": True},
                "units": {
                    "type": "string",
                    "required": False,
                    "enum": ["standard", "metric", "imperial"],
                    "default": "metric",
                },
            },
        },
        {
            "name": "get_daily_aggregation",
            "description": "Return OpenWeatherMap day summary aggregation for a YYYY-MM-DD date from 1979-01-02 through about 1.5 years ahead.",
            "parameters": {
                "lat": {"type": "number", "required": False},
                "lon": {"type": "number", "required": False},
                "city_name": {"type": "string", "required": False},
                "date": {"type": "string", "required": True},
                "units": {
                    "type": "string",
                    "required": False,
                    "enum": ["standard", "metric", "imperial"],
                    "default": "metric",
                },
                "tz": {"type": "string", "required": False},
            },
        },
        {
            "name": "get_weather_overview",
            "description": "Return the AI-generated human-readable weather overview for today or tomorrow.",
            "parameters": {
                "lat": {"type": "number", "required": False},
                "lon": {"type": "number", "required": False},
                "city_name": {"type": "string", "required": False},
                "date": {"type": "string", "required": False},
                "units": {
                    "type": "string",
                    "required": False,
                    "enum": ["standard", "metric", "imperial"],
                    "default": "metric",
                },
            },
        },
    ]


def create_app() -> FastAPI:
    """Create and configure the FastAPI application.

    Returns:
        FastAPI application exposing /tools, /execute, and /health endpoints.
    """

    client = OpenWeatherClient()
    tool_service = WeatherToolService(client)
    app = FastAPI(title="Weather MCP Server", version="1.0.0")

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
            if request.tool == "geocode_city":
                params = GeocodeCityParams(**request.params)
                return await tool_service.geocode_city(params.city_name)
            if request.tool == "get_current_and_forecast":
                params = ForecastParams(**request.params)
                return await tool_service.get_current_and_forecast(**params.model_dump())
            if request.tool == "get_historical_weather":
                params = HistoricalWeatherParams(**request.params)
                return await tool_service.get_historical_weather(**params.model_dump())
            if request.tool == "get_daily_aggregation":
                params = DailyAggregationParams(**request.params)
                return await tool_service.get_daily_aggregation(**params.model_dump())
            if request.tool == "get_weather_overview":
                params = WeatherOverviewParams(**request.params)
                return await tool_service.get_weather_overview(**params.model_dump())

            return ToolResponse(
                success=False,
                data={},
                error=f"Unknown tool: {request.tool}",
            )
        except ValidationError as exc:
            return ToolResponse(
                success=False,
                data={},
                error=f"Invalid parameters for {request.tool}: {exc.errors()}",
            )
        except OpenWeatherError as exc:
            return ToolResponse(success=False, data={}, error=exc.message)

    @router.get("/health")
    async def health_check() -> dict[str, str]:
        """Return a lightweight service health response.

        Returns:
            Dictionary with status and service identifier.
        """

        return {"status": "ok", "service": "weather-mcp"}

    app.include_router(router)
    return app


def validate_overview_date(date_value: str | None) -> None:
    """Validate that overview date is either today or tomorrow when provided.

    Args:
        date_value: Optional YYYY-MM-DD string passed to the overview tool.

    Raises:
        OpenWeatherError: If the date is not a valid ISO date or is outside the
            today/tomorrow constraint described by OpenWeatherMap.
    """

    if date_value is None:
        return

    try:
        parsed = date.fromisoformat(date_value)
    except ValueError as exc:
        raise OpenWeatherError(
            "date must be in YYYY-MM-DD format for get_weather_overview.",
            status_code=400,
        ) from exc

    today = datetime.now(UTC).date()
    tomorrow = today + timedelta(days=1)
    if parsed not in {today, tomorrow}:
        raise OpenWeatherError(
            "get_weather_overview date must be today or tomorrow.",
            status_code=400,
        )


def validate_daily_date(date_value: str) -> None:
    """Validate the day summary date format before upstream execution.

    Args:
        date_value: YYYY-MM-DD date string for the day summary endpoint.

    Raises:
        OpenWeatherError: If the input is not a valid ISO date string.
    """

    try:
        date.fromisoformat(date_value)
    except ValueError as exc:
        raise OpenWeatherError(
            "date must be in YYYY-MM-DD format for get_daily_aggregation.",
            status_code=400,
        ) from exc


def validate_historical_timestamp(timestamp: int) -> None:
    """Validate the timemachine timestamp shape before upstream execution.

    Args:
        timestamp: Unix UTC timestamp to send to the timemachine endpoint.

    Raises:
        OpenWeatherError: If the timestamp is not a positive integer.
    """

    if timestamp <= 0:
        raise OpenWeatherError(
            "timestamp must be a positive Unix UTC timestamp.",
            status_code=400,
        )


def validate_timezone_offset(tz_value: str | None) -> None:
    """Validate the optional timezone offset for day summary requests.

    Args:
        tz_value: Optional timezone string in ±HH:MM format.

    Raises:
        OpenWeatherError: If the timezone format is invalid.
    """

    if tz_value is None:
        return

    if not re.fullmatch(r"[+-]\d{2}:\d{2}", tz_value):
        raise OpenWeatherError(
            "tz must use ±HH:MM format for get_daily_aggregation.",
            status_code=400,
        )
