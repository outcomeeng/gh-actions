"""Run the step that compares the caller's workflow file across three commits."""

from __future__ import annotations

import os
from collections.abc import Mapping

from gh_actions_testing.generators.caller_files import (
    CALLER_PATH,
    HEAD_SHA,
    REPO,
    VALID_SKILL_SHA,
    WORKFLOW_SHA,
)
from gh_actions_testing.harnesses.gh_stub import (
    GhEndpoint,
    GhRoute,
    read_gh_calls,
    read_unmatched_gh_calls,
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

STEP_NAME = "Compare caller workflow file to default branch"
REVIEW = "claude-code-review.yml"
HOST = "outcomeeng-verification.yml"
KNOWN = (REVIEW, HOST)
WORKFLOWS = step_carriers(STEP_NAME, *KNOWN)


def compare_caller(
    workflow: str,
    tmp_path,
    routes: Mapping[tuple[str | GhEndpoint, str | None], GhRoute],
    *,
    allow_branch_preview: str = "false",
    head_repo: str = REPO,
    base_repo: str = REPO,
    skill_ref: str = VALID_SKILL_SHA,
    head_sha: str = HEAD_SHA,
    workflow_sha: str = WORKFLOW_SHA,
    workflow_ref: str = f"{REPO}/{CALLER_PATH}@refs/pull/42/merge",
):
    if workflow not in KNOWN:
        raise LookupError(f"{workflow}: say here which inputs its step reads")
    bin_dir, call_log = stage_gh_api_stub(tmp_path, routes)
    output_file = tmp_path / "github_output"
    output_file.touch()

    step = read_step_shell(workflow, STEP_NAME)
    env = {
        "PATH": f"{bin_dir}:{os.environ.get('PATH', '')}",
        "GH_TOKEN": "test-token",
        "REPO": REPO,
        "WORKFLOW_REF": workflow_ref,
        "HEAD_SHA": head_sha,
        "WORKFLOW_SHA": workflow_sha,
        "GITHUB_OUTPUT": str(output_file),
    }
    if workflow == HOST:
        env.update(
            {
                "HEAD_REPO": head_repo,
                "BASE_REPO": base_repo,
                "ALLOW_BRANCH_PREVIEW": allow_branch_preview,
                "SKILL_REF": skill_ref,
            }
        )

    result = run_step_shell(step, env, working_directory=tmp_path)
    unmatched = read_unmatched_gh_calls(tmp_path)
    outputs = parse_github_file_commands(read_file_commands(output_file))
    return result, outputs, read_gh_calls(call_log), unmatched
