"""Pydantic schemas for the NASA MCP server."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


RoverName = Literal["curiosity", "opportunity", "spirit", "perseverance"]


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


class AstronomyPictureParams(BaseModel):
    """Parameters for get_astronomy_picture.

    Attributes:
        date: Optional YYYY-MM-DD date from 1995-06-16 onward.
        thumbs: Whether to request a thumbnail URL for video content.
    """

    date: str | None = None
    thumbs: bool = False


class NearEarthAsteroidsParams(BaseModel):
    """Parameters for get_near_earth_asteroids.

    Attributes:
        start_date: Required YYYY-MM-DD lower bound.
        end_date: Required YYYY-MM-DD upper bound. Must be within 7 days of
            start_date.
    """

    start_date: str
    end_date: str


class MarsRoverPhotosParams(BaseModel):
    """Parameters for get_mars_rover_photos.

    Attributes:
        rover: Rover name: curiosity, opportunity, spirit, or perseverance.
        sol: Optional Martian sol since landing.
        earth_date: Optional Earth date in YYYY-MM-DD format.
        camera: Optional camera abbreviation supported by the rover.
        page: One-based page number.

    Constraints:
        At least one of sol or earth_date must be provided.
    """

    rover: RoverName = "curiosity"
    sol: int | None = None
    earth_date: str | None = None
    camera: str | None = None
    page: int = Field(default=1, ge=1)

    @model_validator(mode="after")
    def validate_sol_or_earth_date(self) -> "MarsRoverPhotosParams":
        """Ensure the request includes a Mars sol or Earth date.

        Returns:
            The validated model instance.

        Raises:
            ValueError: If both sol and earth_date are omitted.
        """

        if self.sol is None and self.earth_date is None:
            raise ValueError("Either sol or earth_date must be provided.")
        return self


class EarthImageryParams(BaseModel):
    """Parameters for get_earth_imagery.

    Attributes:
        lat: Latitude of the requested location.
        lon: Longitude of the requested location.
        date: Optional YYYY-MM-DD date, defaulting to today upstream.
        dim: Image width and height in degrees.
    """

    lat: float
    lon: float
    date: str | None = None
    dim: float = 0.025
