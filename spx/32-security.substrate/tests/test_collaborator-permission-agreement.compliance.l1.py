"""Compliance evidence: collaborator permission checks agree across workflows.

Mention workflows (`claude.yml`, `outcomeeng.yml`) hold `Check actor permission`,
and pull-request workflows (`claude-code-review.yml`,
`outcomeeng-verification.yml`) hold `Check PR author permission`. Extracted-shell
execution with a mocked `gh` CLI proves all four fail closed on low/missing
permissions, empty identities, and HTTP 404 responses (whatever their message),
emit `authorized=true` only for `admin`/`maintain`/`write`, and propagate
non-404 API errors without authorizing.
"""

from __future__ import annotations

import pytest

from gh_actions_testing.generators.near_values import near_values
from gh_actions_testing.harnesses.gh_stub import (
    GhRoute,
    http_error,
    json_route,
)
from gh_actions_testing.harnesses.github_commands import has_workflow_command
from gh_actions_testing.harnesses.permission_check import (
    ALL_CASES,
    check_permission,
)

AUTHORIZED_PERMISSIONS = ("admin", "maintain", "write")
UNAUTHORIZED_PERMISSIONS = ("read", "triage", "none", "")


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
        (f"repos/acme/widget/collaborators/{actor}/permission", None): json_route(
            {"permission": permission}
        )
    }

    result, outputs, records, _, unmatched = check_permission(
        workflow, step_name, identity_var, actor, tmp_path, routes
    )

    assert not unmatched, f"{workflow}: unmatched gh api call(s): {unmatched!r}"
    assert result.returncode == 0, (
        f"{workflow}: failed for {permission}\n{result.stderr}"
    )
    assert outputs.get("authorized") == "true"
    assert records == [("authorized", "true")]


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
        (f"repos/acme/widget/collaborators/{actor}/permission", None): json_route(
            {"permission": permission}
        )
    }

    result, outputs, records, _, unmatched = check_permission(
        workflow, step_name, identity_var, actor, tmp_path, routes
    )

    assert not unmatched, f"{workflow}: unmatched gh api call(s): {unmatched!r}"
    assert result.returncode == 0, (
        f"{workflow}: failed for {permission!r}\n{result.stderr}"
    )
    assert outputs.get("authorized") == "false"
    assert records == [("authorized", "false")]
    assert has_workflow_command(result.stdout, "notice")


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
        "custom_role",
        '["admin"]',
    ],
    ids=repr,
)
@pytest.mark.parametrize(("workflow", "step_name", "identity_var"), ALL_CASES)
def test_word_that_only_resembles_a_permission_is_refused(
    workflow: str,
    step_name: str,
    identity_var: str,
    permission: str,
    tmp_path,
) -> None:
    """Only the three words themselves authorize, whole and in their letter case."""
    routes = {
        ("repos/acme/widget/collaborators/reader/permission", None): json_route(
            {"permission": permission}
        )
    }

    result, outputs, records, _, unmatched = check_permission(
        workflow, step_name, identity_var, "reader", tmp_path, routes
    )

    assert not unmatched, f"{workflow}: unmatched gh api call(s): {unmatched!r}"
    assert result.returncode == 0, result.stderr
    assert outputs == {"authorized": "false"}
    assert records == [("authorized", "false")]
    assert has_workflow_command(result.stdout, "notice")


@pytest.mark.parametrize(("workflow", "step_name", "identity_var"), ALL_CASES)
def test_empty_identity_emits_notice_and_false(
    workflow: str, step_name: str, identity_var: str, tmp_path
) -> None:
    """An empty `ACTOR` or `PR_AUTHOR` skips with a notice and `authorized=false` without calling `gh`."""
    routes = {
        ("repos/acme/widget/collaborators//permission", None): json_route(
            {"permission": "admin"}
        )
    }

    result, outputs, records, calls, unmatched = check_permission(
        workflow, step_name, identity_var, "", tmp_path, routes
    )

    assert not unmatched, f"{workflow}: unmatched gh api call(s): {unmatched!r}"
    assert calls == [], (
        f"{workflow}: expected no gh call for empty {identity_var}, got {calls!r}"
    )
    assert result.returncode == 0, (
        f"{workflow}: failed on empty {identity_var}\n{result.stderr}"
    )
    assert outputs.get("authorized") == "false"
    assert records == [("authorized", "false")]
    assert has_workflow_command(result.stdout, "notice")


