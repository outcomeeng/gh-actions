"""Compliance evidence: the authorize job admits only caller-named same-repository bots.

The rule is a boundary, so the violating cases are the pull requests the trusted-bot
step must leave unadmitted: a fork pull request whose bot author the caller named,
an unnamed bot, an empty `trusted_bots` input, an entry written as a glob or a
character class that would match the author if expanded, and an author that only
contains a named entry. Each of those must end skipped, never failed. The
conforming cases keep the rule from being met by a step that admits nothing: a
same-repository pull request whose author the caller named, under each separator
the input allows.

The permission step is exercised per workflow file that carries it, with the
GitHub API answering each collaborator-permission outcome the spec names: the
three admitting permissions, a non-admitting permission, "Not Found", and a
server error. Every carrying workflow must agree on each outcome.

The step bodies are read from the workflow files they ship in, and each step's
inputs are resolved from the `${{ }}` expressions its own `env:` block names.
"""

from __future__ import annotations

import pytest

from gh_actions_testing.harnesses.authorize_step import (
    AUTHORIZED_OUTPUT,
    CONTEXT_AUTHOR,
    CONTEXT_HEAD_REPOSITORY,
    CONTEXT_REPOSITORY,
    CONTEXT_TRUSTED_BOTS,
    JOB_NAME,
    PERMISSION_STEP,
    TRUSTED_BOT_STEP,
    PermissionResponse,
    run_authorization_step,
    step_names_in_job,
)
from gh_actions_testing.harnesses.workflow_steps import workflows_carrying_step

REVIEW_WORKFLOW = "product-tree-review.yml"

# Discovered, not listed by hand, so a workflow that gains the permission step
# later is covered without anyone remembering to add it. test_step_is_carried
# guards the discovery: an empty list would let every parametrized case pass by
# running nothing.
PERMISSION_WORKFLOWS = workflows_carrying_step(PERMISSION_STEP)

REPOSITORY = "outcomeeng/gh-actions"
FORK_REPOSITORY = "someone-else/gh-actions"
BOT = "renovate[bot]"


def _bot_contexts(
    author: str, head_repository: str, trusted_bots: str
) -> dict[str, str]:
    return {
        CONTEXT_AUTHOR: author,
        CONTEXT_HEAD_REPOSITORY: head_repository,
        CONTEXT_REPOSITORY: REPOSITORY,
        CONTEXT_TRUSTED_BOTS: trusted_bots,
    }


def _permission_contexts() -> dict[str, str]:
    return {
        CONTEXT_AUTHOR: "octocat",
        CONTEXT_HEAD_REPOSITORY: REPOSITORY,
        CONTEXT_REPOSITORY: REPOSITORY,
        CONTEXT_TRUSTED_BOTS: "",
    }


def test_step_is_carried() -> None:
    """Both steps exist, so the parametrized evidence runs at all."""
    assert PERMISSION_WORKFLOWS, (
        f"no workflow carries a step named {PERMISSION_STEP!r}; the parametrized "
        "cases below would all pass vacuously"
    )
    assert REVIEW_WORKFLOW in PERMISSION_WORKFLOWS, (
        f"{REVIEW_WORKFLOW} carries no step named {PERMISSION_STEP!r}"
    )
    assert TRUSTED_BOT_STEP in step_names_in_job(REVIEW_WORKFLOW, JOB_NAME), (
        f"{REVIEW_WORKFLOW}: the {JOB_NAME} job carries no step named "
        f"{TRUSTED_BOT_STEP!r}"
    )


def test_trusted_bot_step_runs_ahead_of_permission_step() -> None:
    names = step_names_in_job(REVIEW_WORKFLOW, JOB_NAME)

    assert TRUSTED_BOT_STEP in names, f"{REVIEW_WORKFLOW}: no {TRUSTED_BOT_STEP!r} step"
    assert PERMISSION_STEP in names, f"{REVIEW_WORKFLOW}: no {PERMISSION_STEP!r} step"
    assert names.index(TRUSTED_BOT_STEP) < names.index(PERMISSION_STEP), (
        f"{REVIEW_WORKFLOW}: steps run in order {names}; the trusted-bot step "
        "does not precede the permission step"
    )


@pytest.mark.parametrize(
    ("trusted_bots", "separator"),
    [
        (BOT, "single entry"),
        (f"other[bot] {BOT}", "whitespace"),
        (f"other[bot],{BOT}", "comma"),
        (f"other[bot], {BOT}", "comma and whitespace"),
        (f"other[bot]\n{BOT}", "newline"),
    ],
)
def test_same_repository_named_bot_is_admitted(
    trusted_bots: str, separator: str, tmp_path
) -> None:
    run = run_authorization_step(
        REVIEW_WORKFLOW,
        TRUSTED_BOT_STEP,
        tmp_path,
        _bot_contexts(BOT, REPOSITORY, trusted_bots),
    )

    assert run.returncode == 0, f"{separator}: the step failed\n{run.stderr}"
    assert run.outputs.get(AUTHORIZED_OUTPUT) == "true", (
        f"{separator}: {BOT!r} named in {trusted_bots!r} on a same-repository pull "
        f"request was not admitted; outputs {run.outputs}"
    )


