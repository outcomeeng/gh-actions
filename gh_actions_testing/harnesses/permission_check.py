"""Run the steps that ask GitHub for a login's permission on the repository."""

from __future__ import annotations

import os
import re

from gh_actions_testing.harnesses.gh_stub import (
    GhRoute,
    read_gh_calls,
    stage_gh_api_stub,
)
from gh_actions_testing.harnesses.github_commands import (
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


def without_notice_wording(body: str) -> str:
    """Normalize log/notice wording differences between PR-author permission checks."""
    normalized = re.sub(
        r"skipping (?:review|verification)(?: \([^)]*\))?",
        "skipping <surface>",
        body,
    )
    return re.sub(
        r"(?: — review|; verification) authorized",
        "<surface> authorized",
        normalized,
    )


def check_permission(
    workflow: str,
    step_name: str,
    identity_var: str,
    identity_value: str,
    tmp_path,
    routes: dict[tuple[str, str | None], GhRoute],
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
    outputs = parse_github_file_commands(read_file_commands(output_file))
    return result, outputs, read_gh_calls(call_log)
