"""CrewAI BaseTool wrappers for the NASA MCP server."""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime, timedelta
from typing import Any, Literal, Optional

import httpx
from crewai.tools import BaseTool
from dotenv import load_dotenv
from pydantic import BaseModel, Field, ConfigDict


load_dotenv()


AllowedRover = Literal["curiosity", "opportunity", "spirit", "perseverance"]


class AstronomyPictureToolInput(BaseModel):
    date: str | None = Field(
        default=None,
        description="Optional date in YYYY-MM-DD. Omit if not needed.",
    )
    thumbs: bool | None = Field(
        default=None,
        description="Optional. Set true for video thumbnails. Omit to use default False.",
    )

    model_config = ConfigDict(
        json_schema_extra={"required": []}  # nothing is required
    )


class NearEarthAsteroidsToolInput(BaseModel):
    start_date: str = Field(description="Start date in YYYY-MM-DD format.")
    end_date: str = Field(description="End date in YYYY-MM-DD format.")


class MarsRoverPhotosToolInput(BaseModel):
    rover: str | None = Field(
        default=None,
        description=(
            "Optional rover name: curiosity, opportunity, spirit, or "
            "perseverance. Omit to use curiosity."
        ),
    )
    sol: Optional[int] = Field(
        default=None,
        description=(
            "Optional Martian sol since landing. Provide this or earth_date."
        ),
    )
    earth_date: Optional[str] = Field(
        default=None,
        description=(
            "Optional Earth date in YYYY-MM-DD format. Provide this or sol."
        ),
    )
    camera: Optional[str] = Field(
        default=None,
        description="Optional camera code: FHAZ, RHAZ, NAVCAM, MAST. Omit if not needed.",
    )
    page: Optional[int] = Field(
        default=None,
        description="Page number starting at 1. Omit to use default 1.",
    )

    model_config = ConfigDict(
        json_schema_extra={
            "required": []
        }
    )


class EarthImageryToolInput(BaseModel):
    lat: float = Field(description="Latitude of the location.")
    lon: float = Field(description="Longitude of the location.")
    date: Optional[str] = Field(
        default=None,
        description="Optional date in YYYY-MM-DD. Omit if not needed.",
    )
    dim: Optional[float] = Field(
        default=None,
        description="Optional image size in degrees. Omit to use default 0.025.",
    )


class NasaMCPBaseTool(BaseTool):
    """Shared BaseTool implementation for NASA MCP operations."""

    mcp_tool_name: str = ""

    def _execute(self, params: dict[str, Any]) -> str:
        base_url = os.getenv("NASA_MCP_URL")
        if not base_url:
            return json.dumps(
                {"success": False, "data": {}, "error": "NASA_MCP_URL is not configured."}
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
                    "error": f"Timed out while calling NASA MCP tool '{self.mcp_tool_name}'.",
                }
            )
        except httpx.ConnectError:
            return json.dumps(
                {
                    "success": False,
                    "data": {},
                    "error": "Could not connect to the NASA MCP server.",
                }
            )
        except httpx.HTTPStatusError as exc:
            return json.dumps(
                {
                    "success": False,
                    "data": {},
                    "error": f"NASA MCP server returned HTTP {exc.response.status_code}.",
                }
            )
        except httpx.RequestError as exc:
            return json.dumps(
                {
                    "success": False,
                    "data": {},
                    "error": f"NASA MCP request failed: {exc}",
                }
            )


def _compact_params(params: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in params.items() if value is not None}


def _normalize_relative_date(date_value: str | None) -> str | None:
    if date_value is None:
        return None

    lowered = date_value.strip().lower()
    today = datetime.now(UTC).date()
    if lowered == "today":
        return today.isoformat()
    if lowered == "tomorrow":
        return (today + timedelta(days=1)).isoformat()
    return date_value.strip()


class AstronomyPictureTool(NasaMCPBaseTool):
    name: str = "get_astronomy_picture"
    description: str = (
        "ALWAYS call this tool for any question about today's astronomy "
        "picture, space image, or NASA photo of the day. "
        "Never describe or guess the image — call this tool and return "
        "the actual data."
    )
    args_schema: type[BaseModel] = AstronomyPictureToolInput
    mcp_tool_name: str = "get_astronomy_picture"

    def _run(self, date: str | None = None, thumbs: bool | None = None) -> str:
        return self._execute(
            _compact_params(
                {
                    "date": _normalize_relative_date(date),
                    "thumbs": thumbs if thumbs is not None else False,
                }
            )
        )


class NearEarthAsteroidsTool(NasaMCPBaseTool):
    name: str = "get_near_earth_asteroids"
    description: str = (
        "ALWAYS call this tool for any question about asteroids, NEOs, "
        "or space rocks near Earth. Never answer asteroid questions from "
        "memory — real-time data requires calling this tool."
    )
    args_schema: type[BaseModel] = NearEarthAsteroidsToolInput
    mcp_tool_name: str = "get_near_earth_asteroids"

    def _run(self, start_date: str, end_date: str) -> str:
        return self._execute(
            {
                "start_date": _normalize_relative_date(start_date),
                "end_date": _normalize_relative_date(end_date),
            }
        )


class MarsRoverPhotosTool(NasaMCPBaseTool):
    name: str = "get_mars_rover_photos"
    description: str = (
        "ALWAYS call this tool for Mars rover photos or mission imagery. "
        "Use rover='curiosity' when the user does not specify a rover. "
        "Provide sol or earth_date. If page is omitted, page 1 is used. "
        "Never answer from memory."
    )
    args_schema: type[BaseModel] = MarsRoverPhotosToolInput
    mcp_tool_name: str = "get_mars_rover_photos"

    def _run(
        self,
        rover: str | None = None,
        sol: int | None = None,
        earth_date: str | None = None,
        camera: str | None = None,
        page: int | None = None,
    ) -> str:
        if sol is None and earth_date is None:
            return json.dumps(
                {
                    "success": False,
                    "data": {},
                    "error": (
                        "get_mars_rover_photos requires either sol or "
                        "earth_date."
                    ),
                }
            )

        return self._execute(
            _compact_params(
                {
                    "rover": rover or "curiosity",
                    "sol": sol,
                    "earth_date": _normalize_relative_date(earth_date),
                    "camera": camera.strip().upper() if camera else None,
                    "page": page if page is not None else 1,
                }
            )
        )


class EarthImageryTool(NasaMCPBaseTool):
    name: str = "get_earth_imagery"
    description: str = (
        "ALWAYS call this tool for NASA satellite imagery of Earth at "
        "specific coordinates. Never guess or describe — call this tool."
    )
    args_schema: type[BaseModel] = EarthImageryToolInput
    mcp_tool_name: str = "get_earth_imagery"

    def _run(
        self,
        lat: float,
        lon: float,
        date: str | None = None,
        dim: float | None = None,
    ) -> str:
        return self._execute(
            _compact_params(
                {
                    "lat": lat,
                    "lon": lon,
                    "date": _normalize_relative_date(date),
                    "dim": dim if dim is not None else 0.025,
                }
            )
        )