@pytest.mark.parametrize(
    ("author", "head_repository", "trusted_bots", "violation"),
    [
        (BOT, FORK_REPOSITORY, BOT, "fork pull request from a named bot"),
        ("other[bot]", REPOSITORY, BOT, "bot the caller did not name"),
        (BOT, REPOSITORY, "", "empty trusted_bots input"),
        (BOT, REPOSITORY, "   ,  ", "separator-only trusted_bots input"),
        (BOT, REPOSITORY, "*", "glob entry that would match every author"),
        (BOT, REPOSITORY, "*[bot]", "glob entry that would match the author"),
        ("renovateb", REPOSITORY, "renovate[bot]", "character-class entry"),
        (f"{BOT}-evil", REPOSITORY, BOT, "author containing a named entry"),
        ("renovate", REPOSITORY, BOT, "author that is a prefix of a named entry"),
        ("octocat", REPOSITORY, BOT, "human actor not named"),
    ],
)
def test_unadmitted_author_is_skipped_without_failing(
    author: str,
    head_repository: str,
    trusted_bots: str,
    violation: str,
    tmp_path,
) -> None:
    run = run_authorization_step(
        REVIEW_WORKFLOW,
        TRUSTED_BOT_STEP,
        tmp_path,
        _bot_contexts(author, head_repository, trusted_bots),
    )

    assert run.returncode == 0, (
        f"{violation}: the step failed instead of skipping\n{run.stderr}"
    )
    assert run.outputs.get(AUTHORIZED_OUTPUT) != "true", (
        f"{violation}: author {author!r} from {head_repository!r} with trusted_bots "
        f"{trusted_bots!r} was admitted; outputs {run.outputs}"
    )


@pytest.mark.parametrize("workflow", PERMISSION_WORKFLOWS)
@pytest.mark.parametrize("permission", ["admin", "maintain", "write"])
def test_write_level_collaborator_is_admitted(
    workflow: str, permission: str, tmp_path
) -> None:
    run = run_authorization_step(
        workflow,
        PERMISSION_STEP,
        tmp_path,
        _permission_contexts(),
        PermissionResponse(stdout=f"{permission}\n"),
    )

    assert run.returncode == 0, f"{workflow}: the step failed\n{run.stderr}"
    assert run.outputs.get(AUTHORIZED_OUTPUT) == "true", (
        f"{workflow}: a {permission!r} collaborator was not admitted; "
        f"outputs {run.outputs}"
    )


@pytest.mark.parametrize("workflow", PERMISSION_WORKFLOWS)
def test_read_collaborator_is_skipped_without_failing(workflow: str, tmp_path) -> None:
    run = run_authorization_step(
        workflow,
        PERMISSION_STEP,
        tmp_path,
        _permission_contexts(),
        PermissionResponse(stdout="read\n"),
    )

    assert run.returncode == 0, f"{workflow}: the step failed\n{run.stderr}"
    assert run.outputs.get(AUTHORIZED_OUTPUT) == "false", (
        f"{workflow}: a 'read' collaborator was not skipped; outputs {run.outputs}"
    )


@pytest.mark.parametrize("workflow", PERMISSION_WORKFLOWS)
def test_not_found_actor_is_skipped_without_failing(workflow: str, tmp_path) -> None:
    run = run_authorization_step(
        workflow,
        PERMISSION_STEP,
        tmp_path,
        _permission_contexts(),
        PermissionResponse(stderr="gh: Not Found (HTTP 404)\n", status=1),
    )

    assert run.returncode == 0, f"{workflow}: the step failed\n{run.stderr}"
    assert run.outputs.get(AUTHORIZED_OUTPUT) == "false", (
        f"{workflow}: a non-collaborator was not skipped; outputs {run.outputs}"
    )


@pytest.mark.parametrize("workflow", PERMISSION_WORKFLOWS)
@pytest.mark.parametrize(
    "error",
    [
        "gh: Server Error (HTTP 500)\n",
        "gh: API rate limit exceeded (HTTP 403)\n",
    ],
)
def test_non_404_api_error_fails_the_step(workflow: str, error: str, tmp_path) -> None:
    run = run_authorization_step(
        workflow,
        PERMISSION_STEP,
        tmp_path,
        _permission_contexts(),
        PermissionResponse(stderr=error, status=1),
    )

    assert run.returncode != 0, (
        f"{workflow}: the step passed on the API error {error!r}; outputs {run.outputs}"
    )
    assert run.outputs.get(AUTHORIZED_OUTPUT) != "true", (
        f"{workflow}: the step admitted the actor on the API error {error!r}"
    )
