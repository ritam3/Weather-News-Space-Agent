"""Run all project test suites sequentially with delays and failure logging."""

from __future__ import annotations

import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[1]
LOG_DIR = ROOT_DIR / "test-logs"
HELPER_SCRIPT = ROOT_DIR / "scripts" / "run_pytest_group.py"

TEST_SEQUENCE = [
    ("mcp-app", 3),
    ("backend-unit", 3),
    ("smoke", 5),
    ("integration", 0),
]


def run_group(group_name: str) -> dict[str, object]:
    """Run one named test group through the helper script.

    Args:
        group_name: Group name declared in the helper script.

    Returns:
        Parsed JSON result containing exit code and log path.
    """

    completed = subprocess.run(
        [sys.executable, str(HELPER_SCRIPT), "--group", group_name],
        cwd=ROOT_DIR,
        capture_output=True,
        text=True,
        check=False,
    )

    output = completed.stdout.strip().splitlines()
    parsed: dict[str, object]
    if output:
        parsed = json.loads(output[-1])
    else:
        parsed = {
            "group": group_name,
            "command": [],
            "exit_code": completed.returncode,
            "log_file": "",
        }

    if completed.stderr.strip():
        parsed["stderr"] = completed.stderr.strip()
    if completed.returncode and not parsed.get("exit_code"):
        parsed["exit_code"] = completed.returncode
    return parsed


def write_summary(results: list[dict[str, object]]) -> tuple[Path, Path]:
    """Write machine-readable and human-readable test summaries.

    Args:
        results: Per-group execution results.

    Returns:
        Tuple of JSON summary path and failure summary path.
    """

    LOG_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    json_path = LOG_DIR / f"summary-{timestamp}.json"
    text_path = LOG_DIR / f"failures-{timestamp}.txt"

    payload = {
        "timestamp": timestamp,
        "results": results,
    }
    json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    failed = [result for result in results if int(result.get("exit_code", 1)) != 0]
    lines = [
        f"Test run timestamp: {timestamp}",
        f"Total groups: {len(results)}",
        f"Failed groups: {len(failed)}",
        "",
    ]

    if not failed:
        lines.append("All test groups passed.")
    else:
        lines.append("Failed groups:")
        for result in failed:
            lines.append(f"- Group: {result['group']}")
            lines.append(f"  Exit code: {result['exit_code']}")
            lines.append(f"  Log file: {result['log_file']}")
            if result.get("stderr"):
                lines.append(f"  Stderr: {result['stderr']}")
            lines.append("")

    text_path.write_text("\n".join(lines), encoding="utf-8")
    return json_path, text_path


def main() -> int:
    """Run all test groups in order with configured delays between groups."""

    LOG_DIR.mkdir(parents=True, exist_ok=True)
    results: list[dict[str, object]] = []

    for index, (group_name, delay_seconds) in enumerate(TEST_SEQUENCE):
        result = run_group(group_name)
        results.append(result)

        is_last = index == len(TEST_SEQUENCE) - 1
        if not is_last and delay_seconds > 0:
            time.sleep(delay_seconds)

    json_path, text_path = write_summary(results)

    print(f"JSON summary: {json_path.relative_to(ROOT_DIR)}")
    print(f"Failure summary: {text_path.relative_to(ROOT_DIR)}")

    failed = any(int(result.get("exit_code", 1)) != 0 for result in results)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
