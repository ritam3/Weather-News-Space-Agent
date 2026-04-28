"""Hierarchical CrewAI orchestration for the agentic web app."""

from __future__ import annotations

import json
import os
from typing import Any

from crewai import Agent, Crew, LLM, Process, Task
from dotenv import load_dotenv

from app.agents import create_nasa_agent, create_news_agent, create_weather_agent


load_dotenv()


def _build_llm() -> LLM:
    """Create the shared Groq-backed LLM used by crew orchestration.

    Returns:
        Configured CrewAI LLM instance targeting a Groq-hosted Llama model.

    Raises:
        ValueError: If GROQ_API_KEY is not configured.
    """

    api_key = os.getenv("GROQ_API_KEY")
    model = os.getenv("GROQ_MODEL")
    if not api_key:
        raise ValueError("GROQ_API_KEY is not configured.")
    return LLM(model=f"groq/{model}", api_key=api_key, reasoning_effort="low", allowed_openai_params=["reasoning_effort"] )


def _create_manager_agent() -> Agent:
    """Create the manager agent responsible for routing and synthesis.

    Returns:
        CrewAI Agent configured to decide which specialists are needed and to
        combine their outputs into one final conversational answer.
    """

    return Agent(
        role="Orchestration Manager",
        goal=(
            "Read the user's request, decide which specialist agents are truly "
            "needed, avoid unnecessary tool usage, and combine results into "
            "one coherent conversational response"
        ),
        backstory=(
            "You are a careful coordinator who only activates relevant "
            "specialists. A weather-only question should stay with weather, a "
            "news-only question should stay with news, and mixed questions "
            "should combine only the needed experts."
        ),
        llm=_build_llm(),
        verbose=True,
        allow_delegation=True,
    )


def _route_with_manager(manager: Agent, user_query: str) -> list[str]:
    """Ask the manager LLM which specialist agents are needed for a query.

    Args:
        manager: The orchestration manager agent.
        user_query: Original end-user query.

    Returns:
        List of specialist keys chosen from weather, news, and nasa.
    """

    prompt = f"""
You are routing a user query to specialist agents.

Available specialists:
- weather: Use for weather, forecast, climate, temperature, rain, snow, wind, storms, local conditions.
- news: Use for current events, headlines, journalism, latest developments, source discovery.
- nasa: Use for astronomy, space, APOD, asteroids, Mars rovers, Earth imagery from NASA.

Rules:
- Return only JSON.
- JSON schema: {{"agents": ["weather"|"news"|"nasa", ...]}}
- Include only the specialists truly needed.
- Do not include nasa for a pure weather question.
- Do not include news for a pure weather or pure astronomy question unless the query explicitly asks for news.

User query:
{user_query}
""".strip()

    try:
        raw_response = _call_manager_llm(manager, prompt)
    except Exception:
        raw_response = ""

    candidates = _extract_agent_list(raw_response)
    if candidates:
        return candidates
    return _heuristic_route(user_query)


def _call_manager_llm(manager: Agent, prompt: str) -> Any:
    """Call the manager LLM directly and return its raw routing response.

    Args:
        manager: The orchestration manager agent.
        prompt: Routing prompt to send to the LLM.

    Returns:
        Raw LLM output from the manager.

    Raises:
        RuntimeError: If the manager LLM does not expose a supported call API.
        Exception: Propagates underlying LLM call failures such as rate limits.
    """

    llm = manager.llm
    if hasattr(llm, "call"):
        return llm.call(prompt)
    if hasattr(llm, "invoke"):
        return llm.invoke(prompt)
    raise RuntimeError("Manager LLM does not expose a supported call method.")


def _extract_agent_list(raw_response: Any) -> list[str]:
    """Parse a routing JSON response into a normalized agent list.

    Args:
        raw_response: Raw LLM output that should contain JSON.

    Returns:
        Deduplicated list containing only weather, news, and nasa.
    """

    if raw_response is None:
        return []

    if not isinstance(raw_response, str):
        raw_response = str(raw_response)

    raw_response = raw_response.strip()
    if not raw_response:
        return []

    try:
        parsed = json.loads(raw_response)
    except json.JSONDecodeError:
        start = raw_response.find("{")
        end = raw_response.rfind("}")
        if start == -1 or end == -1 or end <= start:
            return []
        try:
            parsed = json.loads(raw_response[start : end + 1])
        except json.JSONDecodeError:
            return []

    agents = parsed.get("agents", []) if isinstance(parsed, dict) else []
    allowed = {"weather", "news", "nasa"}
    normalized: list[str] = []
    for agent_name in agents:
        if agent_name in allowed and agent_name not in normalized:
            normalized.append(agent_name)
    return normalized


def _heuristic_route(user_query: str) -> list[str]:
    """Fallback specialist routing when LLM routing is unavailable.

    Args:
        user_query: Original end-user query.

    Returns:
        Deduplicated list containing only relevant specialist keys.
    """

    query = user_query.lower()
    selected: list[str] = []

    weather_terms = {
        "weather",
        "forecast",
        "temperature",
        "rain",
        "snow",
        "wind",
        "storm",
        "humidity",
        "climate",
        "hot",
        "cold",
        "sunny",
        "cloudy",
    }
    news_terms = {
        "news",
        "headline",
        "headlines",
        "breaking",
        "article",
        "articles",
        "report",
        "reports",
        "journalist",
        "coverage",
        "latest",
        "current events",
    }
    nasa_terms = {
        "nasa",
        "space",
        "astronomy",
        "asteroid",
        "asteroids",
        "mars",
        "rover",
        "apod",
        "planet",
        "earth imagery",
        "satellite",
        "galaxy",
        "cosmos",
    }

    if any(term in query for term in weather_terms):
        selected.append("weather")
    if any(term in query for term in news_terms):
        selected.append("news")
    if any(term in query for term in nasa_terms):
        selected.append("nasa")

    if not selected:
        selected.append("news")
    return selected


