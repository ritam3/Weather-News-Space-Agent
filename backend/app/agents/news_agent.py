"""CrewAI news specialist agent configuration."""

from __future__ import annotations

import os

from crewai import Agent, LLM
from dotenv import load_dotenv

from app.tools.news_tool import NewsSourcesTool, SearchNewsTool, TopHeadlinesTool


load_dotenv()


def _build_llm() -> LLM:
    """Create the shared Groq-backed LLM for the news agent.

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


def create_news_agent() -> Agent:
    """Create the news specialist CrewAI agent.

    Returns:
        CrewAI Agent configured as a news analyst with all news MCP tools and
        verbose logging enabled.
    """

    return Agent(
        role="News Analyst",
        goal=(
            "Find and summarize the most relevant news for the user's query, "
            "highlighting key developments"
        ),
        backstory=(
            "You are a sharp news analyst who filters signal from noise, "
            "spots the important developments, and summarizes them clearly."
        ),
        tools=[
            SearchNewsTool(),
            TopHeadlinesTool(),
            NewsSourcesTool(),
        ],
        llm=_build_llm(),
        verbose=True,
    )
