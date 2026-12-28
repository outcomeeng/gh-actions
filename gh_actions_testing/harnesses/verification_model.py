"""Run the verification host's step that settles the model of the agent."""

from __future__ import annotations

from pathlib import Path

from gh_actions_testing.harnesses.github_commands import (
    parse_github_file_commands,
    read_file_commands,
)
from gh_actions_testing.harnesses.workflow_steps import (
    read_step_shell,
    run_step_shell,
)

WORKFLOW = "outcomeeng-verification.yml"
STEP_NAME = "Resolve verification model"


def resolve_model(tmp_path: Path, *, agent: str, model: str):
    github_output = tmp_path / "github_output.txt"
    github_output.write_text("", encoding="utf-8")
    step = read_step_shell(WORKFLOW, STEP_NAME)
    result = run_step_shell(
        step,
        {
            "AGENT": agent,
            "MODEL": model,
            "GITHUB_OUTPUT": str(github_output),
        },
    )
    return result, parse_github_file_commands(read_file_commands(github_output))
