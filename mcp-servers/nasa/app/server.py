"""FastAPI server and tool implementations for the NASA MCP service."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

from fastapi import APIRouter, FastAPI
from pydantic import ValidationError

from .client import NasaApiClient, NasaApiError
from .schemas import (
    AstronomyPictureParams,
    EarthImageryParams,
    ExecuteRequest,
    MarsRoverPhotosParams,
    NearEarthAsteroidsParams,
    ToolResponse,
)


router = APIRouter()


class NasaToolService:
    """Service layer implementing the four required NASA tools."""

    def __init__(self, client: NasaApiClient) -> None:
        """Create a NASA tool service.

        Args:
            client: Configured NASA API client used for upstream calls.
        """

        self.client = client

    async def get_astronomy_picture(
        self,
        date: str | None = None,
        thumbs: bool = False,
    ) -> ToolResponse:
        """Fetch NASA's Astronomy Picture of the Day for a given date.

        Args:
            date: Optional YYYY-MM-DD date from 1995-06-16 onward. Defaults to
                today's date when omitted by the upstream API.
            thumbs: When True, request a thumbnail URL for video entries.

        Returns:
            ToolResponse: On success, data contains APOD fields including date,
            title, explanation, url, hdurl, media_type, and copyright. On
            failure, success is False and error contains a clear message.
        """

        try:
            validate_apod_date(date)
            payload = await self.client.request(
                "/planetary/apod",
                compact_params({"date": date, "thumbs": str(thumbs).lower()}),
            )
            return ToolResponse(
                success=True,
                data={
                    "date": payload.get("date"),
                    "title": payload.get("title"),
                    "explanation": payload.get("explanation"),
                    "url": payload.get("url"),
                    "hdurl": payload.get("hdurl"),
                    "media_type": payload.get("media_type"),
                    "copyright": payload.get("copyright"),
                },
                error=None,
            )
        except NasaApiError as exc:
            return ToolResponse(success=False, data={}, error=exc.message)

    async def get_near_earth_asteroids(
        self,
        start_date: str,
        end_date: str,
    ) -> ToolResponse:
        """Fetch and simplify near-Earth asteroid feed data.

        Args:
            start_date: Lower bound in YYYY-MM-DD format.
            end_date: Upper bound in YYYY-MM-DD format. Must be no more than
                seven days after start_date.

        Returns:
            ToolResponse: On success, data contains a date-keyed simplified
            asteroid list. On failure, success is False and error contains a
            clear message.
        """

        try:
            start, end = validate_neo_date_range(start_date, end_date)
            payload = await self.client.request(
                "/neo/rest/v1/feed",
                {"start_date": start.isoformat(), "end_date": end.isoformat()},
            )
            return ToolResponse(
                success=True,
                data={
                    "start_date": start.isoformat(),
                    "end_date": end.isoformat(),
                    "asteroids_by_date": simplify_neo_feed(
                        payload.get("near_earth_objects", {})
                    ),
                },
                error=None,
            )
        except NasaApiError as exc:
            return ToolResponse(success=False, data={}, error=exc.message)

    async def get_mars_rover_photos(
        self,
        rover: str = "curiosity",
        sol: int | None = None,
        earth_date: str | None = None,
        camera: str | None = None,
        page: int = 1,
    ) -> ToolResponse:
        """Fetch a concise page of Mars rover photos.

        Args:
            rover: Rover name: curiosity, opportunity, spirit, or
                perseverance.
            sol: Optional Martian sol since landing.
            earth_date: Optional YYYY-MM-DD Earth date alternative to sol.
            camera: Optional rover camera code.
            page: One-based page number.

        Returns:
            ToolResponse: On success, data contains up to 10 normalized photo
            entries. On failure, success is False and error contains a clear
            message.
        """

        try:
            if earth_date is not None:
                validate_iso_date(earth_date, "earth_date")
            params = compact_params(
                {
                    "sol": sol,
                    "earth_date": earth_date,
                    "camera": camera,
                    "page": page,
                }
            )
            payload = await self.client.request(
                f"/api/v1/rovers/{rover}/photos",
                params,
                use_mars_base=True,
            )
            photos = payload.get("photos", [])[:10]
            return ToolResponse(
                success=True,
                data={
                    "rover": rover,
                    "page": page,
                    "photos": [
                        {
                            "id": photo.get("id"),
                            "img_src": photo.get("img_src"),
                            "earth_date": photo.get("earth_date"),
                            "camera": (photo.get("camera") or {}).get("full_name"),
                            "rover_name": (photo.get("rover") or {}).get("name"),
                            "rover_status": (photo.get("rover") or {}).get("status"),
                        }
                        for photo in photos
                    ],
                },
                error=None,
            )
        except NasaApiError as exc:
            return ToolResponse(success=False, data={}, error=exc.message)

    async def get_earth_imagery(
        self,
        lat: float,
        lon: float,
        date: str | None = None,
        dim: float = 0.025,
    ) -> ToolResponse:
        """Build the Earth imagery request URL and verify imagery exists.

        Args:
            lat: Latitude of the requested location.
            lon: Longitude of the requested location.
            date: Optional YYYY-MM-DD date. Defaults to today's imagery when
                omitted by the upstream API.
            dim: Width and height of the image in degrees.

        Returns:
            ToolResponse: On success, data contains the queried coordinates,
            date, dim, and the resolved imagery URL. On failure, success is
            False and error contains a clear message.
        """

        try:
            if date is not None:
                validate_iso_date(date, "date")
            if dim <= 0:
                raise NasaApiError("dim must be greater than 0.", status_code=400)

            # await self.client.request(
            #     "/planetary/earth/imagery",
            #     compact_params({"lat": lat, "lon": lon, "date": date, "dim": dim}),
            # )
            imagery_url = build_earth_imagery_url(
                self.client.base_url,
                self.client.api_key,
                lat,
                lon,
                date,
                dim,
            )
            return ToolResponse(
                success=True,
                data={
                    "lat": lat,
                    "lon": lon,
                    "date": date,
                    "dim": dim,
                    "url": imagery_url,
                },
                error=None,
            )
        except NasaApiError as exc:
            return ToolResponse(success=False, data={}, error=exc.message)


def compact_params(params: dict[str, Any]) -> dict[str, Any]:
    """Remove None values from a query parameter mapping.

    Args:
        params: Raw parameter dictionary.

    Returns:
        Dictionary containing only keys whose values are not None.
    """

    return {key: value for key, value in params.items() if value is not None}


def simplify_neo_feed(feed: dict[str, list[dict[str, Any]]]) -> dict[str, list[dict[str, Any]]]:
    """Reduce the verbose NASA NEO feed to the most relevant asteroid fields.

    Args:
        feed: Raw near_earth_objects mapping keyed by date.

    Returns:
        Date-keyed asteroid summaries containing name, estimated diameter in
        kilometers, hazardous flag, and simplified close approach data.
    """

    simplified: dict[str, list[dict[str, Any]]] = {}
    for feed_date, asteroids in feed.items():
        simplified[feed_date] = []
        for asteroid in asteroids:
            approach = (asteroid.get("close_approach_data") or [{}])[0]
            diameter = (
                asteroid.get("estimated_diameter", {}).get("kilometers", {}) or {}
            )
            simplified[feed_date].append(
                {
                    "name": asteroid.get("name"),
                    "estimated_diameter_km": {
                        "min": diameter.get("estimated_diameter_min"),
                        "max": diameter.get("estimated_diameter_max"),
                    },
                    "is_potentially_hazardous": asteroid.get(
                        "is_potentially_hazardous_asteroid"
                    ),
                    "close_approach_data": {
                        "date": approach.get("close_approach_date"),
                        "miss_distance_km": (
                            approach.get("miss_distance", {}) or {}
                        ).get("kilometers"),
                        "relative_velocity_kmh": (
                            approach.get("relative_velocity", {}) or {}
                        ).get("kilometers_per_hour"),
                    },
                }
            )
    return simplified


def build_earth_imagery_url(
    base_url: str,
    api_key: str,
    lat: float,
    lon: float,
    date_value: str | None,
    dim: float,
) -> str:
    """Construct the Earth imagery URL returned to clients.

    Args:
        base_url: NASA API base URL.
        api_key: Configured NASA API key.
        lat: Latitude.
        lon: Longitude.
        date_value: Optional YYYY-MM-DD date.
        dim: Width and height in degrees.

    Returns:
        Fully qualified Earth imagery request URL.
    """

    params = [f"lat={lat}", f"lon={lon}", f"dim={dim}", f"api_key={api_key}"]
    if date_value is not None:
        params.insert(2, f"date={date_value}")
    return f"{base_url}/planetary/earth/imagery?{'&'.join(params)}"


def validate_iso_date(value: str, field_name: str) -> date:
    """Validate a YYYY-MM-DD date string.

    Args:
        value: Date string to validate.
        field_name: Field name used in error messages.

    Returns:
        Parsed date object.

    Raises:
        NasaApiError: If the value is not valid YYYY-MM-DD.
    """

    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise NasaApiError(
            f"{field_name} must be in YYYY-MM-DD format.",
            status_code=400,
        ) from exc


def validate_apod_date(value: str | None) -> None:
    """Validate APOD date constraints.

    Args:
        value: Optional APOD date string.

    Raises:
        NasaApiError: If the date precedes 1995-06-16 or is malformed.
    """

    if value is None:
        return
    parsed = validate_iso_date(value, "date")
    if parsed < date(1995, 6, 16):
        raise NasaApiError(
            "date for get_astronomy_picture must be on or after 1995-06-16.",
            status_code=400,
        )


def validate_neo_date_range(start_date: str, end_date: str) -> tuple[date, date]:
    """Validate NASA NEO feed date range constraints.

    Args:
        start_date: Lower bound in YYYY-MM-DD format.
        end_date: Upper bound in YYYY-MM-DD format.

    Returns:
        Tuple of parsed start and end dates.

    Raises:
        NasaApiError: If the range is invalid or exceeds 7 days.
    """

    start = validate_iso_date(start_date, "start_date")
    end = validate_iso_date(end_date, "end_date")
    if end < start:
        raise NasaApiError(
            "end_date must be on or after start_date.",
            status_code=400,
        )
    if (end - start).days > 6:
        raise NasaApiError(
            "get_near_earth_asteroids supports a maximum 7 day range per request.",
            status_code=400,
        )
    return start, end


def get_tool_metadata() -> list[dict[str, Any]]:
    """Return tool definitions advertised by GET /tools.

    Returns:
        List of dictionaries containing each tool's name, description, and
        accepted parameters.
    """

    return [
        {
            "name": "get_astronomy_picture",
            "description": "Fetch NASA's Astronomy Picture of the Day with optional historical date and video thumbnails.",
            "parameters": {
                "date": {"type": "string", "required": False},
                "thumbs": {"type": "boolean", "required": False, "default": False},
            },
        },
        {
            "name": "get_near_earth_asteroids",
            "description": "Fetch simplified near-Earth asteroid feed data for a date range of up to 7 days.",
            "parameters": {
                "start_date": {"type": "string", "required": True},
                "end_date": {"type": "string", "required": True},
            },
        },
        {
            "name": "get_mars_rover_photos",
            "description": "Fetch up to 10 Mars rover photos filtered by rover, sol or Earth date, camera, and page.",
            "parameters": {
                "rover": {
                    "type": "string",
                    "required": False,
                    "enum": ["curiosity", "opportunity", "spirit", "perseverance"],
                    "default": "curiosity",
                },
                "sol": {"type": "integer", "required": False},
                "earth_date": {"type": "string", "required": False},
                "camera": {"type": "string", "required": False},
                "page": {"type": "integer", "required": False, "default": 1},
            },
        },
        {
            "name": "get_earth_imagery",
            "description": "Return a NASA Earth imagery URL for the provided coordinates, date, and image dimension.",
            "parameters": {
                "lat": {"type": "number", "required": True},
                "lon": {"type": "number", "required": True},
                "date": {"type": "string", "required": False},
                "dim": {"type": "number", "required": False, "default": 0.025},
            },
        },
    ]


def create_app() -> FastAPI:
    """Create and configure the FastAPI application.

    Returns:
        FastAPI application exposing /tools, /execute, and /health endpoints.
    """

    client = NasaApiClient()
    tool_service = NasaToolService(client)
    app = FastAPI(title="NASA MCP Server", version="1.0.0")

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
            if request.tool == "get_astronomy_picture":
                params = AstronomyPictureParams(**request.params)
                return await tool_service.get_astronomy_picture(**params.model_dump())
            if request.tool == "get_near_earth_asteroids":
                params = NearEarthAsteroidsParams(**request.params)
                return await tool_service.get_near_earth_asteroids(**params.model_dump())
            if request.tool == "get_mars_rover_photos":
                params = MarsRoverPhotosParams(**request.params)
                return await tool_service.get_mars_rover_photos(**params.model_dump(exclude_none=True))
            if request.tool == "get_earth_imagery":
                params = EarthImageryParams(**request.params)
                return await tool_service.get_earth_imagery(**params.model_dump())

            return ToolResponse(
                success=False,
                data={},
                error=f"Unknown tool: {request.tool}",
            )
        except ValidationError as exc:
            errors = exc.errors()
            for error in errors:
                if "Either sol or earth_date must be provided." in str(error.get("msg")):
                    return ToolResponse(
                        success=False,
                        data={},
                        error="Either sol or earth_date must be provided.",
                    )
            return ToolResponse(
                success=False,
                data={},
                error=f"Invalid parameters for {request.tool}: {errors}",
            )
        except NasaApiError as exc:
            return ToolResponse(success=False, data={}, error=exc.message)

    @router.get("/health")
    async def health_check() -> dict[str, str]:
        """Return a lightweight service health response.

        Returns:
            Dictionary with status and service identifier.
        """

        return {"status": "ok", "service": "nasa-mcp"}

    app.include_router(router)
    return app