def _build_specialist_registry() -> dict[str, Agent]:
    """Instantiate all available specialist agents.

    Returns:
        Mapping from routing key to specialized CrewAI agent instance.
    """

    return {
        "weather": create_weather_agent(),
        "news": create_news_agent(),
        "nasa": create_nasa_agent(),
    }


def _build_specialist_task(agent_key: str, agent: Agent, user_query: str) -> Task:
    """Create a specialist task containing the full original user query.

    Args:
        agent_key: Routing key for the specialist.
        agent: Specialized CrewAI agent assigned to the task.
        user_query: Original end-user query.

    Returns:
        CrewAI task tailored to the selected specialist.
    """

    task_instructions = {
        "weather": (
            "Analyze the weather-related parts of the user query. Use weather "
            "tools when helpful, interpret the data, and produce actionable, "
            "human-friendly insights instead of just raw numbers."
        ),
        "news": (
            "Investigate the news-related parts of the user query. Use news "
            "tools when helpful, identify the most relevant developments, and "
            "summarize them clearly with emphasis on what matters most."
        ),
        "nasa": (
            "Handle the space and astronomy parts of the user query. Use NASA "
            "tools when helpful, explain the findings clearly, and highlight "
            "the most interesting and relevant scientific details. Do not "
            "output chain-of-thought, internal reasoning, or planning text. "
            "If a NASA tool fails, give a short user-facing failure message "
            "instead of meta commentary."
        ),
    }

    return Task(
        description=(
            f"{task_instructions[agent_key]}\n\n"
            f"Original user query:\n{user_query}"
        ),
        expected_output=(
            "A concise but complete specialist response focused only on the "
            "relevant part of the user's request."
        ),
        agent=agent,
    )


def _build_synthesis_task(manager: Agent, user_query: str, tasks: list[Task]) -> Task:
    """Create the manager synthesis task that combines specialist outputs.

    Args:
        manager: Orchestration manager agent.
        user_query: Original end-user query.
        tasks: Specialist tasks whose outputs should be combined.

    Returns:
        CrewAI task assigned to the manager agent for final response synthesis.
    """

    return Task(
        description=(
            "Combine the specialist outputs into one coherent, conversational "
            "final response for the user. Only include domains that were "
            "actually relevant to the query. Avoid mentioning internal routing "
            "or agent orchestration.\n\n"
            f"Original user query:\n{user_query}"
        ),
        expected_output=(
            "One polished final answer that directly addresses the user's "
            "query in natural language."
        ),
        agent=manager,
        context=tasks,
    )


def run_crew(user_query: str) -> str:
    """Run the hierarchical CrewAI workflow for a user query.

    The manager first decides which specialist agents are relevant. Only those
    agents receive tasks, and every task includes the full original user query.
    The manager then synthesizes the specialist outputs into one conversational
    answer.

    Args:
        user_query: Original end-user request.

    Returns:
        Final response string produced by the crew manager.
    """

    manager = _create_manager_agent()
    selected_keys = _route_with_manager(manager, user_query)
    registry = _build_specialist_registry()
    selected_agents = [registry[key] for key in selected_keys if key in registry]

    specialist_tasks = [
        _build_specialist_task(key, registry[key], user_query)
        for key in selected_keys
        if key in registry
    ]
    synthesis_task = _build_synthesis_task(manager, user_query, specialist_tasks)

    crew = Crew(
        agents=selected_agents,
        tasks=[*specialist_tasks, synthesis_task],
        manager_agent=manager,
        process=Process.hierarchical,
        verbose=True,
    )

    result = crew.kickoff()
    return str(result)


def route_query(user_query: str, *, allow_fallback: bool = False) -> list[str]:
    """Route a user query to the relevant specialists using the manager LLM.

    Args:
        user_query: Original end-user request.
        allow_fallback: When True, fall back to heuristic routing if the LLM
            call fails or returns unusable output. When False, propagate LLM
            call failures so integration tests can detect real API issues.

    Returns:
        Deduplicated list of selected specialist keys.

    Raises:
        Exception: Propagates LLM call failures when allow_fallback is False.
    """

    manager = _create_manager_agent()
    if allow_fallback:
        return _route_with_manager(manager, user_query)

    prompt = f"""
You are routing a user query to specialist agents.

Available specialists:
- weather: Use for weather, forecast, climate, temperature, rain, snow, wind, storms, local conditions.
- news: Use for current events, headlines, journalism, latest developments, source discovery.
- nasa: Use for astronomy, space, APOD, asteroids, Mars rovers, Earth imagery from NASA.

Rules:
- Return only JSON.
- JSON schema: {{"agents": ["weather"|"news"|"nasa", ...]}}
- Include only the specialists truly needed.
- Do not include nasa for a pure weather question.
- Do not include news for a pure weather or pure astronomy question unless the query explicitly asks for news.

User query:
{user_query}
""".strip()

    raw_response = _call_manager_llm(manager, prompt)
    candidates = _extract_agent_list(raw_response)
    if candidates:
        return candidates
    return _heuristic_route(user_query)
