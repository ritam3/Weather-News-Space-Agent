"""HTTP tests for the weather MCP FastAPI app."""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient


SERVICE_ROOT = Path(__file__).resolve().parents[1]
if str(SERVICE_ROOT) not in sys.path:
    sys.path.insert(0, str(SERVICE_ROOT))

for module_name in list(sys.modules):
    if module_name == "app" or module_name.startswith("app."):
        del sys.modules[module_name]

from app import server as weather_server  # noqa: E402


class FakeWeatherClient:
    """Fake OpenWeather client for app endpoint tests."""

    async def request(self, path, params, use_geo_base=False):  # noqa: ANN001, ARG002
        if path == "/direct":
            return [{"name": "Paris", "country": "FR", "lat": 48.8566, "lon": 2.3522}]
        if path == "/onecall":
            return {"current": {"temp": 19}}
        return {}


def create_test_client() -> TestClient:
    """Create a weather test client with the upstream client mocked."""

    weather_server.OpenWeatherClient = FakeWeatherClient  # type: ignore[assignment]
    return TestClient(weather_server.create_app())


def test_weather_health() -> None:
    client = create_test_client()
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "weather-mcp"}


def test_weather_tools() -> None:
    client = create_test_client()
    response = client.get("/tools")
    names = {tool["name"] for tool in response.json()["tools"]}
    assert response.status_code == 200
    assert "geocode_city" in names
    assert "get_current_and_forecast" in names


def test_weather_execute() -> None:
    client = create_test_client()
    response = client.post("/execute", json={"tool": "geocode_city", "params": {"city_name": "Paris"}})
    payload = response.json()
    assert response.status_code == 200
    assert payload["success"] is True
    assert payload["data"]["lat"] == 48.8566
