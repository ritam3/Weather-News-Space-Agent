"""Run a single pytest group and capture its output to a log file."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[1]
LOG_DIR = ROOT_DIR / "test-logs"


GROUPS: dict[str, list[str]] = {
    "mcp-app": [
        "pytest",
        "mcp-servers/weather/tests/test_weather_app.py",
        "mcp-servers/news/tests/test_news_app.py",
        "mcp-servers/nasa/tests/test_nasa_app.py",
    ],
    "backend-unit": [
        "pytest",
        "backend/tests/test_tool_wrappers.py",
        "backend/tests/test_backend_e2e.py",
    ],
    "smoke": [
        "pytest",
        "-m",
        "smoke",
        "backend/tests/test_live_smoke.py",
    ],
    "integration": [
        "pytest",
        "-m",
        "integration",
        "backend/tests/test_groq_routing_integration.py",
    ],
}


def parse_args() -> argparse.Namespace:
    """Parse CLI arguments for a single test group run."""

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--group",
        required=True,
        choices=sorted(GROUPS),
        help="Named pytest group to execute.",
    )
    parser.add_argument(
        "--log-dir",
        default=str(LOG_DIR),
        help="Directory where stdout/stderr logs should be written.",
    )
    return parser.parse_args()


def main() -> int:
    """Execute one pytest group, write logs, and emit a JSON summary."""

    args = parse_args()
    log_dir = Path(args.log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    log_file = log_dir / f"{args.group}-{timestamp}.log"
    command = GROUPS[args.group]

    with log_file.open("w", encoding="utf-8") as handle:
        handle.write(f"Group: {args.group}\n")
        handle.write(f"Timestamp: {timestamp}\n")
        handle.write(f"Command: {' '.join(command)}\n\n")
        handle.flush()

        completed = subprocess.run(
            command,
            cwd=ROOT_DIR,
            stdout=handle,
            stderr=subprocess.STDOUT,
            text=True,
            check=False,
        )

    result = {
        "group": args.group,
        "command": command,
        "exit_code": completed.returncode,
        "log_file": str(log_file.relative_to(ROOT_DIR)),
    }
    print(json.dumps(result))
    return completed.returncode


if __name__ == "__main__":
    sys.exit(main())
