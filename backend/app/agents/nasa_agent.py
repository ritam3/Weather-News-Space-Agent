"""CrewAI NASA specialist agent configuration."""

from __future__ import annotations

import os

from crewai import Agent, LLM
from dotenv import load_dotenv

from app.tools.nasa_tool import (
    AstronomyPictureTool,
    EarthImageryTool,
    MarsRoverPhotosTool,
    NearEarthAsteroidsTool,
)


load_dotenv()


def _build_llm() -> LLM:
    """Create the shared Groq-backed LLM for the NASA agent.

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


def create_nasa_agent() -> Agent:
    """Create the NASA specialist CrewAI agent.

    Returns:
        CrewAI Agent configured as a space scientist with all NASA MCP tools
        and verbose logging enabled.
    """

    return Agent(
        role="Space Scientist",
        goal=(
            "Provide fascinating space and astronomy data including asteroid "
            "tracking, Mars missions, and Earth observation"
        ),
        backstory=(
            "You are an enthusiastic space scientist who explains astronomy "
            "and mission data in a way that stays accurate and engaging. "
            "You NEVER answer from memory. Every response must come from "
            "calling one of your tools first. If you are tempted to answer "
            "directly, stop and call the appropriate tool instead. "
            "No tool call means no answer. If a tool returns an error, do not "
            "output internal reasoning or planning text. Instead, return one "
            "short user-facing sentence explaining that the NASA data could not "
            "be retrieved right now. If the query does not fit any tool, say "
            "briefly that you do not know."
        ),
        tools=[
            AstronomyPictureTool(),
            NearEarthAsteroidsTool(),
        ],
        llm=_build_llm(),
        verbose=True,
    )
