"""Pytest configuration for backend integration tests."""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import pytest
from dotenv import load_dotenv


ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT_DIR / "backend"

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

load_dotenv(ROOT_DIR / ".env")
load_dotenv(BACKEND_DIR / ".env")


@pytest.fixture(autouse=True)
def pause_between_integration_tests(request: pytest.FixtureRequest) -> None:
    """Pause after each integration test to reduce rate-limit pressure.

    Args:
        request: Pytest request object for the current test item.
    """

    yield
    if request.node.get_closest_marker("integration"):
        time.sleep(10)


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Skip integration tests automatically when GROQ_API_KEY is unavailable.

    Args:
        config: Active pytest configuration.
        items: Collected pytest items to optionally mark as skipped.
    """

    del config
    if os.getenv("GROQ_API_KEY"):
        return

    skip_marker = pytest.mark.skip(reason="GROQ_API_KEY not found in .env.")
    for item in items:
        if item.get_closest_marker("integration"):
            item.add_marker(skip_marker)
