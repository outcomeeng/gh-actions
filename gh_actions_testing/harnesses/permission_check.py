"""Run the steps that ask GitHub for a login's permission on the repository."""

from __future__ import annotations

import os
from collections.abc import Mapping

from gh_actions_testing.harnesses.gh_stub import (
    GhEndpoint,
    GhRoute,
    read_gh_calls,
    read_unmatched_gh_calls,
    stage_gh_api_stub,
)
from gh_actions_testing.harnesses.github_commands import (
    parse_github_file_command_records,
    parse_github_file_commands,
    read_file_commands,
)
from gh_actions_testing.harnesses.workflow_steps import (
    read_step_shell,
    run_step_shell,
    step_carriers,
)

MENTION_STEP = "Check actor permission"
PR_AUTHOR_STEP = "Check PR author permission"
MENTION_WORKFLOWS = step_carriers(MENTION_STEP, "claude.yml", "outcomeeng.yml")
PR_AUTHOR_WORKFLOWS = step_carriers(
    PR_AUTHOR_STEP, "claude-code-review.yml", "outcomeeng-verification.yml"
)

# Each step with the variable that holds the login it asks for.
ALL_CASES = [
    *((workflow, MENTION_STEP, "ACTOR") for workflow in MENTION_WORKFLOWS),
    *((workflow, PR_AUTHOR_STEP, "PR_AUTHOR") for workflow in PR_AUTHOR_WORKFLOWS),
]


def check_permission(
    workflow: str,
    step_name: str,
    identity_var: str,
    identity_value: str,
    tmp_path,
    routes: Mapping[tuple[str | GhEndpoint, str | None], GhRoute],
):
    repo = "acme/widget"
    bin_dir, call_log = stage_gh_api_stub(tmp_path, routes)
    output_file = tmp_path / "github_output"
    output_file.touch()

    step = read_step_shell(workflow, step_name)
    env = {
        "PATH": f"{bin_dir}:{os.environ.get('PATH', '')}",
        "GH_TOKEN": "test-token",
        "REPO": repo,
        identity_var: identity_value,
        "GITHUB_OUTPUT": str(output_file),
    }
    result = run_step_shell(step, env, working_directory=tmp_path)
    unmatched = read_unmatched_gh_calls(tmp_path)
    assert not unmatched, f"{workflow}: unmatched gh api call(s): {unmatched!r}"
    raw = read_file_commands(output_file)
    outputs = parse_github_file_commands(raw)
    records = parse_github_file_command_records(raw)
    return result, outputs, records, read_gh_calls(call_log)