@pytest.mark.parametrize(
    "error",
    [
        http_error("Not Found", 404),
        http_error("", 404),
        http_error("Copilot is not a user", 404),
        http_error("renovate[bot] is not a user", 404),
        http_error("User Not Found", 404),
        GhRoute(
            returncode=1,
            stderr="gh: a first line\ngh: Copilot is not a user (HTTP 404)\ngh: a last line\n",
        ),
        GhRoute(returncode=1, stdout="admin\n", stderr="gh: Not Found (HTTP 404)\n"),
    ],
    ids=[
        "not-found",
        "bare-404",
        "copilot-not-a-user",
        "bot-not-a-user",
        "user-not-found",
        "among-other-lines",
        "beside-a-permission",
    ],
)
@pytest.mark.parametrize(("workflow", "step_name", "identity_var"), ALL_CASES)
def test_any_404_api_error_emits_notice_and_false(
    workflow: str, step_name: str, identity_var: str, error: GhRoute, tmp_path
) -> None:
    """Every HTTP 404 collaborator lookup fails closed as `authorized=false` with notice."""
    actor = "outsider"
    routes = {(f"repos/acme/widget/collaborators/{actor}/permission", None): error}

    result, outputs, records, _, unmatched = check_permission(
        workflow, step_name, identity_var, actor, tmp_path, routes
    )

    assert not unmatched, f"{workflow}: unmatched gh api call(s): {unmatched!r}"
    assert result.returncode == 0, f"{workflow}: failed on 404\n{result.stderr}"
    assert outputs.get("authorized") == "false"
    assert records == [("authorized", "false")]
    assert has_workflow_command(result.stdout, "notice")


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
        http_error("Not Found", 400),
        http_error("Not Found", 410),
        http_error("", 500),
        GhRoute(returncode=1, stderr="prefix gh: Not Found (HTTP 404)\n"),
        GhRoute(returncode=1, stderr="gh: Not Found (HTTP 404) suffix\n"),
        GhRoute(returncode=1, stderr="prefix gh: HTTP 404\n"),
        GhRoute(returncode=1, stderr="gh: HTTP 404 suffix\n"),
        GhRoute(returncode=1, stderr="gh: some text HTTP 404\n"),
        GhRoute(
            returncode=1,
            stderr="gh: upstream said gh: Not Found (HTTP 404) (HTTP 502)\n",
        ),
        GhRoute(returncode=1, stdout="admin\n", stderr="gh: Bad Gateway (HTTP 502)\n"),
    ],
    ids=[
        "server-error",
        "forbidden",
        "rate-limit",
        "bad-token",
        "no-connection",
        "no-sign-in",
        "not-found-in-another-error",
        "not-found-400",
        "not-found-410",
        "bare-500",
        "not-found-with-prefix",
        "not-found-with-suffix",
        "bare-404-with-prefix",
        "bare-404-with-suffix",
        "text-before-bare-404",
        "not-found-inside-502",
        "error-beside-a-permission",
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
    """Any non-404 `gh api` error fails the step without ever emitting `authorized=true`."""
    actor = "someone"
    routes = {(f"repos/acme/widget/collaborators/{actor}/permission", None): error}

    result, outputs, records, _, unmatched = check_permission(
        workflow, step_name, identity_var, actor, tmp_path, routes
    )

    assert not unmatched, f"{workflow}: unmatched gh api call(s): {unmatched!r}"
    assert result.returncode != 0
    assert outputs.get("authorized") != "true"
    assert ("authorized", "true") not in records


@pytest.mark.parametrize("actor", ["Copilot", "nobody"])
@pytest.mark.parametrize(("workflow", "step_name", "identity_var"), ALL_CASES)
def test_unknown_login_emits_notice_and_false(
    workflow: str, step_name: str, identity_var: str, actor: str, tmp_path
) -> None:
    """GitHub answers a non-user login with a 404, which skips cleanly so trusted bots can run."""
    routes = {
        (f"repos/acme/widget/collaborators/{actor}/permission", None): (
            http_error(f"{actor} is not a user", 404)
        )
    }

    result, outputs, records, _, unmatched = check_permission(
        workflow, step_name, identity_var, actor, tmp_path, routes
    )

    assert not unmatched, f"{workflow}: unmatched gh api call(s): {unmatched!r}"
    assert result.returncode == 0, f"{workflow}: failed for {actor}\n{result.stderr}"
    assert outputs == {"authorized": "false"}
    assert records == [("authorized", "false")]
    assert has_workflow_command(result.stdout, "notice")


@pytest.mark.parametrize(
    ("route", "expected", "expect_notice"),
    [
        (json_route({"permission": "write"}), "true", False),
        (json_route({"permission": "read"}), "false", True),
        (http_error("renovate[bot] is not a user", 404), "false", True),
    ],
    ids=["write", "read", "not-a-user-404"],
)
@pytest.mark.parametrize(("workflow", "step_name", "identity_var"), ALL_CASES)
def test_bot_login_is_checked_via_single_collaborator_lookup(
    workflow: str,
    step_name: str,
    identity_var: str,
    route: GhRoute,
    expected: str,
    expect_notice: bool,
    tmp_path,
) -> None:
    """A `[bot]` login is checked via one collaborator API lookup like any other login."""
    actor = "renovate[bot]"
    endpoint = f"repos/acme/widget/collaborators/{actor}/permission"
    routes = {(endpoint, None): route}

    result, outputs, records, calls, unmatched = check_permission(
        workflow, step_name, identity_var, actor, tmp_path, routes
    )

    assert not unmatched, f"{workflow}: unmatched gh api call(s): {unmatched!r}"
    assert len(calls) == 1, f"{workflow}: expected 1 gh call for {actor}, got {calls!r}"
    assert calls[0][:2] == ["api", endpoint]
    assert result.returncode == 0, f"{workflow}: failed for {actor}\n{result.stderr}"
    assert outputs == {"authorized": expected}
    assert records == [("authorized", expected)]
    assert has_workflow_command(result.stdout, "notice") is expect_notice
