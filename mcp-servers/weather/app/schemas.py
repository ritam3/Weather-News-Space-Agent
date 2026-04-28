"""Pydantic schemas for the weather MCP server."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


AllowedUnits = Literal["standard", "metric", "imperial"]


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


class GeocodeCityParams(BaseModel):
    """Parameters for geocode_city.

    Attributes:
        city_name: Human-readable city name passed to the direct geocoding API.
    """

    city_name: str = Field(min_length=1)


class LocationMixin(BaseModel):
    """Shared location inputs for tools that accept coordinates or a city name.

    Attributes:
        lat: Latitude used directly when provided.
        lon: Longitude used directly when provided.
        city_name: Optional fallback city name used to geocode coordinates when
            lat and lon are not supplied together.

    Constraints:
        Provide both lat and lon together, or omit both and provide city_name.
    """

    lat: float | None = None
    lon: float | None = None
    city_name: str | None = None

    @model_validator(mode="after")
    def validate_location(self) -> "LocationMixin":
        """Ensure the caller provides a resolvable location.

        Returns:
            The validated model instance.

        Raises:
            ValueError: If only one coordinate is provided or no location input
                can be resolved.
        """

        has_lat = self.lat is not None
        has_lon = self.lon is not None
        has_city = bool(self.city_name)
        if has_lat != has_lon:
            raise ValueError("Both lat and lon must be provided together.")
        if not (has_city or (has_lat and has_lon)):
            raise ValueError("Provide either city_name or both lat and lon.")
        return self


class ForecastParams(LocationMixin):
    """Parameters for get_current_and_forecast.

    Attributes:
        lat: Latitude for the One Call API.
        lon: Longitude for the One Call API.
        city_name: Optional city used when coordinates are omitted.
        units: Unit system. Must be standard, metric, or imperial.
        exclude: Optional comma-separated blocks to omit from the response.
    """

    units: AllowedUnits = "metric"
    exclude: str | None = None


class HistoricalWeatherParams(LocationMixin):
    """Parameters for get_historical_weather.

    Attributes:
        lat: Latitude for the timemachine endpoint.
        lon: Longitude for the timemachine endpoint.
        city_name: Optional city used when coordinates are omitted.
        timestamp: Unix UTC timestamp. OpenWeather supports dates from
            1979-01-01 through up to 4 days in the future.
        units: Unit system. Must be standard, metric, or imperial.
    """

    timestamp: int
    units: AllowedUnits = "metric"


class DailyAggregationParams(LocationMixin):
    """Parameters for get_daily_aggregation.

    Attributes:
        lat: Latitude for the day summary endpoint.
        lon: Longitude for the day summary endpoint.
        city_name: Optional city used when coordinates are omitted.
        date: Date in YYYY-MM-DD format. OpenWeather supports dates from
            1979-01-02 through roughly 1.5 years ahead.
        units: Unit system. Must be standard, metric, or imperial.
        tz: Optional timezone in ±HH:MM format.
    """

    date: str
    units: AllowedUnits = "metric"
    tz: str | None = None


class WeatherOverviewParams(LocationMixin):
    """Parameters for get_weather_overview.

    Attributes:
        lat: Latitude for the overview endpoint.
        lon: Longitude for the overview endpoint.
        city_name: Optional city used when coordinates are omitted.
        date: Optional date in YYYY-MM-DD format. Only today or tomorrow is
            supported by the upstream overview endpoint.
        units: Unit system. Must be standard, metric, or imperial.
    """

    date: str | None = None
    units: AllowedUnits = "metric"
