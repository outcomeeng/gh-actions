"""Compliance evidence: caller-workflow default-branch validation agrees across PR surfaces.

Both `claude-code-review.yml` and `outcomeeng-verification.yml` carry
`Compare caller workflow file to default branch` to reject pull-request edits
that tamper with caller inputs outside an authorized exception. Extracted-shell
execution with a mocked `gh` CLI exercises path extraction, matching/missing/
mismatched blob checks, `SKILL_REF` SHA enforcement, same-repo `# BETA TESTER:`
preview handling, fork rejection, and non-404 API error propagation. The mocked
CLI answers an error as the real one does, with the error body on standard
output, so a step that keeps that output cannot pass for one that found a file.
"""

from __future__ import annotations

import base64
import os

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
    read_step_shell,
    run_step_shell,
    workflows_carrying_step,
)

STEP_NAME = "Compare caller workflow file to default branch"
WORKFLOWS = workflows_carrying_step(STEP_NAME)

REPO = "acme/widget"
CALLER_PATH = ".github/workflows/nested/verify.yml"
HEAD_SHA = "1" * 40
DEFAULT_BRANCH = "main"
VALID_SKILL_SHA = "a" * 40
BLOB_SHA = "89abcdef0123456789abcdef0123456789abcdef"
HOST = "outcomeeng-verification.yml"
MARKER = "# BETA TESTER:"

REGULAR_WORKFLOW_TEXT = "name: caller\non: pull_request\n"
BETA_WORKFLOW_TEXT = "name: caller\n# BETA TESTER: preview enabled\non: pull_request\n"


def _b64(text: str) -> str:
    """The `content` field: base64 in lines of 60 characters, then an empty line."""
    encoded = base64.b64encode(text.encode("utf-8")).decode("ascii")
    lines = [encoded[start : start + 60] for start in range(0, len(encoded), 60)]
    return "\n".join(lines) + "\n\n"


def _routes(
    *,
    head_sha_blob: str | None = "blob-same",
    default_sha_blob: str | None = "blob-same",
    head_content_text: str | None = REGULAR_WORKFLOW_TEXT,
    caller_path: str = CALLER_PATH,
    repo_route: GhRoute | None = None,
    head_content_route: GhRoute | None = None,
    head_sha_route: GhRoute | None = None,
    default_sha_route: GhRoute | None = None,
) -> dict[tuple[str, str | None], GhRoute]:
    head_endpoint = f"repos/{REPO}/contents/{caller_path}?ref={HEAD_SHA}"
    default_endpoint = f"repos/{REPO}/contents/{caller_path}?ref={DEFAULT_BRANCH}"
    not_found = http_error("Not Found", 404)

    routes: dict[tuple[str, str | None], GhRoute] = {
        (f"repos/{REPO}", ".default_branch"): repo_route
        or GhRoute(returncode=0, stdout=f"{DEFAULT_BRANCH}\n"),
        (head_endpoint, ".content"): head_content_route
        or (
            GhRoute(returncode=0, stdout=_b64(head_content_text))
            if head_content_text is not None
            else not_found
        ),
        (head_endpoint, ".sha"): head_sha_route
        or (
            GhRoute(returncode=0, stdout=f"{head_sha_blob}\n")
            if head_sha_blob is not None
            else not_found
        ),
        (default_endpoint, ".sha"): default_sha_route
        or (
            GhRoute(returncode=0, stdout=f"{default_sha_blob}\n")
            if default_sha_blob is not None
            else not_found
        ),
    }
    return routes


def _run_compare(
    workflow: str,
    tmp_path,
    routes: dict[tuple[str, str | None], GhRoute],
    *,
    allow_branch_preview: str = "false",
    head_repo: str = REPO,
    base_repo: str = REPO,
    skill_ref: str = VALID_SKILL_SHA,
    workflow_ref: str = f"{REPO}/{CALLER_PATH}@refs/pull/42/merge",
):
    bin_dir, call_log = stage_gh_api_stub(tmp_path, routes)
    output_file = tmp_path / "github_output"
    output_file.touch()

    step = read_step_shell(workflow, STEP_NAME)
    env = {
        "PATH": f"{bin_dir}:{os.environ.get('PATH', '')}",
        "GH_TOKEN": "test-token",
        "REPO": REPO,
        "WORKFLOW_REF": workflow_ref,
        "HEAD_SHA": HEAD_SHA,
        "GITHUB_OUTPUT": str(output_file),
    }
    if workflow == "outcomeeng-verification.yml":
        env.update(
            {
                "HEAD_REPO": head_repo,
                "BASE_REPO": base_repo,
                "ALLOW_BRANCH_PREVIEW": allow_branch_preview,
                "SKILL_REF": skill_ref,
            }
        )

    result = run_step_shell(step, env, working_directory=tmp_path)
    outputs = parse_github_file_commands(read_file_commands(output_file))
    return result, outputs, read_gh_calls(call_log)


