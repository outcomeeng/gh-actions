"""Run the step that reads the execution record of an agent run."""

from __future__ import annotations

import functools
import json
import tempfile
from pathlib import Path

from gh_actions_testing.harnesses.github_commands import workflow_command_lines
from gh_actions_testing.harnesses.workflow_steps import (
    fixture_path,
    read_step_shell,
    run_step_shell,
    step_carriers,
)

STEP_NAME = "Verify the agent run completed"
WORKFLOWS = step_carriers(
    STEP_NAME,
    "claude-code-review.yml",
    "claude.yml",
    "outcomeeng.yml",
)

WORKFLOW_COMMAND_PAYLOADS = [
    "x\n::notice::injected",
    "x\n  ::warning::injected",
    "x\r::error::injected",
    "x\r  ::warning::injected",
    "##[error]injected",
    "###[error]injected",
    "prefix ##[add-mask]secret",
    "prefix ###[add-mask]secret",
    "x\n##[warning]injected",
]


def verify_agent_run(workflow: str, execution_file: str | None):
    """Run the step on this record path, or without the variable for None."""
    step = read_step_shell(workflow, STEP_NAME)
    environment = {} if execution_file is None else {"EXECUTION_FILE": execution_file}
    return run_step_shell(step, environment)


@functools.lru_cache(maxsize=None)
def _canonical_errors_for_body(
    workflow: str, _body: str
) -> dict[str, tuple[str, ...]]:
    with tempfile.TemporaryDirectory() as raw_dir:
        work_dir = Path(raw_dir)
        reported_path = work_dir / "reported.json"
        reported_path.write_text(
            json.dumps(
                [
                    {
                        "type": "result",
                        "subtype": "error_during_execution",
                        "is_error": True,
                        "num_turns": 2,
                        "total_cost_usd": 0.05,
                    }
                ]
            ),
            encoding="utf-8",
        )
        early_path = work_dir / "early.json"
        early_path.write_text(
            json.dumps(
                [
                    {
                        "type": "result",
                        "subtype": "error_during_execution",
                        "is_error": True,
                        "num_turns": 1,
                        "total_cost_usd": 0,
                    }
                ]
            ),
            encoding="utf-8",
        )
        cases = {
            "no_record": str(work_dir / "missing.json"),
            "not_array": str(fixture_path("execution_truncated.json")),
            "no_result": str(fixture_path("execution_no_result.json")),
            "reported_error": str(reported_path),
            "early_rejection": str(early_path),
        }
        return {
            name: tuple(
                workflow_command_lines(verify_agent_run(workflow, path).stderr, "error")
            )
            for name, path in cases.items()
        }


def canonical_outcome_errors(workflow: str, _work_dir: Path | None = None) -> dict[str, list[str]]:
    """Observe the `::error::` lines emitted for each canonical rejection category."""
    body = read_step_shell(workflow, STEP_NAME).body
    cached = _canonical_errors_for_body(workflow, body)
    return {name: list(lines) for name, lines in cached.items()}
