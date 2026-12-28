"""Compliance evidence: caller-workflow default-branch validation agrees across PR surfaces.

Both `claude-code-review.yml` and `outcomeeng-verification.yml` carry
`Compare caller workflow file to default branch` to reject pull-request edits
that tamper with caller inputs outside an authorized exception. Extracted-shell
execution with a mocked `gh` CLI exercises path extraction, matching/missing/
mismatched blob checks, `SKILL_REF` SHA enforcement, same-repo `# BETA TESTER:`
preview handling, fork rejection, and API error propagation (counting a file as
missing only on HTTP 404 with message `Not Found`).
"""

from __future__ import annotations

import pytest

from gh_actions_testing.generators.caller_files import (
    BETA_WORKFLOW_TEXT,
    BLOB_SHA,
    CALLER_PATH,
    DEFAULT_BRANCH,
    HEAD_SHA,
    MARKER,
    REGULAR_WORKFLOW_TEXT,
    REPO,
    VALID_SKILL_SHA,
    caller_routes,
)
from gh_actions_testing.generators.near_values import near_values
from gh_actions_testing.harnesses.caller_comparison import (
    HOST,
    WORKFLOWS,
    compare_caller,
)
from gh_actions_testing.harnesses.gh_stub import (
    GhRoute,
    http_error,
)


@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_matching_caller_blobs_emit_matches_true_and_extract_path(
    workflow: str, tmp_path
) -> None:
    """Both workflows extract `path` from `WORKFLOW_REF` and authorize matching blobs."""
    result, outputs, calls = compare_caller(workflow, tmp_path, caller_routes())

    assert result.returncode == 0, f"{workflow}: failed\n{result.stderr}"
    assert outputs["matches"] == "true"
    if workflow == HOST:
        assert outputs["preview"] == "false"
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
    result, outputs, _ = compare_caller(
        workflow, tmp_path, caller_routes(**route_kwargs)
    )

    assert result.returncode == 0, f"{workflow} ({scenario}): failed\n{result.stderr}"
    assert outputs["matches"] == "false"
    if workflow == HOST:
        assert outputs["preview"] == "false"
    assert "::notice::" in result.stdout


