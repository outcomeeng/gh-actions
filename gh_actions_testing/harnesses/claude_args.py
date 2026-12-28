"""Run the step that composes the arguments of the agent."""

from __future__ import annotations

from gh_actions_testing.harnesses.github_commands import (
    parse_heredoc_records,
    read_file_commands,
)
from gh_actions_testing.harnesses.workflow_steps import (
    read_step_shell,
    run_step_shell,
    step_carriers,
)

STEP_NAME = "Compose claude_args"
REVIEW_WORKFLOW = "claude-code-review.yml"
WORKFLOWS = step_carriers(
    STEP_NAME,
    "claude-code-review.yml",
    "claude.yml",
    "outcomeeng.yml",
)
MENTION_WORKFLOWS = [name for name in WORKFLOWS if name != REVIEW_WORKFLOW]


def compose_claude_args(
    workflow: str,
    tmp_path,
    *,
    model: str = "",
    extra_args: str = "",
    append_allow_list: str = "",
    override_allow_list: str = "",
):
    output_file = tmp_path / "github_output"
    output_file.touch()
    step = read_step_shell(workflow, STEP_NAME)

    env = {
        "MODEL": model,
        "EXTRA_ARGS": extra_args,
        "GITHUB_OUTPUT": str(output_file),
    }
    if workflow == REVIEW_WORKFLOW:
        env.update(
            {
                "BASELINE_ALLOW_LIST": step.env["BASELINE_ALLOW_LIST"],
                "APPEND_ALLOW_LIST": append_allow_list,
                "OVERRIDE_ALLOW_LIST": override_allow_list,
            }
        )

    result = run_step_shell(step, env, working_directory=tmp_path)
    outputs = parse_heredoc_records(read_file_commands(output_file))
    return result, outputs, step
