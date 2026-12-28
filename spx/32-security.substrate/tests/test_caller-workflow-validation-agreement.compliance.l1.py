"""Compliance evidence: caller-workflow default-branch validation agrees across PR surfaces.

Both `claude-code-review.yml` and `outcomeeng-verification.yml` carry
`Compare caller workflow file to default branch` to reject pull-request edits
that tamper with caller inputs outside an authorized exception. Extracted-shell
execution with a mocked `gh` CLI exercises path extraction, matching/missing/
mismatched blob checks, `SKILL_REF` SHA enforcement and its exception for a skill
taken from main, same-repo `# BETA TESTER:` preview handling, fork rejection, and
non-404 API error propagation.
"""

from __future__ import annotations

import base64
import os

import pytest

from gh_actions_testing.harnesses.gh_stub import (
    GhRoute,
    read_gh_calls,
    stage_gh_api_stub,
)
from gh_actions_testing.harnesses.github_commands import parse_github_file_commands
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

REGULAR_WORKFLOW_TEXT = "name: caller\non: pull_request\n"
BETA_WORKFLOW_TEXT = "name: caller\n# BETA TESTER: preview enabled\non: pull_request\n"


def _b64(text: str) -> str:
    return base64.b64encode(text.encode("utf-8")).decode("ascii") + "\n"


def _routes(
    *,
    head_sha_blob: str | None = "blob-same",
    default_sha_blob: str | None = "blob-same",
    head_content_text: str | None = REGULAR_WORKFLOW_TEXT,
    repo_route: GhRoute | None = None,
    head_content_route: GhRoute | None = None,
    head_sha_route: GhRoute | None = None,
    default_sha_route: GhRoute | None = None,
) -> dict[tuple[str, str | None], GhRoute]:
    head_endpoint = f"repos/{REPO}/contents/{CALLER_PATH}?ref={HEAD_SHA}"
    default_endpoint = f"repos/{REPO}/contents/{CALLER_PATH}?ref={DEFAULT_BRANCH}"
    not_found = GhRoute(returncode=1, stderr="gh: Not Found (HTTP 404)\n")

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
    skill_from_main: str = "false",
):
    bin_dir, call_log = stage_gh_api_stub(tmp_path, routes)
    output_file = tmp_path / "github_output"
    output_file.touch()

    step = read_step_shell(workflow, STEP_NAME)
    env = {
        "PATH": f"{bin_dir}:{os.environ.get('PATH', '')}",
        "GH_TOKEN": "test-token",
        "REPO": REPO,
        "WORKFLOW_REF": f"{REPO}/{CALLER_PATH}@refs/pull/42/merge",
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
                "SKILL_FROM_MAIN": skill_from_main,
            }
        )

    result = run_step_shell(step, env, working_directory=tmp_path)
    outputs = parse_github_file_commands(output_file.read_text(encoding="utf-8"))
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
        ("true", REPO, REGULAR_WORKFLOW_TEXT),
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
    "bad_ref",
    ["main", "v1.0.0", "a" * 39, "a" * 41, "g" * 40, ""],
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


@pytest.mark.parametrize("skill_from_main", ["false", ""])
def test_verification_host_rejects_empty_skill_ref_in_preview(
    skill_from_main: str, tmp_path
) -> None:
    """The preview admits a floating ref and still needs one; the error names the input."""
    result, outputs, _ = _run_compare(
        "outcomeeng-verification.yml",
        tmp_path,
        _routes(head_content_text=BETA_WORKFLOW_TEXT),
        allow_branch_preview="true",
        skill_ref="",
        skill_from_main=skill_from_main,
    )

    assert result.returncode == 1
    assert "::error::inputs.ref" in result.stdout
    assert outputs.get("matches") != "true"


def test_verification_host_admits_skill_taken_from_main(tmp_path) -> None:
    """A skill the host takes from main needs no SHA and no preview."""
    result, outputs, _ = _run_compare(
        "outcomeeng-verification.yml",
        tmp_path,
        _routes(),
        skill_ref="main",
        skill_from_main="true",
    )

    assert result.returncode == 0, result.stdout
    assert outputs == {"matches": "true", "preview": "false"}


@pytest.mark.parametrize(
    ("allow_branch_preview", "head_repo", "head_content_text", "matches"),
    [
        ("false", REPO, BETA_WORKFLOW_TEXT, "false"),
        ("true", "fork/widget", BETA_WORKFLOW_TEXT, "false"),
        ("true", REPO, REGULAR_WORKFLOW_TEXT, "false"),
        ("true", REPO, BETA_WORKFLOW_TEXT, "true"),
    ],
    ids=["no-flag", "fork", "no-marker", "preview"],
)
@pytest.mark.parametrize("default_sha_blob", ["blob-default", None])
def test_skill_from_main_admits_no_changed_caller_outside_preview(
    allow_branch_preview: str,
    head_repo: str,
    head_content_text: str,
    matches: str,
    default_sha_blob: str | None,
    tmp_path,
) -> None:
    """Taking the skill from main frees the ref alone, not a changed caller file."""
    result, outputs, _ = _run_compare(
        "outcomeeng-verification.yml",
        tmp_path,
        _routes(
            head_sha_blob="blob-head",
            default_sha_blob=default_sha_blob,
            head_content_text=head_content_text,
        ),
        allow_branch_preview=allow_branch_preview,
        head_repo=head_repo,
        skill_ref="main",
        skill_from_main="true",
    )

    assert result.returncode == 0, result.stdout
    assert outputs == {"matches": matches, "preview": matches}
    assert "::notice::" in result.stdout


@pytest.mark.parametrize(
    "failing_route_key",
    ["repo_route", "head_content_route", "head_sha_route", "default_sha_route"],
)
def test_verification_host_propagates_non_404_api_errors(
    failing_route_key: str, tmp_path
) -> None:
    """Non-404 `gh api` failures propagate non-zero exit codes without authorizing."""
    api_err = GhRoute(returncode=1, stderr="gh: Internal Server Error (HTTP 500)\n")
    result, outputs, _ = _run_compare(
        "outcomeeng-verification.yml",
        tmp_path,
        _routes(**{failing_route_key: api_err}),
    )

    assert result.returncode == 1
    assert outputs == {}
    assert "Internal Server Error" in result.stderr
