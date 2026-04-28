"""CrewAI BaseTool wrappers for the weather MCP server."""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

import httpx
from crewai.tools import BaseTool
from dotenv import load_dotenv
from pydantic import BaseModel, Field, field_validator


load_dotenv()


AllowedWeatherUnits = Literal["standard", "metric", "imperial"]


class GeocodeCityToolInput(BaseModel):
    city_name: str = Field(
        description="City name to geocode, for example Phoenix or Paris.",
    )

    @field_validator("city_name")
    @classmethod
    def normalize_city_name(cls, value: str) -> str:
        return value.strip()


class ForecastToolInput(BaseModel):
    lat: float | None = Field(default=None, description="Latitude of the location.")
    lon: float | None = Field(default=None, description="Longitude of the location.")
    city_name: str | None = Field(
        default=None,
        description="Optional city name when coordinates are not available.",
    )
    units: AllowedWeatherUnits = Field(
        default="metric",
        description="Unit system: standard, metric, or imperial.",
    )
    exclude: str | None = Field(
        default=None,
        description="Optional comma-separated sections to exclude: current, minutely, hourly, daily, alerts.",
    )


class HistoricalWeatherToolInput(BaseModel):
    lat: float | None = Field(default=None, description="Latitude of the location.")
    lon: float | None = Field(default=None, description="Longitude of the location.")
    city_name: str | None = Field(
        default=None,
        description="Optional city name when coordinates are not available.",
    )
    timestamp: int = Field(
        description="Unix UTC timestamp for the requested weather point in time.",
    )
    units: AllowedWeatherUnits = Field(
        default="metric",
        description="Unit system: standard, metric, or imperial.",
    )


class DailyAggregationToolInput(BaseModel):
    lat: float | None = Field(default=None, description="Latitude of the location.")
    lon: float | None = Field(default=None, description="Longitude of the location.")
    city_name: str | None = Field(
        default=None,
        description="Optional city name when coordinates are not available.",
    )
    date: str = Field(
        description="Date in YYYY-MM-DD format.",
    )
    units: AllowedWeatherUnits = Field(
        default="metric",
        description="Unit system: standard, metric, or imperial.",
    )
    tz: str | None = Field(
        default=None,
        description="Optional timezone offset in plus/minus HH:MM format.",
    )


class WeatherOverviewToolInput(BaseModel):
    lat: float | None = Field(default=None, description="Latitude of the location.")
    lon: float | None = Field(default=None, description="Longitude of the location.")
    city_name: str | None = Field(
        default=None,
        description="Optional city name when coordinates are not available.",
    )
    date: str | None = Field(
        default=None,
        description="Today or tomorrow, preferably as YYYY-MM-DD. Friendly values today and tomorrow are accepted.",
    )
    units: AllowedWeatherUnits = Field(
        default="metric",
        description="Unit system: standard, metric, or imperial.",
    )


class WeatherMCPBaseTool(BaseTool):
    """Shared BaseTool implementation for weather MCP operations."""

    mcp_tool_name: str = ""

    def _execute(self, params: dict[str, Any]) -> str:
        """Execute a weather MCP tool call and return the JSON response."""

        base_url = os.getenv("WEATHER_MCP_URL")
        if not base_url:
            return json.dumps(
                {
                    "success": False,
                    "data": {},
                    "error": "WEATHER_MCP_URL is not configured.",
                }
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
                    "error": f"Timed out while calling weather MCP tool '{self.mcp_tool_name}'.",
                }
            )
        except httpx.ConnectError:
            return json.dumps(
                {
                    "success": False,
                    "data": {},
                    "error": "Could not connect to the weather MCP server.",
                }
            )
        except httpx.HTTPStatusError as exc:
            return json.dumps(
                {
                    "success": False,
                    "data": {},
                    "error": f"Weather MCP server returned HTTP {exc.response.status_code}.",
                }
            )
        except httpx.RequestError as exc:
            return json.dumps(
                {
                    "success": False,
                    "data": {},
                    "error": f"Weather MCP request failed: {exc}",
                }
            )


def _compact_params(params: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in params.items() if value is not None}


def _normalize_csv(value: str | None) -> str | None:
    """Trim and normalize comma-separated values before MCP validation."""

    if value is None:
        return None
    parts = [part.strip() for part in value.split(",") if part.strip()]
    return ",".join(parts) if parts else None


