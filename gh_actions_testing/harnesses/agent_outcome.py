"""Run the step that reads the execution record of an agent run."""

from __future__ import annotations

from gh_actions_testing.harnesses.workflow_steps import (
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


def verify_agent_run(workflow: str, execution_file: str | None):
    """Run the step on this record path, or without the variable for None."""
    step = read_step_shell(workflow, STEP_NAME)
    environment = {} if execution_file is None else {"EXECUTION_FILE": execution_file}
    return run_step_shell(step, environment)