@pytest.mark.parametrize("default_branch", ["develop", "release/2.x", "mains"])
@pytest.mark.parametrize(
    ("default_blob", "matches"), [(BLOB_SHA, "true"), ("blob-default", "false")]
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_file_is_compared_with_the_default_branch_github_names(
    workflow: str, default_blob: str, matches: str, default_branch: str, tmp_path
) -> None:
    """A repository may call its default branch anything."""
    result, outputs, _ = compare_caller(
        workflow,
        tmp_path,
        caller_routes(
            default_branch=default_branch,
            head_sha_blob=BLOB_SHA,
            default_sha_blob=default_blob,
        ),
    )

    assert result.returncode == 0, result.stderr
    assert outputs["matches"] == matches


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
    result, outputs, _ = compare_caller(
        workflow,
        tmp_path,
        caller_routes(caller_path=caller_path),
        workflow_ref=f"{REPO}/{caller_path}@{ref}",
    )

    assert result.returncode == 0, result.stderr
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
        result, outputs, _ = compare_caller(
            workflow,
            tmp_path / name,
            caller_routes(head_sha_blob=head, default_sha_blob=default),
        )

        assert result.returncode == 0, result.stderr
        assert outputs["matches"] == "false", f"{head!r} matches {default!r}"
        assert "::notice::" in result.stdout


@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_unknown_head_commit_fails_without_output(workflow: str, tmp_path) -> None:
    """A 404 with a message other than `Not Found` fails the step with no output."""
    error = http_error(f"No commit found for the ref {HEAD_SHA}", 404)
    result, outputs, _ = compare_caller(
        workflow,
        tmp_path,
        caller_routes(head_content_route=error, head_sha_route=error),
    )

    assert result.returncode != 0
    assert outputs == {}


@pytest.mark.parametrize("status", [403, 500, 502])
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_same_error_on_both_sides_fails_without_output(
    workflow: str, status: int, tmp_path
) -> None:
    """Two failed lookups return the same text and fail closed with no output."""
    error = http_error("Server Error", status)
    result, outputs, _ = compare_caller(
        workflow,
        tmp_path,
        caller_routes(
            head_content_route=error, head_sha_route=error, default_sha_route=error
        ),
    )

    assert result.returncode != 0
    assert outputs == {}


@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_unknown_default_branch_fails_without_output(workflow: str, tmp_path) -> None:
    """Without the default branch there is nothing to compare with."""
    result, outputs, _ = compare_caller(
        workflow, tmp_path, caller_routes(repo_route=http_error("Server Error", 502))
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
    result, outputs, _ = compare_caller(
        HOST,
        tmp_path,
        caller_routes(**route_kwargs),
        allow_branch_preview="true",
        head_repo=REPO,
        base_repo=REPO,
        skill_ref="main",
    )

    assert result.returncode == 0, result.stderr
    assert outputs["matches"] == "true"
    assert outputs["preview"] == "true"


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
    routes = caller_routes(
        head_sha_blob="blob-head",
        default_sha_blob="blob-default",
        head_content_text=head_content_text,
    )

    non_sha_result, non_sha_outputs, _ = compare_caller(
        HOST,
        tmp_path / "non-sha",
        routes,
        allow_branch_preview=allow_branch_preview,
        head_repo=head_repo,
        base_repo=REPO,
        skill_ref="main",
    )
    assert non_sha_result.returncode == 1
    assert "::error::" in non_sha_result.stdout
    assert non_sha_outputs == {}

    sha_result, sha_outputs, _ = compare_caller(
        HOST,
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
    result, outputs, _ = compare_caller(
        HOST,
        tmp_path,
        caller_routes(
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
    result, outputs, _ = compare_caller(
        HOST, tmp_path, caller_routes(), skill_ref=skill_ref
    )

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
    result, outputs, _ = compare_caller(
        HOST,
        tmp_path,
        caller_routes(),
        allow_branch_preview="false",
        skill_ref=bad_ref,
    )

    assert result.returncode == 1
    assert "::error::" in result.stdout
    assert outputs == {}


@pytest.mark.parametrize(
    "api_err",
    [
        http_error("Internal Server Error", 500),
        http_error("Resource not accessible by integration", 403),
        http_error("Upstream Not Found", 502),
        http_error("Not Found", 400),
        http_error("Not Found", 410),
        http_error("Something Not Found", 404),
        http_error("Branch not found", 404),
        http_error(f"No commit found for the ref {HEAD_SHA}", 404),
        GhRoute(returncode=2, stderr="the request was canceled\n"),
        GhRoute(returncode=4, stderr="To get started with GitHub CLI, please run:\n"),
    ],
    ids=[
        "server-error",
        "forbidden",
        "not-found-in-another-error",
        "not-found-400",
        "not-found-410",
        "something-not-found-404",
        "branch-not-found-404",
        "unknown-commit-404",
        "canceled",
        "no-sign-in",
    ],
)
@pytest.mark.parametrize(
    ("workflow", "failing_route_key"),
    [
        (HOST, "repo_route"),
        (HOST, "head_content_route"),
        (HOST, "head_sha_route"),
        (HOST, "default_sha_route"),
        ("claude-code-review.yml", "repo_route"),
        ("claude-code-review.yml", "head_sha_route"),
        ("claude-code-review.yml", "default_sha_route"),
    ],
)
def test_both_workflows_propagate_non_404_and_other_404_api_errors(
    workflow: str, failing_route_key: str, api_err: GhRoute, tmp_path
) -> None:
    """Only HTTP 404 `Not Found` counts as a missing file; every other error fails closed."""
    result, outputs, _ = compare_caller(
        workflow,
        tmp_path,
        caller_routes(**{failing_route_key: api_err}),
    )

    assert result.returncode == api_err.returncode
    assert outputs == {}
    assert api_err.stderr.strip() in result.stderr


# What the rule gives for the state of the caller's file on the two commits, when
# the three conditions of a preview hold and when one of them does not. The skill
# ref is a full SHA or a branch. None stands for a run that fails.
MATCH = {"matches": "true", "preview": "false"}
PREVIEW = {"matches": "true", "preview": "true"}
SKIPPED = {"matches": "false", "preview": "false"}
STATES = {
    "same": {"head_sha_blob": BLOB_SHA, "default_sha_blob": BLOB_SHA},
    "different": {"head_sha_blob": "blob-head", "default_sha_blob": BLOB_SHA},
    "not-on-default": {"head_sha_blob": BLOB_SHA, "default_sha_blob": None},
    "not-on-head": {
        "head_sha_blob": None,
        "head_content_text": None,
        "default_sha_blob": BLOB_SHA,
    },
    "not-on-either": {
        "head_sha_blob": None,
        "head_content_text": None,
        "default_sha_blob": None,
    },
}


@pytest.mark.parametrize(
    ("state", "skill_ref", "with_preview", "without_preview"),
    [
        ("same", VALID_SKILL_SHA, MATCH, MATCH),
        ("same", "main", MATCH, None),
        ("different", VALID_SKILL_SHA, PREVIEW, SKIPPED),
        ("different", "main", PREVIEW, None),
        ("not-on-default", VALID_SKILL_SHA, PREVIEW, SKIPPED),
        ("not-on-default", "main", PREVIEW, None),
        ("not-on-head", VALID_SKILL_SHA, SKIPPED, SKIPPED),
        ("not-on-head", "main", None, None),
        ("not-on-either", VALID_SKILL_SHA, SKIPPED, SKIPPED),
        ("not-on-either", "main", None, None),
    ],
)
@pytest.mark.parametrize("marker", [True, False], ids=["marker", "no-marker"])
@pytest.mark.parametrize("same_repo", [True, False], ids=["same-repo", "fork"])
@pytest.mark.parametrize("flag", ["true", "false"], ids=["flag", "no-flag"])
def test_every_combination_of_preview_file_and_skill_ref(
    state: str,
    skill_ref: str,
    with_preview: dict[str, str] | None,
    without_preview: dict[str, str] | None,
    marker: bool,
    same_repo: bool,
    flag: str,
    tmp_path,
) -> None:
    """A preview needs all three conditions, and it alone admits a floating ref."""
    state_kwargs = dict(STATES[state])
    if "head_content_text" not in state_kwargs:
        state_kwargs["head_content_text"] = (
            BETA_WORKFLOW_TEXT if marker else REGULAR_WORKFLOW_TEXT
        )
    result, outputs, _ = compare_caller(
        HOST,
        tmp_path,
        caller_routes(**state_kwargs),
        allow_branch_preview=flag,
        head_repo=REPO if same_repo else "fork/widget",
        skill_ref=skill_ref,
    )

    head_exists = state_kwargs.get("head_content_text") is not None
    preview = head_exists and marker and same_repo and flag == "true"
    expected = with_preview if preview else without_preview
    assert result.returncode == (1 if expected is None else 0), result.stderr
    if expected is None:
        assert "::error::" in result.stdout
    assert outputs == (expected or {})


@pytest.mark.parametrize(
    "text",
    [
        f"{MARKER} first line\nname: caller\n",
        f"name: caller\n{MARKER} last line without a line feed",
        f"name: caller\n    {MARKER} indented\n",
        f"on: pull_request {MARKER} behind a value\n",
        f"name: caller\n{MARKER}\n",
        f"name: caller\n{MARKER}no-blank-behind\n",
        f"name: caller\r\n{MARKER} windows lines\r\n",
    ],
    ids=["first", "last", "indented", "behind-a-value", "alone", "no-blank", "windows"],
)
def test_marker_counts_wherever_the_file_carries_it(text: str, tmp_path) -> None:
    """The rule asks that the file carries the marker, and names no place for it."""
    result, outputs, _ = compare_caller(
        HOST,
        tmp_path,
        caller_routes(
            head_sha_blob="blob-head",
            default_sha_blob="blob-default",
            head_content_text=text,
        ),
        allow_branch_preview="true",
        skill_ref="main",
    )

    assert result.returncode == 0, result.stdout
    assert outputs == PREVIEW


@pytest.mark.parametrize(
    "stranger",
    # The neighbors of the three ranges of a hexadecimal digit, and some signs.
    ["/", ":", "@", "G", "`", "g", ".", "-", "_", " ", "\u00e4"],
)
@pytest.mark.parametrize("place", [0, 20, 39], ids=["first", "inside", "last"])
def test_one_other_character_spoils_a_skill_sha(
    place: int, stranger: str, tmp_path
) -> None:
    """Each of the 40 characters has to be a hexadecimal digit."""
    skill_ref = BLOB_SHA[:place] + stranger + BLOB_SHA[place + 1 :]
    result, outputs, _ = compare_caller(
        HOST, tmp_path, caller_routes(), skill_ref=skill_ref
    )

    assert result.returncode == 1
    assert "::error::" in result.stdout
    assert outputs == {}


@pytest.mark.parametrize(
    ("head_repo", "base_repo", "expected"),
    [
        ("other/widget", "other/widget", PREVIEW),
        (REPO, "other/widget", SKIPPED),
        ("other/widget", REPO, SKIPPED),
    ],
    ids=["same", "head-is-the-repository", "base-is-the-repository"],
)
def test_head_repository_is_compared_with_the_base_repository(
    head_repo: str, base_repo: str, expected: dict[str, str], tmp_path
) -> None:
    """The repository the workflow runs in decides nothing here."""
    result, outputs, _ = compare_caller(
        HOST,
        tmp_path,
        caller_routes(
            head_sha_blob="blob-head",
            default_sha_blob="blob-default",
            head_content_text=BETA_WORKFLOW_TEXT,
        ),
        allow_branch_preview="true",
        head_repo=head_repo,
        base_repo=base_repo,
    )

    assert result.returncode == 0, result.stderr
    assert outputs == expected