def _normalize_relative_date(date_value: str | None) -> str | None:
    """Convert friendly relative labels into the YYYY-MM-DD format MCP expects."""

    if date_value is None:
        return None

    lowered = date_value.strip().lower()
    today = datetime.now(UTC).date()
    if lowered == "today":
        return today.isoformat()
    if lowered == "tomorrow":
        return (today + timedelta(days=1)).isoformat()
    return date_value.strip()


class GeocodeCityTool(WeatherMCPBaseTool):
    """Resolve a city name to latitude and longitude before weather lookups."""

    name: str = "geocode_city"
    description: str = (
        "Convert a city name into lat and lon. Only call this when you "
        "have a city name but no coordinates. Skip this if lat and lon "
        "are already available."
    )
    args_schema: type[BaseModel] = GeocodeCityToolInput
    mcp_tool_name: str = "geocode_city"

    def _run(self, city_name: str) -> str:
        return self._execute({"city_name": city_name.strip()})


class CurrentAndForecastTool(WeatherMCPBaseTool):
    """Fetch current conditions plus forecast data from the weather MCP."""

    name: str = "get_current_and_forecast"
    description: str = (
        "Use this for current weather and forecasts. Pass city_name or lat and "
        "lon, plus optional units and exclude."
    )
    args_schema: type[BaseModel] = ForecastToolInput
    mcp_tool_name: str = "get_current_and_forecast"

    def _run(
        self,
        lat: float | None = None,
        lon: float | None = None,
        city_name: str | None = None,
        units: str = "metric",
        exclude: str | None = None,
    ) -> str:
        return self._execute(
            _compact_params(
                {
                    "lat": lat,
                    "lon": lon,
                    "city_name": city_name.strip() if city_name else None,
                    "units": units,
                    "exclude": _normalize_csv(exclude),
                }
            )
        )


class HistoricalWeatherTool(WeatherMCPBaseTool):
    """Fetch historical or near-future weather for a specific Unix timestamp."""

    name: str = "get_historical_weather"
    description: str = (
        "Use this for weather at one exact Unix UTC timestamp. Pass city_name "
        "or lat and lon, plus timestamp and optional units."
    )
    args_schema: type[BaseModel] = HistoricalWeatherToolInput
    mcp_tool_name: str = "get_historical_weather"

    def _run(
        self,
        timestamp: int,
        lat: float | None = None,
        lon: float | None = None,
        city_name: str | None = None,
        units: str = "metric",
    ) -> str:
        return self._execute(
            _compact_params(
                {
                    "lat": lat,
                    "lon": lon,
                    "city_name": city_name.strip() if city_name else None,
                    "timestamp": timestamp,
                    "units": units,
                }
            )
        )


class DailyAggregationTool(WeatherMCPBaseTool):
    """Fetch summarized daily weather metrics for a single date."""

    name: str = "get_daily_aggregation"
    description: str = (
        "Use this for a one-day weather summary."
        "Requires lat and lon — call geocode_city first if you only"
        "have a city name. Pass date as YYYY-MM-DD for today or tomorrow."
        "date, and optional units or tz."
    )
    args_schema: type[BaseModel] = DailyAggregationToolInput
    mcp_tool_name: str = "get_daily_aggregation"

    def _run(
        self,
        date: str,
        lat: float | None = None,
        lon: float | None = None,
        city_name: str | None = None,
        units: str = "metric",
        tz: str | None = None,
    ) -> str:
        return self._execute(
            _compact_params(
                {
                    "lat": lat,
                    "lon": lon,
                    "city_name": city_name.strip() if city_name else None,
                    "date": _normalize_relative_date(date),
                    "units": units,
                    "tz": tz,
                }
            )
        )


class WeatherOverviewTool(WeatherMCPBaseTool):
    """Fetch the human-readable overview for today's or tomorrow's weather."""

    name: str = "get_weather_overview"
    description: str = (
       "Use this when a human-readable weather summary is needed. "
        "Requires lat and lon — call geocode_city first if you only "
        "have a city name. Pass date as YYYY-MM-DD for today or tomorrow."
    )
    args_schema: type[BaseModel] = WeatherOverviewToolInput
    mcp_tool_name: str = "get_weather_overview"

    def _run(
        self,
        lat: float | None = None,
        lon: float | None = None,
        city_name: str | None = None,
        date: str | None = None,
        units: AllowedWeatherUnits = "metric",
    ) -> str:
        return self._execute(
            _compact_params(
                {
                    "lat": lat,
                    "lon": lon,
                    "city_name": city_name.strip() if city_name else None,
                    "date": _normalize_relative_date(date),
                    "units": units,
                }
            )
        )
