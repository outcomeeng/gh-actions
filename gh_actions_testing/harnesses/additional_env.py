"""Run the step that exports the caller's JSON object as environment variables."""

from __future__ import annotations

from gh_actions_testing.harnesses.github_commands import (
    read_file_commands,
)
from gh_actions_testing.harnesses.workflow_steps import (
    read_step_shell,
    run_step_shell,
    step_carriers,
)

STEP_NAME = "Apply additional env"
WORKFLOWS = step_carriers(
    STEP_NAME,
    "claude-code-review.yml",
    "claude.yml",
    "outcomeeng.yml",
)


def apply_additional_env(workflow: str, additional_env: str, tmp_path):
    env_file = tmp_path / "github_env"
    env_file.touch()
    step = read_step_shell(workflow, STEP_NAME)
    result = run_step_shell(
        step,
        {
            "ADDITIONAL_ENV": additional_env,
            "GITHUB_ENV": str(env_file),
        },
        working_directory=tmp_path,
    )
    return result, read_file_commands(env_file)
