# Testing Guide

This document explains what each test suite in the repository is meant to prove, what it depends on, and how to interpret failures.

The goal is not just to show how to run the tests, but to make it clear what confidence each suite gives you and what it does not cover.

## Test Strategy

The repository uses four layers of testing:

- `mcp-app`: verifies each MCP FastAPI app exposes the expected HTTP contract
- `backend-unit`: verifies backend tool wrappers and one mocked orchestration path
- `smoke`: verifies live services are up and reachable on their public URLs
- `integration`: verifies the real Groq routing logic selects the intended specialist agents

These layers are intentionally different:

- some tests are fast and isolated
- some use mocks to verify wiring
- some require the real services to be running
- some use live third-party APIs and real model calls

## Quick Reference

### Test groups

- `mcp-app`
  Scope: MCP service HTTP contract and tool execution wiring
  External APIs used: no
  Live services required: no
  API keys required: no

- `backend-unit`
  Scope: backend wrapper behavior and one mocked crew orchestration path
  External APIs used: no
  Live services required: no
  API keys required: no
  Extra dependency: `crewai` must be installed or some tests will skip

- `smoke`
  Scope: whether each live service responds on its expected endpoint
  External APIs used: indirectly only if your live services call them during startup, otherwise no
  Live services required: yes
  API keys required: usually yes, if your running services need them

- `integration`
  Scope: real Groq-based specialist routing
  External APIs used: yes, Groq
  Live services required: no, because it tests routing only
  API keys required: yes, `GROQ_API_KEY`
  Extra dependency: `crewai`

## File-Level Test Map

### Backend tests

- [backend/tests/conftest.py](/backend/tests/conftest.py:1)
- [backend/tests/test_tool_wrappers.py](/backend/tests/test_tool_wrappers.py:1)
- [backend/tests/test_backend_e2e.py](/backend/tests/test_backend_e2e.py:1)
- [backend/tests/test_live_smoke.py](/backend/tests/test_live_smoke.py:1)
- [backend/tests/test_groq_routing_integration.py](/backend/tests/test_groq_routing_integration.py:1)

### MCP tests

- [mcp-servers/weather/tests/test_weather_app.py](/mcp-servers/weather/tests/test_weather_app.py:1)
- [mcp-servers/news/tests/test_news_app.py](/mcp-servers/news/tests/test_news_app.py:1)
- [mcp-servers/nasa/tests/test_nasa_app.py](/mcp-servers/nasa/tests/test_nasa_app.py:1)

## Shared Pytest Behavior

### Markers

The repository defines two markers in [pytest.ini](/pytest.ini:1):

- `@pytest.mark.smoke`
  Used for live availability checks
- `@pytest.mark.integration`
  Used for real Groq routing tests

### `backend/tests/conftest.py`

This file adds shared test behavior for backend tests.

What it does:

- adds `backend/` to `sys.path` so tests can import `app.*`
- loads environment variables from:
  - root `.env`
  - `backend/.env`
- automatically sleeps for 10 seconds after each `integration` test
- automatically skips `integration` tests if `GROQ_API_KEY` is missing

Why it exists:

- real routing tests call Groq and should not be fired too quickly
- developers should be able to run the test suite without immediately failing when no Groq key is configured

What it does not do:

- it does not start any services for you
- it does not verify MCP reachability
- it does not load MCP service `.env` files directly

## MCP App Tests

These are the lowest-friction application tests in the repository. They verify each MCP server behaves like a proper HTTP tool service.

They use `fastapi.testclient.TestClient` and fake upstream clients, so they do not call OpenWeather, NewsAPI, or NASA.

### Weather MCP

File:

- [mcp-servers/weather/tests/test_weather_app.py](/mcp-servers/weather/tests/test_weather_app.py:1)

Requirements:

- Python dependencies for the weather MCP server
- no API key required
- no running service required

What is tested:

- `test_weather_health`
  Verifies `GET /health` returns HTTP 200 and the exact payload:
  `{"status": "ok", "service": "weather-mcp"}`

- `test_weather_tools`
  Verifies `GET /tools` returns HTTP 200 and includes at least the expected weather tool names such as `geocode_city` and `get_current_and_forecast`

- `test_weather_execute`
  Replaces the real OpenWeather client with a fake client, then calls:
  `POST /execute` with `{"tool": "geocode_city", "params": {"city_name": "Paris"}}`
  It verifies the endpoint executes successfully and returns normalized latitude data

What this suite proves:

