"""Harness: the pull-request comment the verification host posts for a Review run.

The comment is written by the host's own steps: their inline shell is read out of
the workflow and executed, so the evidence follows an edit to the comment rather
than a copy of it. Two commands those steps call stand in for a live one: `spx`
prints a rendered run the case supplies, and `gh` keeps the comment instead of
posting it.

The rendered runs are inert fixtures: the output of `spx verification run render`
for runs sealed with spx 0.11.0 over a two-file example repository, with a
placeholder in place of each run's token.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from gh_actions.review_findings import Comment
from gh_actions_testing.harnesses.workflow_steps import (
    RUN_SHELL,
    fixture_path,
    read_step_shell,
    run_step_shell,
)

HOST_WORKFLOW = "outcomeeng-verification.yml"
RESOLVE_STEP = "Resolve sealed review run"
POST_STEP = "Post review verdict to the pull request"

# The login REST reports for a comment posted with a workflow's `github.token`.
WORKFLOW_TOKEN_LOGIN = "github-actions[bot]"

# Longer than the comment the host is willing to post.
OVERFLOWING_BODY = "x" * 70_000

SPX_STAND_IN = f'#!{RUN_SHELL}\ncat "$RENDERED_RUN"\n'
GH_STAND_IN = f'#!{RUN_SHELL}\ncp "${{@: -1}}" "$POSTED_COMMENT"\n'


def rendered_run(name: str) -> dict[str, Any]:
    """Load one rendered Review run from the fixtures home by name."""
    return json.loads(fixture_path(name).read_text(encoding="utf-8"))


def overflowing(run: dict[str, Any]) -> dict[str, Any]:
    """Return the run with findings too long for a comment to hold."""
    padded = json.loads(json.dumps(run))
    for group in padded["findings"].values():
        for entry in group:
            entry["payload"]["body"] += OVERFLOWING_BODY
    return padded


def posted_body(run: dict[str, Any], workspace: Path) -> str:
    """Run the host's steps over a rendered run and return the comment they post.

    `workspace` is an empty directory of the case's own. Raises RuntimeError when
    a step rejects the run, so a case never reads a comment the host did not post.
    """
    commands = workspace / "bin"
    commands.mkdir(parents=True)
    for name, script in (("spx", SPX_STAND_IN), ("gh", GH_STAND_IN)):
        command = commands / name
        command.write_text(script, encoding="utf-8")
        command.chmod(0o755)

    rendered = workspace / "rendered.json"
    rendered.write_text(json.dumps(run), encoding="utf-8")
    agent_output = workspace / "outcomeeng-verification-output.txt"
    agent_output.write_text(f"{run['runToken']}\n", encoding="utf-8")
    step_output = workspace / "step-output"
    comment = workspace / "comment.md"
    path = f"{commands}{os.pathsep}{os.environ['PATH']}"

    _run(
        RESOLVE_STEP,
        {
            "PATH": path,
            "RUNNER_TEMP": str(workspace),
            "GITHUB_OUTPUT": str(step_output),
            "BASE_REF": "a" * 40,
            "HEAD_REF": "b" * 40,
            "RENDERED_RUN": str(rendered),
        },
    )
    outputs = dict(
        line.split("=", 1)
        for line in step_output.read_text(encoding="utf-8").split("\n")
        if line
    )
    _run(
        POST_STEP,
        {
            "PATH": path,
            "RUNNER_TEMP": str(workspace),
            "GITHUB_SERVER_URL": "https://github.com",
            "GITHUB_REPOSITORY": "owner/repo",
            "GITHUB_RUN_ID": "1",
            "SPX_VERDICT_SINK": "pull-request",
            "SPX_VERDICT_REPO": "owner/repo",
            "SPX_VERDICT_PR": "7",
            "SPX_VERDICT_TOKEN": "",
            "SCOPE": outputs["scope"],
            "VERDICT": outputs["verdict"],
            "POSTED_COMMENT": str(comment),
        },
    )
    return comment.read_text(encoding="utf-8")


def posted_comment(
    body: str, *, id: int = 1, login: str = WORKFLOW_TOKEN_LOGIN
) -> Comment:
    """Build one ``Comment`` around a posted body, by default from the host."""
    return Comment(id=id, created_at="t", url="u", login=login, body=body)


def _run(step_name: str, environment: dict[str, str]) -> None:
    result = run_step_shell(read_step_shell(HOST_WORKFLOW, step_name), environment)
    if result.returncode != 0:
        raise RuntimeError(f"{step_name} failed: {result.stdout}{result.stderr}")
