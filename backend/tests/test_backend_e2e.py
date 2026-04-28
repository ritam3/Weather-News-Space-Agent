"""End-to-end style backend orchestration test with mocked tool calls."""

from __future__ import annotations

from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any

import pytest

pytest.importorskip("crewai")

from app.crew import crew as crew_module


class FakeTool:
    """Simple fake tool that records calls and returns a fixed payload."""

    def __init__(self, name: str, payload: str) -> None:
        self.name = name
        self.payload = payload
        self.calls: list[dict[str, Any]] = []

    def _run(self, params: dict[str, Any]) -> str:
        """Record the incoming params and return a deterministic payload."""

        self.calls.append(params)
        return self.payload


@dataclass
class FakeAgent:
    """Minimal agent object used by the fake crew implementation."""

    role: str
    tools: list[FakeTool]


class FakeCrew:
    """Fake CrewAI runner that exercises mocked tool calls."""

    def __init__(
        self,
        agents: list[FakeAgent],
        tasks: list[Any],
        manager_agent: Any,
        process: Any,
        verbose: bool,
    ) -> None:
        self.agents = agents
        self.tasks = tasks
        self.manager_agent = manager_agent
        self.process = process
        self.verbose = verbose

    def kickoff(self) -> str:
        """Simulate specialist tool use and manager synthesis."""

        del self.manager_agent, self.process, self.verbose
        specialist_outputs: list[str] = []
        for agent, task in zip(self.agents, self.tasks[:-1], strict=False):
            query = task.description.split("Original user query:\n", maxsplit=1)[1]
            result = agent.tools[0]._run({"query": query})
            specialist_outputs.append(f"{agent.role}: {result}")
        return " | ".join(specialist_outputs)


def test_run_crew_uses_selected_agents_and_mocked_tool_calls(
    monkeypatch,
) -> None:
    """run_crew should create only routed tasks and use the selected tools."""

    weather_tool = FakeTool("weather", "clear skies")
    nasa_tool = FakeTool("nasa", "apod ready")

    monkeypatch.setattr(
        crew_module,
        "_create_manager_agent",
        lambda: SimpleNamespace(llm="fake-manager"),
    )
    monkeypatch.setattr(
        crew_module,
        "_call_manager_llm",
        lambda manager, prompt: '{"agents":["weather","nasa"]}',
    )
    monkeypatch.setattr(
        crew_module,
        "_build_specialist_registry",
        lambda: {
            "weather": FakeAgent("Meteorologist", [weather_tool]),
            "news": FakeAgent("News Analyst", [FakeTool("news", "unused")]),
            "nasa": FakeAgent("Space Scientist", [nasa_tool]),
        },
    )
    monkeypatch.setattr(
        crew_module,
        "Task",
        lambda description, expected_output, agent, context=None: SimpleNamespace(
            description=description,
            expected_output=expected_output,
            agent=agent,
            context=context or [],
        ),
    )
    monkeypatch.setattr(crew_module, "Crew", FakeCrew)

    result = crew_module.run_crew("Will skies be clear for stargazing in Austin tonight?")

    assert "Meteorologist: clear skies" in result
    assert "Space Scientist: apod ready" in result
    assert weather_tool.calls and nasa_tool.calls
    assert "stargazing in Austin tonight" in weather_tool.calls[0]["query"]
