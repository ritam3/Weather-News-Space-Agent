"""Lean real-Groq integration tests for specialist routing."""

from __future__ import annotations

import time

import pytest

pytest.importorskip("crewai")

from app.crew.crew import route_query


TEST_CASES = [
    (
        "What's the weather in Paris?",
        {"weather"},
    ),
    (
        "What are today's top headlines?",
        {"news"},
    ),
    (
        "Any asteroids approaching Earth this week?",
        {"nasa"},
    ),
    (
        "Will skies be clear for stargazing in Austin tonight?",
        {"weather"},
    ),
    (
        "Any news about NASA's latest space missions?",
        {"news", "nasa"},
    ),
    (
        "Stargazing conditions in Phoenix tonight with space news and today's astronomy picture?",
        {"weather", "news", "nasa"},
    ),
]


def _is_rate_limit_error(error: Exception) -> bool:
    """Detect whether an exception looks like a Groq rate-limit response.

    Args:
        error: Exception raised by the live routing call.

    Returns:
        True when the error text suggests an HTTP 429 or rate limit issue.
    """

    message = str(error).lower()
    return "429" in message or "rate limit" in message or "too many requests" in message


def _route_with_one_retry(user_query: str) -> list[str]:
    """Route a query through the real Groq manager with one 429 retry.

    Args:
        user_query: Query to route to specialist agents.

    Returns:
        List of routed agent keys.

    Raises:
        Exception: Re-raises the last routing exception after one retry.
    """

    try:
        return route_query(user_query, allow_fallback=False)
    except Exception as error:
        if not _is_rate_limit_error(error):
            raise
        time.sleep(20)
        return route_query(user_query, allow_fallback=False)


@pytest.mark.integration
@pytest.mark.parametrize(("user_query", "expected_agents"), TEST_CASES)
def test_groq_manager_routes_to_expected_specialists(
    user_query: str,
    expected_agents: set[str],
) -> None:
    """Verify Groq routing selects only the intended specialist agents.

    Args:
        user_query: Real user-style query routed through the manager LLM.
        expected_agents: Exact set of specialist agent keys expected for the
            query.
    """

    routed_agents = _route_with_one_retry(user_query)

    assert routed_agents, "Routing result should not be empty."
    assert set(routed_agents) == expected_agents
