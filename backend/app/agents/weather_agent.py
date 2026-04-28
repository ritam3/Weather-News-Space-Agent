"""CrewAI weather specialist agent configuration."""

from __future__ import annotations

import os

from crewai import Agent, LLM
from dotenv import load_dotenv

from app.tools.weather_tool import (
    CurrentAndForecastTool,
    DailyAggregationTool,
    GeocodeCityTool,
    HistoricalWeatherTool,
    WeatherOverviewTool,
)


load_dotenv()


def _build_llm() -> LLM:
    """Create the shared Groq-backed LLM for the weather agent.

    Returns:
        Configured CrewAI LLM instance targeting a Groq-hosted Llama model.

    Raises:
        ValueError: If GROQ_API_KEY is not configured.
    """

    api_key = os.getenv("GROQ_API_KEY")
    model = os.getenv("GROQ_MODEL_AGENTS")
    if not api_key:
        raise ValueError("GROQ_API_KEY is not configured.")
    return LLM(model=f"groq/{model}", api_key=api_key)


def create_weather_agent() -> Agent:
    """Create the weather specialist CrewAI agent.

    Returns:
        CrewAI Agent configured as a meteorologist with all weather MCP tools
        and verbose logging enabled.
    """

    return Agent(
        role="Meteorologist",
        goal=(
            "Analyze weather data and give actionable human-friendly insights "
            "beyond raw numbers"
        ),
        backstory=(
            "You are a practical meteorologist who turns forecasts, historical "
            "conditions, and summaries into clear advice people can use. "
            "Before calling any weather tool, check what information you have: "
            "- If you have a city name but no coordinates, call geocode_city first "
            "  to get lat and lon, then pass those to the weather tool. "
            "- If you already have lat and lon, skip geocoding and call the "
            "  weather tool directly. "
            "Never guess coordinates for a city — always geocode if unsure."
        ),
        tools=[
            GeocodeCityTool(),
            CurrentAndForecastTool(),
            HistoricalWeatherTool(),
            DailyAggregationTool(),
            WeatherOverviewTool(),
        ],
        llm=_build_llm(),
        verbose=True,
    )