- the weather app boots
- routing and tool registry are wired
- `/execute` can dispatch a tool call
- response formatting is correct for at least one happy-path execution

What it does not prove:

- real OpenWeather credentials work
- all weather tools behave correctly
- error handling for every upstream code path is covered

Typical failure meaning:

- `/health` failure usually means app creation broke
- `/tools` failure usually means the tool registry changed unexpectedly
- `/execute` failure usually means dispatch logic, schema parsing, or response normalization changed

### News MCP

File:

- [mcp-servers/news/tests/test_news_app.py](/mcp-servers/news/tests/test_news_app.py:1)

Requirements:

- Python dependencies for the news MCP server
- no API key required
- no running service required

What is tested:

- `test_news_health`
  Verifies `GET /health` returns HTTP 200 and `{"status": "ok", "service": "news-mcp"}`

- `test_news_tools`
  Verifies `GET /tools` exposes the three public tools:
  `search_news`, `get_top_headlines`, and `get_news_sources`

- `test_news_execute`
  Replaces the real NewsAPI client with a fake client, calls `POST /execute` for `get_top_headlines`, and verifies the returned article payload is surfaced correctly

What this suite proves:

- the News MCP HTTP contract is stable
- the app exposes the expected tool catalog
- execution plumbing works for at least one top-headlines request

What it does not prove:

- real NewsAPI authentication works
- all NewsAPI query validation rules are exercised
- mutual exclusivity edge cases are fully covered here

Typical failure meaning:

- tool-list failures often mean a renamed or removed tool
- execute failures often mean request model, dispatch, or output shape drift

### NASA MCP

File:

- [mcp-servers/nasa/tests/test_nasa_app.py](/mcp-servers/nasa/tests/test_nasa_app.py:1)

Requirements:

- Python dependencies for the NASA MCP server
- no API key required
- no running service required

What is tested:

- `test_nasa_health`
  Verifies `GET /health` returns HTTP 200 and `{"status": "ok", "service": "nasa-mcp"}`

- `test_nasa_tools`
  Verifies `GET /tools` includes expected NASA tool names such as `get_astronomy_picture` and `get_earth_imagery`

- `test_nasa_execute`
  Replaces the real NASA client with a fake client, calls `POST /execute` for `get_astronomy_picture`, and verifies a successful APOD-style payload is returned

What this suite proves:

- the NASA MCP service exposes the expected endpoints
- the tool registry is loaded
- one representative tool executes correctly through the HTTP interface

What it does not prove:

- live NASA API behavior
- date-validation edge cases
- rover or asteroid tool behavior

Typical failure meaning:

- app wiring or tool registration changed
- handler logic stopped returning the expected JSON shape

## Backend Unit And Mocked Orchestration Tests

These tests focus on backend logic without depending on live MCP services or real LLM calls.

### Tool wrapper tests

File:

- [backend/tests/test_tool_wrappers.py](/backend/tests/test_tool_wrappers.py:1)

Requirements:

- backend Python dependencies
- `crewai` must be importable
- no live services required
- no real API keys required

Why `crewai` is required:

- these wrappers subclass CrewAI tool classes, so the test file skips entirely if `crewai` is not installed

What is tested:

- `test_tool_wrapper_returns_env_error_when_url_missing`
  Verifies weather, news, and NASA wrappers fail cleanly when their MCP URL environment variable is absent

- `test_tool_wrapper_returns_json_payload_from_mcp`
  Verifies wrappers pass through a successful MCP JSON response unchanged except for string serialization

- `test_tool_wrapper_handles_timeout`
  Verifies wrappers convert an `httpx.TimeoutException` into a structured error payload rather than crashing

- `test_search_news_uses_default_values_when_optional_fields_are_omitted`
  Verifies the `search_news` wrapper applies runtime defaults when the LLM omits optional fields:
  `language="en"`, `sort_by="publishedAt"`, `page_size=2`, `page=1`
  It also verifies omitted optional fields are not injected unnecessarily

- `test_top_headlines_defaults_country_only_when_sources_are_omitted`
  Verifies `get_top_headlines` defaults `country="us"` only when `sources` is not used
  It also verifies `page_size` and `page` defaults and comma normalization for `sources`

What this suite proves:

- wrappers fail safely when configuration is missing
- wrappers survive timeouts cleanly
- wrappers preserve the MCP response format expected by the rest of the backend
- runtime default handling for strict Groq tool schemas is working

What it does not prove:

