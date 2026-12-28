"""Compliance evidence: collaborator permission checks agree across workflows.

Mention workflows (`claude.yml`, `outcomeeng.yml`) share `Check actor permission`
byte-for-byte, while pull-request workflows (`claude-code-review.yml`,
`outcomeeng-verification.yml`) share `Check PR author permission` differing only
in notice wording. Extracted-shell execution with a mocked `gh` CLI proves all
four fail closed on low/missing permissions, empty identities, and 404 responses,
emit `authorized=true` only for `admin`/`maintain`/`write`, and propagate
non-404 API errors without authorizing.
"""

from __future__ import annotations

import os
import re

import pytest

from gh_actions_testing.harnesses.gh_stub import (
    GhRoute,
    http_error,
    read_gh_calls,
    stage_gh_api_stub,
)
from gh_actions_testing.harnesses.github_commands import (
    parse_github_file_commands,
    read_file_commands,
)
from gh_actions_testing.harnesses.near_values import near_values
from gh_actions_testing.harnesses.workflow_steps import (
    drifted_copies,
    read_step_shell,
    run_step_shell,
    workflows_carrying_step,
)

MENTION_STEP = "Check actor permission"
PR_AUTHOR_STEP = "Check PR author permission"

MENTION_WORKFLOWS = workflows_carrying_step(MENTION_STEP)
PR_AUTHOR_WORKFLOWS = workflows_carrying_step(PR_AUTHOR_STEP)

ALL_CASES = [
    *((workflow, MENTION_STEP, "ACTOR") for workflow in MENTION_WORKFLOWS),
    *((workflow, PR_AUTHOR_STEP, "PR_AUTHOR") for workflow in PR_AUTHOR_WORKFLOWS),
]

AUTHORIZED_PERMISSIONS = ("admin", "maintain", "write")
UNAUTHORIZED_PERMISSIONS = ("read", "triage", "none", "")


def _normalize_pr_author_messages(body: str) -> str:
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