def test_step_is_carried_by_both_pr_surfaces() -> None:
    """Both PR-gated surfaces carry the caller-workflow comparison step."""
    assert WORKFLOWS == ["claude-code-review.yml", "outcomeeng-verification.yml"]


@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_matching_caller_blobs_emit_matches_true_and_extract_path(
    workflow: str, tmp_path
) -> None:
    """Both workflows extract `path` from `WORKFLOW_REF` and authorize matching blobs."""
    result, outputs, calls = _run_compare(workflow, tmp_path, _routes())

    assert result.returncode == 0, f"{workflow}: failed\n{result.stderr}"
    assert outputs["matches"] == "true"
    if workflow == "outcomeeng-verification.yml":
        assert outputs["preview"] == "false"
    assert "::notice::" not in result.stdout
    assert f"Caller workflow file: {CALLER_PATH}" in result.stdout
    requested_endpoints = [call[1] for call in calls if len(call) >= 2]
    assert f"repos/{REPO}/contents/{CALLER_PATH}?ref={HEAD_SHA}" in requested_endpoints
    assert (
        f"repos/{REPO}/contents/{CALLER_PATH}?ref={DEFAULT_BRANCH}"
        in requested_endpoints
    )


@pytest.mark.parametrize(
    ("scenario", "route_kwargs"),
    [
        (
            "missing on default branch",
            {"head_sha_blob": "blob-head", "default_sha_blob": None},
        ),
        (
            "missing at PR head",
            {
                "head_sha_blob": None,
                "head_content_text": None,
                "default_sha_blob": "blob-default",
            },
        ),
        (
            "mismatched blobs",
            {"head_sha_blob": "blob-head", "default_sha_blob": "blob-default"},
        ),
        (
            "missing on both sides",
            {
                "head_sha_blob": None,
                "head_content_text": None,
                "default_sha_blob": None,
            },
        ),
        (
            "an answer without a blob on both sides",
            {"head_sha_blob": "", "default_sha_blob": ""},
        ),
    ],
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_missing_or_mismatched_caller_outside_preview_emits_false_with_notice(
    workflow: str, scenario: str, route_kwargs: dict[str, str | None], tmp_path
) -> None:
    """Missing or mismatched caller blobs outside preview skip with `matches=false` and notice."""
    result, outputs, _ = _run_compare(
        workflow, tmp_path, _routes(**route_kwargs)
    )

    assert result.returncode == 0, f"{workflow} ({scenario}): failed\n{result.stderr}"
    assert outputs["matches"] == "false"
    if workflow == "outcomeeng-verification.yml":
        assert outputs["preview"] == "false"
    assert "::notice::" in result.stdout


@pytest.mark.parametrize(
    ("caller_path", "ref"),
    [
        (CALLER_PATH, "refs/heads/a@b"),
        (CALLER_PATH, "refs/heads/a@refs/heads/b"),
        (".github/workflows/verify@next.yml", "refs/pull/42/merge"),
        (".github/workflows/verify@next.yml", "refs/heads/a@b"),
        (".github/workflows/verify@refs.yml", "refs/pull/42/merge"),
        (f".github/workflows/{REPO}/verify.yml", "refs/pull/42/merge"),
    ],
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_path_is_cut_where_the_ref_begins(
    workflow: str, caller_path: str, ref: str, tmp_path
) -> None:
    """An `@` in a branch name or in the file name does not move the cut."""
    result, outputs, _ = _run_compare(
        workflow,
        tmp_path,
        _routes(caller_path=caller_path),
        workflow_ref=f"{REPO}/{caller_path}@{ref}",
    )

    assert result.returncode == 0, result.stderr
    assert f"Caller workflow file: {caller_path}\n" in result.stdout
    assert outputs["matches"] == "true"


@pytest.mark.parametrize(
    "near",
    # `gh` ends its answer with a line feed, so one more cannot be told apart.
    near_values(BLOB_SHA, without=("line-feed-after",)).values(),
    ids=repr,
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_blobs_that_only_resemble_each_other_do_not_match(
    workflow: str, near: str, tmp_path
) -> None:
    """The two blobs are compared whole, whichever side holds the longer one."""
    for name, head, default in (("a", near, BLOB_SHA), ("b", BLOB_SHA, near)):
        result, outputs, _ = _run_compare(
            workflow,
            tmp_path / name,
            _routes(head_sha_blob=head, default_sha_blob=default),
        )

        assert result.returncode == 0, result.stderr
        assert outputs["matches"] == "false", f"{head!r} matches {default!r}"
        assert "::notice::" in result.stdout


@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_unknown_head_commit_is_no_match(workflow: str, tmp_path) -> None:
    """GitHub answers a commit it does not know with a 404 of another wording."""
    error = http_error(f"No commit found for the ref {HEAD_SHA}", 404)
    _, outputs, _ = _run_compare(
        workflow, tmp_path, _routes(head_content_route=error, head_sha_route=error)
    )

    assert outputs.get("matches") != "true"


@pytest.mark.parametrize(
    ("missing", "notice"),
    [
        ("default_sha_blob", f"is not on {DEFAULT_BRANCH} yet"),
        ("head_sha_blob", "is not present at the PR head"),
    ],
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_notice_says_on_which_side_the_caller_is_missing(
    workflow: str, missing: str, notice: str, tmp_path
) -> None:
    """A missing file is reported as missing, and not as one that differs."""
    result, _, _ = _run_compare(workflow, tmp_path, _routes(**{missing: None}))

    assert notice in result.stdout


@pytest.mark.parametrize("status", [403, 500, 502])
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_same_error_on_both_sides_is_no_match(
    workflow: str, status: int, tmp_path
) -> None:
    """Two failed lookups return the same text and say nothing about the file."""
    error = http_error("Server Error", status)
    _, outputs, _ = _run_compare(
        workflow,
        tmp_path,
        _routes(
            head_content_route=error, head_sha_route=error, default_sha_route=error
        ),
    )

    assert outputs.get("matches") != "true"


@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_unknown_default_branch_fails_without_a_match(workflow: str, tmp_path) -> None:
    """Without the default branch there is nothing to compare with."""
    result, outputs, _ = _run_compare(
        workflow, tmp_path, _routes(repo_route=http_error("Server Error", 502))
    )

    assert result.returncode != 0
    assert outputs == {}


@pytest.mark.parametrize(
    "route_kwargs",
    [
        {
            "head_sha_blob": "blob-head",
            "default_sha_blob": None,
            "head_content_text": BETA_WORKFLOW_TEXT,
        },
        {
            "head_sha_blob": "blob-head",
            "default_sha_blob": "blob-default",
            "head_content_text": BETA_WORKFLOW_TEXT,
        },
        {
            # The marker stands across the end of the first base64 line.
            "head_sha_blob": "blob-head",
            "default_sha_blob": "blob-default",
            "head_content_text": f"name: {'c' * 30}\n{BETA_WORKFLOW_TEXT}",
        },
    ],
)
def test_verification_host_admits_beta_tester_same_repo_preview(
    route_kwargs: dict[str, str | None], tmp_path
) -> None:
    """Same-repo `# BETA TESTER:` preview allows non-SHA `SKILL_REF` and sets `preview=true`."""
    result, outputs, _ = _run_compare(
        "outcomeeng-verification.yml",
        tmp_path,
        _routes(**route_kwargs),
        allow_branch_preview="true",
        head_repo=REPO,
        base_repo=REPO,
        skill_ref="main",
    )

    assert result.returncode == 0, result.stderr
    assert outputs["matches"] == "true"
    assert outputs["preview"] == "true"
    assert "::notice::" in result.stdout


@pytest.mark.parametrize(
    ("allow_branch_preview", "head_repo", "head_content_text"),
    [
        ("false", REPO, BETA_WORKFLOW_TEXT),
        ("true", "fork/widget", BETA_WORKFLOW_TEXT),
        ("true", "", BETA_WORKFLOW_TEXT),
        ("true", REPO, REGULAR_WORKFLOW_TEXT),
        ("true", REPO, "name: caller\n# BETA: preview\non: pull_request\n"),
        ("true", REPO, "name: caller\n# beta tester: preview\non: pull_request\n"),
        ("true", REPO, "name: BETA TESTER\non: pull_request\n"),
        ("", REPO, BETA_WORKFLOW_TEXT),
    ],
    ids=[
        "no-flag",
        "fork",
        "deleted-head-repository",
        "no-marker",
        "shorter-marker",
        "marker-in-small-letters",
        "marker-as-a-name",
        "empty-flag",
    ],
)
def test_verification_host_rejects_incomplete_preview_conditions(
    allow_branch_preview: str,
    head_repo: str,
    head_content_text: str,
    tmp_path,
) -> None:
    """Preview fails unless flag, same-repo check, and `# BETA TESTER:` marker all hold."""
    routes = _routes(
        head_sha_blob="blob-head",
        default_sha_blob="blob-default",
        head_content_text=head_content_text,
    )

    non_sha_result, non_sha_outputs, _ = _run_compare(
        "outcomeeng-verification.yml",
        tmp_path / "non-sha",
        routes,
        allow_branch_preview=allow_branch_preview,
        head_repo=head_repo,
        base_repo=REPO,
        skill_ref="main",
    )
    assert non_sha_result.returncode == 1
    assert "::error::" in non_sha_result.stdout
    assert non_sha_outputs.get("matches") != "true"

    sha_result, sha_outputs, _ = _run_compare(
        "outcomeeng-verification.yml",
        tmp_path / "sha",
        routes,
        allow_branch_preview=allow_branch_preview,
        head_repo=head_repo,
        base_repo=REPO,
        skill_ref=VALID_SKILL_SHA,
    )
    assert sha_result.returncode == 0
    assert sha_outputs["matches"] == "false"
    assert sha_outputs["preview"] == "false"
    assert "::notice::" in sha_result.stdout


@pytest.mark.parametrize(
    ("condition", "near"),
    [
        *(("flag", near) for near in ["1", *near_values("true").values()]),
        *(
            ("head repository", near)
            for near in ["acme/widget-fork", *near_values(REPO).values()]
        ),
        ("marker", "#BETA TESTER:"),
        ("marker", "#  BETA TESTER:"),
        ("marker", "# BETA-TESTER:"),
        *(
            ("marker", near)
            # The other variants still hold the marker.
            for near in near_values(
                MARKER,
                without=(
                    "longer-at-the-end",
                    "longer-at-the-beginning",
                    "blank-before",
                    "blank-after",
                    "line-feed-after",
                ),
            ).values()
        ),
    ],
    ids=repr,
)
def test_condition_that_only_resembles_a_preview_admits_none(
    condition: str, near: str, tmp_path
) -> None:
    """The flag, the head repository and the marker count only as they stand."""
    marker = near if condition == "marker" else MARKER
    result, outputs, _ = _run_compare(
        HOST,
        tmp_path,
        _routes(
            head_sha_blob="blob-head",
            default_sha_blob="blob-default",
            head_content_text=f"name: caller\n{marker} preview\non: pull_request\n",
        ),
        allow_branch_preview=near if condition == "flag" else "true",
        head_repo=near if condition == "head repository" else REPO,
    )

    assert result.returncode == 0, result.stderr
    assert outputs == {"matches": "false", "preview": "false"}


@pytest.mark.parametrize(
    "skill_ref",
    [
        BLOB_SHA,
        BLOB_SHA.upper(),
        "0123456789abcdefABCDEF0123456789abcdefAB",
        "0" * 40,
        "F" * 40,
    ],
)
def test_verification_host_admits_every_full_commit_sha(
    skill_ref: str, tmp_path
) -> None:
    """A SHA counts with letters of either case and with digits alone."""
    result, outputs, _ = _run_compare(HOST, tmp_path, _routes(), skill_ref=skill_ref)

    assert result.returncode == 0, result.stdout
    assert outputs == {"matches": "true", "preview": "false"}


@pytest.mark.parametrize(
    "bad_ref",
    [
        "main",
        "v1.0.0",
        "a" * 39,
        "a" * 41,
        "a" * 64,
        "g" * 40,
        "G" * 40,
        "",
        f"{'a' * 40}\nmain",
        f"main\n{'a' * 40}",
        *near_values(BLOB_SHA, without=("capitals",)).values(),
    ],
    ids=repr,
)
def test_verification_host_rejects_non_40_hex_skill_ref_outside_preview(
    bad_ref: str, tmp_path
) -> None:
    """Non-40-hex `SKILL_REF` values fail with exit `1` outside the preview exception."""
    result, outputs, _ = _run_compare(
        "outcomeeng-verification.yml",
        tmp_path,
        _routes(),
        allow_branch_preview="false",
        skill_ref=bad_ref,
    )

    assert result.returncode == 1
    assert "::error::" in result.stdout
    assert outputs.get("matches") != "true"


@pytest.mark.parametrize(
    "api_err",
    [
        http_error("Internal Server Error", 500),
        http_error("Upstream Not Found", 502),
        GhRoute(returncode=2, stderr="the request was canceled\n"),
        GhRoute(returncode=4, stderr="To get started with GitHub CLI, please run:\n"),
    ],
    ids=["server-error", "not-found-in-another-error", "canceled", "no-sign-in"],
)
@pytest.mark.parametrize(
    "failing_route_key",
    ["repo_route", "head_content_route", "head_sha_route", "default_sha_route"],
)
def test_verification_host_propagates_non_404_api_errors(
    failing_route_key: str, api_err: GhRoute, tmp_path
) -> None:
    """Non-404 `gh api` failures propagate non-zero exit codes without authorizing."""
    result, outputs, _ = _run_compare(
        "outcomeeng-verification.yml",
        tmp_path,
        _routes(**{failing_route_key: api_err}),
    )

    assert result.returncode == api_err.returncode
    assert outputs == {}
    assert api_err.stderr.strip() in result.stderr