- real MCP servers are reachable
- CrewAI itself is orchestrating correctly
- every single wrapper tool has full argument coverage

Typical failure meaning:

- env error failure means required config naming or lookup changed
- timeout failure means exception handling regressed
- defaulting failures mean the Groq-safe schema strategy drifted

### Mocked backend orchestration test

File:

- [backend/tests/test_backend_e2e.py](/backend/tests/test_backend_e2e.py:1)

Requirements:

- backend Python dependencies
- `crewai` import available, or the file skips
- no API keys
- no live services

What is tested:

- `test_run_crew_uses_selected_agents_and_mocked_tool_calls`

This test replaces most of the orchestration stack with fakes:

- fake manager LLM response
- fake specialist registry
- fake `Task`
- fake `Crew`
- fake tools that record calls

The test then runs:

- `run_crew("Will skies be clear for stargazing in Austin tonight?")`

It verifies:

- only the selected specialists are used
- the query text is passed into the generated task description
- the selected tools are actually called
- the final synthesized output includes the weather and NASA results

What this suite proves:

- task creation is dynamic
- the manager-selected specialist list affects actual execution
- specialist tools are invoked with the original query context

What it does not prove:

- real CrewAI behavior
- real Groq routing
- real MCP calls

Typical failure meaning:

- task descriptions changed
- orchestration wiring changed
- selected-agent execution no longer matches the expected flow

## Smoke Tests

Smoke tests are simple live checks. They do not validate business correctness. Their job is only to answer: "is the service up and responding where we think it is?"

File:

- [backend/tests/test_live_smoke.py](/backend/tests/test_live_smoke.py:1)

Requirements:

- the target services must already be running
- reachable URLs must be correct for the environment you run pytest from
- no mocks are used

Default targets:

- frontend: `http://localhost:3000/`
- backend: `http://localhost:8000/health`
- weather: `http://localhost:8001/health`
- news: `http://localhost:8002/health`
- nasa: `http://localhost:8003/health`

Configurable environment variables:

- `FRONTEND_URL`
- `BACKEND_URL`
- `WEATHER_MCP_URL`
- `NEWS_MCP_URL`
- `NASA_MCP_URL`

What is tested:

- `test_live_service_responds`
  Parameterized across all five services
  Sends a real HTTP GET request and expects HTTP 200

What this suite proves:

- the service is listening
- the route is reachable from the current execution environment
- the process did not fail immediately on boot

What it does not prove:

- the service is fully functional internally
- upstream API keys are valid
- routing, agent behavior, or tool semantics are correct

Typical failure meaning:

- `Connection refused`
  Service is not running or port mapping is wrong

- hostname resolution error like `nodename nor servname provided`
  You are probably using Docker-internal hostnames from the host machine

- non-200 status code
  The service is up but unhealthy or misconfigured

## Groq Routing Integration Tests

These are the most behavior-oriented tests in the repository. They use the real manager routing logic against Groq and verify which specialist agents are selected.

File:

- [backend/tests/test_groq_routing_integration.py](/backend/tests/test_groq_routing_integration.py:1)

Requirements:

- backend Python dependencies
- `crewai`
- a valid `GROQ_API_KEY`
- internet access to Groq
- patience for pacing delays

Important note:

These tests only validate routing, not full answer generation.

They call:

- `route_query(user_query, allow_fallback=False)`

That means:

- the real manager LLM is used
- fallback heuristics are disabled
- if routing fails, the test should fail rather than silently using a heuristic path

What is tested:

Six specific routing scenarios:

- `"What's the weather in Paris?"`
  Expected specialists: `{"weather"}`

- `"What are today's top headlines?"`
  Expected specialists: `{"news"}`

- `"Any asteroids approaching Earth this week?"`
  Expected specialists: `{"nasa"}`

- `"Will skies be clear for stargazing in Austin tonight?"`
  Expected specialists: `{"weather"}`

- `"Any news about NASA's latest space missions?"`
  Expected specialists: `{"news", "nasa"}`

- `"Stargazing conditions in Phoenix tonight with space news and today's astronomy picture?"`
  Expected specialists: `{"weather", "news", "nasa"}`

How rate limits are handled:

- if the routing call raises what looks like a `429`
- the test waits 20 seconds
- it retries once
- after that, the error is allowed to fail the test

How pacing is handled:

- `backend/tests/conftest.py` sleeps 10 seconds after each integration test automatically

What this suite proves:

- the live manager prompt is selecting the expected specialist set
- no extra specialists are being chosen for the tested queries
- routing is not empty