def _run_permission_check(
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


def test_steps_are_carried_by_expected_workflows() -> None:
    """Each permission check step is carried by its expected workflow pair."""
    assert MENTION_WORKFLOWS == ["claude.yml", "outcomeeng.yml"]
    assert PR_AUTHOR_WORKFLOWS == [
        "claude-code-review.yml",
        "outcomeeng-verification.yml",
    ]


def test_mention_pair_is_byte_identical() -> None:
    """Mention workflows carry byte-identical copies of `Check actor permission`."""
    drifted = drifted_copies(MENTION_STEP, MENTION_WORKFLOWS)

    assert not drifted, f"mention permission check drifted in {drifted}"


def test_pr_author_pair_agrees_except_for_notice_wording() -> None:
    """PR-author permission checks share identical logic differing only in wording."""
    bodies = [
        _normalize_pr_author_messages(read_step_shell(workflow, PR_AUTHOR_STEP).body)
        for workflow in PR_AUTHOR_WORKFLOWS
    ]

    assert bodies[0] == bodies[1], (
        "PR-author permission gating diverged beyond notice/log wording"
    )


@pytest.mark.parametrize("permission", AUTHORIZED_PERMISSIONS)
@pytest.mark.parametrize(("workflow", "step_name", "identity_var"), ALL_CASES)
def test_authorized_permissions_emit_true(
    workflow: str,
    step_name: str,
    identity_var: str,
    permission: str,
    tmp_path,
) -> None:
    """`admin`, `maintain`, and `write` authorize the run with exit `0`."""
    actor = "maintainer"
    routes = {
        (f"repos/acme/widget/collaborators/{actor}/permission", ".permission"): GhRoute(
            returncode=0,
            stdout=f"{permission}\n",
        )
    }

    result, outputs, calls = _run_permission_check(
        workflow, step_name, identity_var, actor, tmp_path, routes
    )

    assert result.returncode == 0, f"{workflow}: failed for {permission}\n{result.stderr}"
    assert outputs.get("authorized") == "true"
    assert "::notice::" not in result.stdout
    assert calls == [
        [
            "api",
            f"repos/acme/widget/collaborators/{actor}/permission",
            "--jq",
            ".permission",
        ]
    ]


@pytest.mark.parametrize("permission", UNAUTHORIZED_PERMISSIONS)
@pytest.mark.parametrize(("workflow", "step_name", "identity_var"), ALL_CASES)
def test_insufficient_or_empty_permissions_emit_notice_and_false(
    workflow: str,
    step_name: str,
    identity_var: str,
    permission: str,
    tmp_path,
) -> None:
    """`read`, `triage`, `none`, and empty permissions skip with a notice and `authorized=false`."""
    actor = "reader"
    routes = {
        (f"repos/acme/widget/collaborators/{actor}/permission", ".permission"): GhRoute(
            returncode=0,
            stdout=f"{permission}\n" if permission else "",
        )
    }

    result, outputs, _ = _run_permission_check(
        workflow, step_name, identity_var, actor, tmp_path, routes
    )

    assert result.returncode == 0, f"{workflow}: failed for {permission!r}\n{result.stderr}"
    assert outputs.get("authorized") == "false"
    assert "::notice::" in result.stdout


@pytest.mark.parametrize(
    "permission",
    [
        # `gh` ends its answer with a line feed, so one more cannot be told apart.
        *(
            near
            for word in AUTHORIZED_PERMISSIONS
            for near in near_values(word, without=("line-feed-after",)).values()
        ),
        "true",
        "null",
        '["admin"]',
    ],
    ids=repr,
)
@pytest.mark.parametrize(
    ("workflow", "step_name", "identity_var"),
    [ALL_CASES[0], ALL_CASES[-1]],
)
def test_word_that_only_resembles_a_permission_is_refused(
    workflow: str,
    step_name: str,
    identity_var: str,
    permission: str,
    tmp_path,
) -> None:
    """One workflow of each pair; the other one carries the same shell."""
    routes = {
        ("repos/acme/widget/collaborators/reader/permission", ".permission"): GhRoute(
            returncode=0, stdout=f"{permission}\n"
        )
    }

    result, outputs, _ = _run_permission_check(
        workflow, step_name, identity_var, "reader", tmp_path, routes
    )

    assert result.returncode == 0, result.stderr
    assert outputs == {"authorized": "false"}
    assert "::notice::" in result.stdout


@pytest.mark.parametrize(("workflow", "step_name", "identity_var"), ALL_CASES)
def test_empty_identity_emits_notice_and_false_without_api_call(
    workflow: str, step_name: str, identity_var: str, tmp_path
) -> None:
    """An empty `ACTOR` or `PR_AUTHOR` skips with a notice and `authorized=false`."""
    result, outputs, calls = _run_permission_check(
        workflow, step_name, identity_var, "", tmp_path, routes={}
    )

    assert result.returncode == 0, f"{workflow}: failed on empty {identity_var}\n{result.stderr}"
    assert outputs.get("authorized") == "false"
    assert "::notice::" in result.stdout
    assert calls == []


@pytest.mark.parametrize(("workflow", "step_name", "identity_var"), ALL_CASES)
def test_not_found_404_emits_notice_and_false(
    workflow: str, step_name: str, identity_var: str, tmp_path
) -> None:
    """A 404 `Not Found` collaborator lookup fails closed as `authorized=false` with notice."""
    actor = "outsider"
    routes = {
        (f"repos/acme/widget/collaborators/{actor}/permission", ".permission"): (
            http_error("Not Found", 404)
        )
    }

    result, outputs, _ = _run_permission_check(
        workflow, step_name, identity_var, actor, tmp_path, routes
    )

    assert result.returncode == 0, f"{workflow}: failed on 404\n{result.stderr}"
    assert outputs.get("authorized") == "false"
    assert "::notice::" in result.stdout


@pytest.mark.parametrize(
    "error",
    [
        http_error("Internal Server Error", 500),
        http_error("Resource not accessible by integration", 403),
        http_error("API rate limit exceeded", 403),
        http_error("Bad credentials", 401),
        GhRoute(returncode=1, stderr="error connecting to api.github.com\n"),
        GhRoute(returncode=4, stderr="To get started with GitHub CLI, please run:\n"),
        http_error("Upstream Not Found", 502),
    ],
    ids=[
        "server-error",
        "forbidden",
        "rate-limit",
        "bad-token",
        "no-connection",
        "no-sign-in",
        "not-found-in-another-error",
    ],
)
@pytest.mark.parametrize(("workflow", "step_name", "identity_var"), ALL_CASES)
def test_non_404_api_errors_exit_nonzero_without_authorizing(
    workflow: str,
    step_name: str,
    identity_var: str,
    error: GhRoute,
    tmp_path,
) -> None:
    """Any non-404 `gh api` error fails the step without emitting `authorized=true`."""
    actor = "someone"
    routes = {
        (f"repos/acme/widget/collaborators/{actor}/permission", ".permission"): error
    }

    result, outputs, _ = _run_permission_check(
        workflow, step_name, identity_var, actor, tmp_path, routes
    )

    assert result.returncode == error.returncode
    assert outputs == {}
    assert error.stderr.strip() in result.stderr


@pytest.mark.parametrize(("workflow", "step_name", "identity_var"), ALL_CASES)
def test_unknown_login_is_never_authorized(
    workflow: str, step_name: str, identity_var: str, tmp_path
) -> None:
    """GitHub answers a login it does not know with a 404 of another wording."""
    actor = "nobody"
    routes = {
        (f"repos/acme/widget/collaborators/{actor}/permission", ".permission"): (
            http_error(f"{actor} is not a user", 404)
        )
    }

    _, outputs, _ = _run_permission_check(
        workflow, step_name, identity_var, actor, tmp_path, routes
    )

    assert outputs.get("authorized") != "true"