What it does not prove:

- specialists produce good final content
- MCP calls work
- final response quality is strong
- tool arguments are valid

Typical failure meaning:

- wrong routed set
  The manager prompt or routing logic changed, or the model interpreted the query differently

- empty routed set
  LLM output parsing or prompt adherence broke

- `429` or rate-limit style errors
  The pacing was still not enough for the current quota or traffic level

- skip due to missing key
  `GROQ_API_KEY` is not configured

## Test Runner Scripts

Two helper scripts organize the suites into repeatable groups.

### `scripts/run_pytest_group.py`

Purpose:

- runs one named group
- captures output
- writes one log file under `test-logs/`

Why a developer would use it:

- to rerun only the failing layer
- to keep logs for a specific suite

### `scripts/run_all_tests.py`

Purpose:

- runs all major groups sequentially
- inserts pauses between groups
- writes summary and failure artifacts

Current group order:

1. `mcp-app`
2. `backend-unit`
3. `smoke`
4. `integration`

Current delays:

- `mcp-app` -> `backend-unit`: 3 seconds
- `backend-unit` -> `smoke`: 3 seconds
- `smoke` -> `integration`: 5 seconds

Why this order makes sense:

- the cheapest and most isolated tests run first
- live checks happen after unit-level confidence exists
- the most expensive and rate-limited tests run last

## Logs And Failure Artifacts

All runner output is written under `test-logs/`.

### Per-group logs

Every grouped run creates one raw log file such as:

- `mcp-app-20260426T000000Z.log`
- `backend-unit-20260426T000000Z.log`

Use these when you need:

- raw pytest output
- traceback details
- exact failing assertions

### Full-run summary

The full runner writes:

- `summary-<timestamp>.json`
- `failures-<timestamp>.txt`

The JSON summary is useful for:

- tooling
- CI parsing
- quick pass/fail overview

The human-readable failure file is useful for:

- seeing which group failed first
- jumping straight to the relevant log file

## Recommended Developer Workflow

### When working on MCP servers

Run:

```bash
python scripts/run_pytest_group.py --group mcp-app
```

Use this when you changed:

- MCP tool registration
- `/execute` behavior
- response models
- FastAPI wiring

### When working on backend tool wrappers or routing logic

Run:

```bash
python scripts/run_pytest_group.py --group backend-unit
```

Use this when you changed:

- `backend/app/tools/*.py`
- `backend/app/crew/crew.py`
- task creation logic
- normalization defaults

### When validating live service startup

Run:

```bash
python scripts/run_pytest_group.py --group smoke
```

Use this when you changed:

- Docker Compose
- service ports
- health endpoints
- hostnames or environment URLs

### When validating live Groq routing behavior

Run:

```bash
python scripts/run_pytest_group.py --group integration
```

Use this when you changed:

- routing prompts
- manager behavior
- specialist selection policy

## Known Limitations

- MCP tests are currently happy-path oriented and do not exhaustively cover every error branch
- smoke tests only check availability, not correctness
- integration tests validate routing only, not full agent output quality
- some backend tests skip entirely when `crewai` is not installed
- live test behavior depends on where pytest is run from, especially when Docker hostnames are involved

## Common Failure Patterns

### MCP tests pass but smoke fails

Meaning:

- the code is probably fine
- the live services are not running or not reachable from your current environment

### Backend unit tests pass but integration fails

Meaning:

- your local wrapper and orchestration logic is stable
- the live model is interpreting the routing prompt differently than expected

### Smoke passes but app behavior is still wrong

Meaning:

- the processes are up
- but business logic, model output, or upstream API behavior may still be wrong

### Integration is flaky

Meaning:

- model behavior is nondeterministic
- rate limits are influencing responses
- your routing expectations may be tighter than the actual live prompt behavior

## Commands

Run the full grouped sequence:

```bash
python scripts/run_all_tests.py
```

Run one group:

```bash
python scripts/run_pytest_group.py --group mcp-app
python scripts/run_pytest_group.py --group backend-unit
python scripts/run_pytest_group.py --group smoke
python scripts/run_pytest_group.py --group integration
```

Run direct pytest commands:

```bash
pytest mcp-servers/weather/tests
pytest mcp-servers/news/tests
pytest mcp-servers/nasa/tests
pytest backend/tests/test_tool_wrappers.py
pytest backend/tests/test_backend_e2e.py
pytest -m smoke
pytest -m integration
```
