"""Compliance evidence: caller-workflow default-branch validation agrees across PR surfaces.

Both `claude-code-review.yml` and `outcomeeng-verification.yml` carry
`Compare caller workflow file to default branch` to reject pull-request edits
that tamper with caller inputs outside an authorized exception. Extracted-shell
execution with a mocked `gh` CLI exercises path extraction, whole-name lookup,
matching/missing/mismatched blob checks, `SKILL_REF` SHA enforcement, same-repo
`# BETA TESTER:` preview handling, fork rejection, and API error propagation
(counting a file as missing only on HTTP 404 with message `Not Found`).
"""

from __future__ import annotations

import pytest

from gh_actions_testing.generators.caller_files import (
    BETA_WORKFLOW_TEXT,
    BLOB_SHA,
    CALLER_PATH,
    DEFAULT_BLOB_SHA,
    DEFAULT_BRANCH,
    HEAD_BLOB_SHA,
    HEAD_SHA,
    MARKER,
    REGULAR_WORKFLOW_TEXT,
    REPO,
    VALID_SKILL_SHA,
    WORKFLOW_BLOB_SHA,
    WORKFLOW_SHA,
    caller_routes,
    encoded_content,
)
from gh_actions_testing.generators.near_values import near_values
from gh_actions_testing.harnesses.caller_comparison import (
    HOST,
    WORKFLOWS,
    compare_caller,
)
from gh_actions_testing.harnesses.gh_stub import (
    GhEndpoint,
    GhRoute,
    contents_endpoint,
    contents_lookups,
    http_error,
    json_route,
)
from gh_actions_testing.harnesses.github_commands import has_workflow_command


@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_matching_caller_blobs_emit_matches_true_and_extract_path(
    workflow: str, tmp_path
) -> None:
    """Both workflows extract `path` from `WORKFLOW_REF` and authorize matching blobs."""
    result, outputs, calls, unmatched = compare_caller(workflow, tmp_path, caller_routes())

    assert not unmatched, f"{workflow}: unmatched gh api call(s): {unmatched!r}"
    assert result.returncode == 0, f"{workflow}: failed\n{result.stderr}"
    assert outputs["matches"] == "true"
    if workflow == HOST:
        assert outputs["preview"] == "false"
    assert set(contents_lookups(calls)) == {
        (CALLER_PATH, HEAD_SHA),
        (CALLER_PATH, WORKFLOW_SHA),
        (CALLER_PATH, DEFAULT_BRANCH),
    }


@pytest.mark.parametrize(
    ("scenario", "route_kwargs"),
    [
        (
            "missing on default branch",
            {"head_sha_blob": HEAD_BLOB_SHA, "default_sha_blob": None},
        ),
        (
            "missing at workflow commit",
            {
                "head_sha_blob": BLOB_SHA,
                "default_sha_blob": BLOB_SHA,
                "workflow_sha_blob": None,
            },
        ),
        (
            "missing on default branch and at workflow commit",
            {
                "head_sha_blob": HEAD_BLOB_SHA,
                "default_sha_blob": None,
                "workflow_sha_blob": None,
            },
        ),
        (
            "missing at PR head",
            {
                "head_sha_blob": None,
                "head_content_text": None,
                "default_sha_blob": DEFAULT_BLOB_SHA,
            },
        ),
        (
            "mismatched blobs",
            {"head_sha_blob": HEAD_BLOB_SHA, "default_sha_blob": DEFAULT_BLOB_SHA},
        ),
        (
            "head and default equal, workflow commit differs",
            {
                "head_sha_blob": BLOB_SHA,
                "default_sha_blob": BLOB_SHA,
                "workflow_sha_blob": WORKFLOW_BLOB_SHA,
            },
        ),
        (
            "missing on both sides",
            {
                "head_sha_blob": None,
                "head_content_text": None,
                "default_sha_blob": None,
                "workflow_sha_blob": None,
            },
        ),
    ],
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_missing_or_mismatched_caller_outside_preview_emits_false_with_notice(
    workflow: str, scenario: str, route_kwargs: dict[str, str | None], tmp_path
) -> None:
    """Missing or mismatched caller blobs outside preview skip with `matches=false` and notice."""
    result, outputs, calls, unmatched = compare_caller(
        workflow, tmp_path, caller_routes(**route_kwargs)
    )

    assert not unmatched, f"{workflow}: unmatched gh api call(s): {unmatched!r}"
    assert result.returncode == 0, f"{workflow} ({scenario}): failed\n{result.stderr}"
    assert outputs["matches"] == "false"
    if workflow == HOST:
        assert outputs["preview"] == "false"
    assert has_workflow_command(result.stdout, "notice")
    assert {
        (CALLER_PATH, HEAD_SHA),
        (CALLER_PATH, WORKFLOW_SHA),
        (CALLER_PATH, DEFAULT_BRANCH),
    } <= set(contents_lookups(calls))


@pytest.mark.parametrize("failing_route_key", ["workflow_sha_route", "default_sha_route"])
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_missing_head_file_still_fails_on_error_at_workflow_or_default_lookup(
    workflow: str, failing_route_key: str, tmp_path
) -> None:
    """A missing PR-head file still checks workflow and default refs and propagates API errors."""
    error = http_error("Internal Server Error", 500)
    result, outputs, calls, unmatched = compare_caller(
        workflow,
        tmp_path,
        caller_routes(
            head_sha_blob=None,
            head_content_text=None,
            **{failing_route_key: error},
        ),
    )

    assert not unmatched, f"{workflow}: unmatched gh api call(s): {unmatched!r}"
    assert result.returncode != 0
    assert outputs == {}
    assert error.stderr.strip() in (result.stdout + result.stderr)
    expected_ref = WORKFLOW_SHA if failing_route_key == "workflow_sha_route" else DEFAULT_BRANCH
    lookups = set(contents_lookups(calls))
    assert (CALLER_PATH, HEAD_SHA) in lookups
    assert (CALLER_PATH, expected_ref) in lookups


@pytest.mark.parametrize(
    ("scenario", "route_kwargs"),
    [
        (
            "empty head blob",
            {"head_sha_blob": "", "default_sha_blob": BLOB_SHA},
        ),
        (
            "empty workflow blob",
            {"head_sha_blob": BLOB_SHA, "workflow_sha_blob": "", "default_sha_blob": BLOB_SHA},
        ),
        (
            "empty default blob",
            {"head_sha_blob": BLOB_SHA, "default_sha_blob": ""},
        ),
        (
            "empty blobs on both sides",
            {"head_sha_blob": "", "default_sha_blob": ""},
        ),
        (
            "null head blob",
            {"head_sha_blob": "null", "default_sha_blob": BLOB_SHA},
        ),
        (
            "null workflow blob",
            {"head_sha_blob": BLOB_SHA, "workflow_sha_blob": "null", "default_sha_blob": BLOB_SHA},
        ),
        (
            "null default blob",
            {"head_sha_blob": BLOB_SHA, "default_sha_blob": "null"},
        ),
        (
            "empty stdout on head",
            {
                "head_sha_route": GhRoute(returncode=0, stdout=""),
                "default_sha_blob": BLOB_SHA,
            },
        ),
        (
            "empty stdout on workflow",
            {
                "head_sha_blob": BLOB_SHA,
                "workflow_sha_route": GhRoute(returncode=0, stdout=""),
                "default_sha_blob": BLOB_SHA,
            },
        ),
        (
            "empty stdout on default",
            {
                "head_sha_blob": BLOB_SHA,
                "default_sha_route": GhRoute(returncode=0, stdout=""),
            },
        ),
    ],
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_answer_without_blob_fails_closed_without_output(
    workflow: str, scenario: str, route_kwargs: dict[str, object], tmp_path
) -> None:
    """An exit-0 lookup returning no blob fails closed naming the missing blob with no output."""
    result, outputs, _, unmatched = compare_caller(
        workflow, tmp_path, caller_routes(**route_kwargs)
    )

    assert not unmatched, f"{workflow}: unmatched gh api call(s): {unmatched!r}"
    assert result.returncode != 0, (
        f"{workflow} ({scenario}): expected non-zero exit, got 0"
    )
    assert outputs == {}
    msg = (result.stderr + result.stdout).lower()
    assert "blob" in msg
    for other in ("default branch", "head commit", "workflow commit"):
        assert other not in msg


@pytest.mark.parametrize(
    "route_kwargs",
    [
        {"head_sha_blob": "", "default_sha_blob": BLOB_SHA},
        {"workflow_sha_blob": "", "default_sha_blob": BLOB_SHA},
        {"head_sha_blob": BLOB_SHA, "default_sha_blob": ""},
    ],
    ids=["empty-head-blob", "empty-workflow-blob", "empty-default-blob"],
)
def test_answer_without_blob_fails_closed_even_when_preview_enabled(
    route_kwargs: dict[str, str], tmp_path
) -> None:
    """An answer naming no blob fails closed even when preview conditions are enabled."""
    result, outputs, _, unmatched = compare_caller(
        HOST,
        tmp_path,
        caller_routes(**route_kwargs, head_content_text=BETA_WORKFLOW_TEXT),
        allow_branch_preview="true",
        head_repo=REPO,
        base_repo=REPO,
        skill_ref="main",
    )

    assert not unmatched, f"{HOST}: unmatched gh api call(s): {unmatched!r}"
    assert result.returncode != 0
    assert outputs == {}
    msg = (result.stderr + result.stdout).lower()
    assert "blob" in msg
    for other in ("default branch", "head commit", "workflow commit"):
        assert other not in msg


@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_empty_head_sha_fails_closed_without_output(workflow: str, tmp_path) -> None:
    """An empty `HEAD_SHA` fails closed naming the missing head commit and writes no output."""
    result, outputs, _, unmatched = compare_caller(
        workflow,
        tmp_path,
        caller_routes(head_sha_blob=HEAD_BLOB_SHA, default_sha_blob=BLOB_SHA),
        head_sha="",
    )

    assert not unmatched, f"{workflow}: unmatched gh api call(s): {unmatched!r}"
    assert result.returncode != 0
    assert outputs == {}
    msg = (result.stderr + result.stdout).lower()
    assert "head commit" in msg
    for other in ("blob", "default branch", "workflow commit"):
        assert other not in msg


@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_empty_workflow_sha_fails_closed_without_output(
    workflow: str, tmp_path
) -> None:
    """An empty `WORKFLOW_SHA` fails closed naming the missing workflow commit and writes no output."""
    result, outputs, _, unmatched = compare_caller(
        workflow,
        tmp_path,
        caller_routes(),
        workflow_sha="",
    )

    assert not unmatched, f"{workflow}: unmatched gh api call(s): {unmatched!r}"
    assert result.returncode != 0
    assert outputs == {}
    msg = (result.stderr + result.stdout).lower()
    assert "workflow commit" in msg
    for other in ("blob", "default branch", "head commit"):
        assert other not in msg


@pytest.mark.parametrize(
    "default_branch_stdout",
    ["", "\n", "null\n"],
    ids=["empty-no-newline", "empty-line", "null"],
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_empty_or_null_default_branch_fails_closed_without_output(
    workflow: str, default_branch_stdout: str, tmp_path
) -> None:
    """An empty or `null` default branch fails closed naming the default branch and writes no output."""
    result, outputs, _, unmatched = compare_caller(
        workflow,
        tmp_path,
        caller_routes(repo_route=GhRoute(returncode=0, stdout=default_branch_stdout)),
    )

    assert not unmatched, f"{workflow}: unmatched gh api call(s): {unmatched!r}"
    assert result.returncode != 0
    assert outputs == {}
    msg = (result.stderr + result.stdout).lower()
    assert "default branch" in msg
    for other in ("blob", "head commit", "workflow commit"):
        assert other not in msg


@pytest.mark.parametrize(
    ("caller_path", "other_path"),
    [
        (".github/workflows/ci.yml#x.yml", ".github/workflows/ci.yml"),
        (".github/workflows/ci.yml?ref=main&x=.yml", ".github/workflows/ci.yml"),
        (".github/workflows/ci.yml?x=1", ".github/workflows/ci.yml"),
        (".github/workflows/ci%2eyml", ".github/workflows/ci.yml"),
        (".github/workflows/{branch}.yml", ".github/workflows/main.yml"),
        (".github/workflows/:repo.yml", ".github/workflows/widget.yml"),
        (".github/workflows/:repo/ci.yml", ".github/workflows/widget/ci.yml"),
    ],
    ids=[
        "hash",
        "query-with-ref",
        "query",
        "percent-escape",
        "branch-placeholder",
        "repo-placeholder-file",
        "repo-placeholder-dir",
    ],
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_caller_lookup_reads_whole_file_name_not_another_file(
    workflow: str, caller_path: str, other_path: str, tmp_path
) -> None:
    """Special characters and `gh` placeholders in the caller path stay part of the looked-up file name."""
    routes: dict[tuple[str | GhEndpoint, str | None], GhRoute] = {
        (contents_endpoint(REPO, other_path, HEAD_SHA), None): json_route(
            {"sha": BLOB_SHA}
        ),
        (contents_endpoint(REPO, other_path, WORKFLOW_SHA), None): json_route(
            {"sha": BLOB_SHA}
        ),
        (contents_endpoint(REPO, other_path, DEFAULT_BRANCH), None): json_route(
            {"sha": BLOB_SHA}
        ),
        **caller_routes(
            caller_path=caller_path,
            head_sha_blob=HEAD_BLOB_SHA,
            default_sha_blob=None,
        ),
    }

    result, outputs, _, unmatched = compare_caller(
        workflow,
        tmp_path,
        routes,
        workflow_ref=f"{REPO}/{caller_path}@refs/pull/42/merge",
    )

    assert not unmatched, f"{workflow}: unmatched gh api call(s): {unmatched!r}"
    assert result.returncode == 0, result.stderr
    assert outputs["matches"] == "false"
    if workflow == HOST:
        assert outputs["preview"] == "false"
    assert has_workflow_command(result.stdout, "notice")


@pytest.mark.parametrize(
    "caller_path",
    [
        ".github/workflows/ci.yml#x.yml",
        ".github/workflows/ci.yml?ref=main&x=.yml",
        ".github/workflows/ci%2eyml",
        ".github/workflows/100%x.yml",
        ".github/workflows/my review.yml",
        ".github/workflows/my  review.yml",
        '.github/workflows/a"b.yml',
        ".github/workflows/a\\b.yml",
        ".github/workflows/a*b.yml",
        ".github/workflows/Review.yml",
        ".github/workflows/Verify.yaml",
        ".github/workflows/$(echo pwn).yml",
        ".github/workflows/a+b&c=d.yml",
        ".github/workflows/{branch}.yml",
        ".github/workflows/:repo.yml",
        ".github/workflows/pr\u00fcfen.yml",
    ],
    ids=[
        "hash",
        "query",
        "percent-hex",
        "percent-raw",
        "space",
        "two-spaces",
        "double-quote",
        "backslash",
        "glob-star",
        "uppercase-path",
        "yaml-extension",
        "command-sub",
        "plus-amp-eq",
        "branch-placeholder",
        "repo-placeholder",
        "non-ascii",
    ],
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_matching_caller_with_special_characters_in_path_succeeds(
    workflow: str, caller_path: str, tmp_path
) -> None:
    """A caller file whose name holds special or non-ASCII characters matches itself across refs."""
    result, outputs, calls, unmatched = compare_caller(
        workflow,
        tmp_path,
        caller_routes(
            caller_path=caller_path,
            head_sha_blob=BLOB_SHA,
            default_sha_blob=BLOB_SHA,
        ),
        workflow_ref=f"{REPO}/{caller_path}@refs/pull/42/merge",
    )

    assert not unmatched, f"{workflow}: unmatched gh api call(s): {unmatched!r}"
    assert result.returncode == 0, result.stderr
    assert outputs["matches"] == "true"
    assert set(contents_lookups(calls)) == {
        (caller_path, HEAD_SHA),
        (caller_path, WORKFLOW_SHA),
        (caller_path, DEFAULT_BRANCH),
    }


@pytest.mark.parametrize(
    ("default_branch", "other_branch"),
    [
        ("main#other", "main"),
        ("main&x=1", "main"),
        ("main%23other", "main#other"),
        ("main+1", "main 1"),
        ("release/2.x", "release"),
    ],
    ids=["hash", "amp", "percent", "plus", "slash"],
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_default_branch_ref_is_encoded_whole(
    workflow: str, default_branch: str, other_branch: str, tmp_path
) -> None:
    """Special characters in the default branch name stay part of the queried ref."""
    routes: dict[tuple[str | GhEndpoint, str | None], GhRoute] = {
        (contents_endpoint(REPO, CALLER_PATH, other_branch), None): json_route(
            {"sha": BLOB_SHA}
        ),
        **caller_routes(
            default_branch=default_branch,
            head_sha_blob=BLOB_SHA,
            default_sha_blob=DEFAULT_BLOB_SHA,
        ),
    }

    result, outputs, _, unmatched = compare_caller(workflow, tmp_path, routes)

    assert not unmatched, f"{workflow}: unmatched gh api call(s): {unmatched!r}"
    assert result.returncode == 0, result.stderr
    assert outputs["matches"] == "false"
    assert has_workflow_command(result.stdout, "notice")


@pytest.mark.parametrize(
    "default_branch", ["develop", "release/2.x", "mains", "Main", "Release/2.X"]
)
@pytest.mark.parametrize(
    ("default_blob", "matches"), [(BLOB_SHA, "true"), (DEFAULT_BLOB_SHA, "false")]
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_file_is_compared_with_the_default_branch_github_names(
    workflow: str, default_blob: str, matches: str, default_branch: str, tmp_path
) -> None:
    """A repository may call its default branch anything, preserving letter case."""
    result, outputs, calls, unmatched = compare_caller(
        workflow,
        tmp_path,
        caller_routes(
            default_branch=default_branch,
            head_sha_blob=BLOB_SHA,
            default_sha_blob=default_blob,
        ),
    )

    assert not unmatched, f"{workflow}: unmatched gh api call(s): {unmatched!r}"
    assert result.returncode == 0, result.stderr
    assert outputs["matches"] == matches
    assert (CALLER_PATH, default_branch) in contents_lookups(calls)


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
    result, outputs, _, unmatched = compare_caller(
        workflow,
        tmp_path,
        caller_routes(caller_path=caller_path),
        workflow_ref=f"{REPO}/{caller_path}@{ref}",
    )

    assert not unmatched, f"{workflow}: unmatched gh api call(s): {unmatched!r}"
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
    """The three blobs are compared whole, whichever side holds the longer one."""
    for name, head, workflow_blob, default in (
        ("a", near, BLOB_SHA, BLOB_SHA),
        ("b", BLOB_SHA, BLOB_SHA, near),
        ("c", BLOB_SHA, near, BLOB_SHA),
    ):
        result, outputs, _, unmatched = compare_caller(
            workflow,
            tmp_path / name,
            caller_routes(
                head_sha_blob=head,
                workflow_sha_blob=workflow_blob,
                default_sha_blob=default,
            ),
        )

        assert not unmatched, f"{workflow}: unmatched gh api call(s): {unmatched!r}"
        assert result.returncode == 0, result.stderr
        assert outputs["matches"] == "false", (
            f"{head!r} / {workflow_blob!r} / {default!r} matched"
        )
        assert has_workflow_command(result.stdout, "notice")


@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_unknown_head_commit_fails_without_output(workflow: str, tmp_path) -> None:
    """A 404 with a message other than `Not Found` fails the step with no output."""
    error = http_error(f"No commit found for the ref {HEAD_SHA}", 404)
    result, outputs, _, unmatched = compare_caller(
        workflow,
        tmp_path,
        caller_routes(head_content_route=error, head_sha_route=error),
    )

    assert not unmatched, f"{workflow}: unmatched gh api call(s): {unmatched!r}"
    assert result.returncode != 0
    assert outputs == {}
    assert error.stderr.strip() in (result.stdout + result.stderr)


@pytest.mark.parametrize("status", [403, 500, 502])
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_same_error_on_both_sides_fails_without_output(
    workflow: str, status: int, tmp_path
) -> None:
    """Two failed lookups return the same text and fail closed with no output."""
    error = http_error("Server Error", status)
    result, outputs, _, unmatched = compare_caller(
        workflow,
        tmp_path,
        caller_routes(
            head_content_route=error, head_sha_route=error, default_sha_route=error
        ),
    )

    assert not unmatched, f"{workflow}: unmatched gh api call(s): {unmatched!r}"
    assert result.returncode != 0
    assert outputs == {}
    assert error.stderr.strip() in (result.stdout + result.stderr)


@pytest.mark.parametrize(
    "repo_err",
    [http_error("Server Error", 502), http_error("Not Found", 404)],
    ids=["server-error-502", "not-found-404"],
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_unknown_default_branch_fails_without_output(
    workflow: str, repo_err: GhRoute, tmp_path
) -> None:
    """Without the default branch (including a 404 on the repository lookup) the step fails with no output."""
    result, outputs, _, unmatched = compare_caller(
        workflow, tmp_path, caller_routes(repo_route=repo_err)
    )

    assert not unmatched, f"{workflow}: unmatched gh api call(s): {unmatched!r}"
    assert result.returncode != 0
    assert outputs == {}
    assert repo_err.stderr.strip() in (result.stdout + result.stderr)


@pytest.mark.parametrize(
    "route_kwargs",
    [
        {
            "head_sha_blob": HEAD_BLOB_SHA,
            "default_sha_blob": None,
            "head_content_text": BETA_WORKFLOW_TEXT,
        },
        {
            "head_sha_blob": HEAD_BLOB_SHA,
            "default_sha_blob": DEFAULT_BLOB_SHA,
            "head_content_text": BETA_WORKFLOW_TEXT,
        },
        {
            # The marker stands across the end of the first base64 line.
            "head_sha_blob": HEAD_BLOB_SHA,
            "default_sha_blob": DEFAULT_BLOB_SHA,
            "head_content_text": f"name: {'c' * 30}\n{BETA_WORKFLOW_TEXT}",
        },
    ],
)
def test_verification_host_admits_beta_tester_same_repo_preview(
    route_kwargs: dict[str, str | None], tmp_path
) -> None:
    """Same-repo `# BETA TESTER:` preview allows non-SHA `SKILL_REF` and sets `preview=true`."""
    result, outputs, _, unmatched = compare_caller(
        HOST,
        tmp_path,
        caller_routes(**route_kwargs),
        allow_branch_preview="true",
        head_repo=REPO,
        base_repo=REPO,
        skill_ref="main",
    )

    assert not unmatched, f"{HOST}: unmatched gh api call(s): {unmatched!r}"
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
        head_sha_blob=HEAD_BLOB_SHA,
        default_sha_blob=DEFAULT_BLOB_SHA,
        head_content_text=head_content_text,
    )

    non_sha_result, non_sha_outputs, _, non_sha_unmatched = compare_caller(
        HOST,
        tmp_path / "non-sha",
        routes,
        allow_branch_preview=allow_branch_preview,
        head_repo=head_repo,
        base_repo=REPO,
        skill_ref="main",
    )
    assert not non_sha_unmatched, (
        f"{HOST}: unmatched gh api call(s): {non_sha_unmatched!r}"
    )
    assert non_sha_result.returncode == 1
    assert has_workflow_command(non_sha_result.stdout, "error")
    assert non_sha_outputs == {}

    sha_result, sha_outputs, _, sha_unmatched = compare_caller(
        HOST,
        tmp_path / "sha",
        routes,
        allow_branch_preview=allow_branch_preview,
        head_repo=head_repo,
        base_repo=REPO,
        skill_ref=VALID_SKILL_SHA,
    )
    assert not sha_unmatched, f"{HOST}: unmatched gh api call(s): {sha_unmatched!r}"
    assert sha_result.returncode == 0
    assert sha_outputs["matches"] == "false"
    assert sha_outputs["preview"] == "false"
    assert has_workflow_command(sha_result.stdout, "notice")


@pytest.mark.parametrize(
    "content_stdout",
    ["", "\n", "null\n"],
    ids=["empty-no-newline", "empty-line", "null"],
)
def test_verification_host_rejects_empty_or_null_head_content_for_preview(
    content_stdout: str, tmp_path
) -> None:
    """A preview with empty or `null` head content is refused cleanly."""
    routes = caller_routes(
        head_sha_blob=HEAD_BLOB_SHA,
        default_sha_blob=DEFAULT_BLOB_SHA,
        head_content_route=GhRoute(returncode=0, stdout=content_stdout),
    )

    non_sha_result, non_sha_outputs, _, non_sha_unmatched = compare_caller(
        HOST,
        tmp_path / "non-sha",
        routes,
        allow_branch_preview="true",
        head_repo=REPO,
        base_repo=REPO,
        skill_ref="main",
    )
    assert not non_sha_unmatched, (
        f"{HOST}: unmatched gh api call(s): {non_sha_unmatched!r}"
    )
    assert non_sha_result.returncode == 1
    assert has_workflow_command(non_sha_result.stdout, "error")
    assert non_sha_outputs == {}

    sha_result, sha_outputs, _, sha_unmatched = compare_caller(
        HOST,
        tmp_path / "sha",
        routes,
        allow_branch_preview="true",
        head_repo=REPO,
        base_repo=REPO,
        skill_ref=VALID_SKILL_SHA,
    )
    assert not sha_unmatched, f"{HOST}: unmatched gh api call(s): {sha_unmatched!r}"
    assert sha_result.returncode == 0
    assert sha_outputs == SKIPPED
    assert has_workflow_command(sha_result.stdout, "notice")


@pytest.mark.parametrize(
    "prefix_text",
    [
        BETA_WORKFLOW_TEXT,
        "name: caller\n# BETA TESTER: preview\n",
    ],
    ids=["padded-prefix", "unpadded-prefix"],
)
@pytest.mark.parametrize(
    "corrupt_tail",
    ["!!!\n", "A\n", "===\n"],
    ids=["invalid-chars", "truncated-byte", "bad-padding"],
)
def test_verification_host_rejects_undecodable_head_content_for_preview(
    prefix_text: str, corrupt_tail: str, tmp_path
) -> None:
    """A head file whose base64 content cannot be decoded whole admits no preview."""
    corrupt_content = encoded_content(prefix_text) + corrupt_tail
    routes = caller_routes(
        head_sha_blob=HEAD_BLOB_SHA,
        default_sha_blob=DEFAULT_BLOB_SHA,
        head_content_route=GhRoute(returncode=0, stdout=corrupt_content),
    )

    non_sha_result, non_sha_outputs, _, non_sha_unmatched = compare_caller(
        HOST,
        tmp_path / "non-sha",
        routes,
        allow_branch_preview="true",
        head_repo=REPO,
        base_repo=REPO,
        skill_ref="main",
    )
    assert not non_sha_unmatched, (
        f"{HOST}: unmatched gh api call(s): {non_sha_unmatched!r}"
    )
    assert non_sha_result.returncode == 1
    assert has_workflow_command(non_sha_result.stdout, "error")
    assert non_sha_outputs == {}

    sha_result, sha_outputs, _, sha_unmatched = compare_caller(
        HOST,
        tmp_path / "sha",
        routes,
        allow_branch_preview="true",
        head_repo=REPO,
        base_repo=REPO,
        skill_ref=VALID_SKILL_SHA,
    )
    assert not sha_unmatched, f"{HOST}: unmatched gh api call(s): {sha_unmatched!r}"
    assert sha_result.returncode == 0
    assert sha_outputs == SKIPPED
    assert has_workflow_command(sha_result.stdout, "notice")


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
    result, outputs, _, unmatched = compare_caller(
        HOST,
        tmp_path,
        caller_routes(
            head_sha_blob=HEAD_BLOB_SHA,
            default_sha_blob=DEFAULT_BLOB_SHA,
            head_content_text=f"name: caller\n{marker} preview\non: pull_request\n",
        ),
        allow_branch_preview=near if condition == "flag" else "true",
        head_repo=near if condition == "head repository" else REPO,
    )

    assert not unmatched, f"{HOST}: unmatched gh api call(s): {unmatched!r}"
    assert result.returncode == 0, result.stderr
    assert outputs == {"matches": "false", "preview": "false"}
    assert has_workflow_command(result.stdout, "notice")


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
    result, outputs, _, unmatched = compare_caller(
        HOST, tmp_path, caller_routes(), skill_ref=skill_ref
    )

    assert not unmatched, f"{HOST}: unmatched gh api call(s): {unmatched!r}"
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
    result, outputs, _, unmatched = compare_caller(
        HOST,
        tmp_path,
        caller_routes(),
        allow_branch_preview="false",
        skill_ref=bad_ref,
    )

    assert not unmatched, f"{HOST}: unmatched gh api call(s): {unmatched!r}"
    assert result.returncode == 1
    assert has_workflow_command(result.stdout, "error")
    assert outputs == {}


@pytest.mark.parametrize(
    "api_err",
    [
        http_error("Internal Server Error", 500),
        http_error("Resource not accessible by integration", 403),
        http_error("Upstream Not Found", 502),
        http_error("Not Found", 400),
        http_error("Not Found", 410),
        http_error("", 404),
        http_error("Something Not Found", 404),
        http_error("not found", 404),
        http_error("Branch not found", 404),
        http_error(f"No commit found for the ref {HEAD_SHA}", 404),
        GhRoute(
            returncode=1,
            stderr="gh: Internal Server Error (HTTP 500)\nsecond line of error\n",
        ),
        GhRoute(returncode=1, stderr="prefix gh: Not Found (HTTP 404)\n"),
        GhRoute(returncode=1, stderr="gh: Not Found (HTTP 404) suffix\n"),
        GhRoute(
            returncode=1,
            stderr="gh: upstream said gh: Not Found (HTTP 404) (HTTP 502)\n",
        ),
        GhRoute(returncode=44, stderr="gh: Internal Server Error (HTTP 500)\n"),
        GhRoute(returncode=44, stderr="status 44 failure\n"),
        GhRoute(returncode=2, stderr="the request was canceled\n"),
        GhRoute(returncode=4, stderr="To get started with GitHub CLI, please run:\n"),
    ],
    ids=[
        "server-error",
        "forbidden",
        "not-found-in-another-error",
        "not-found-400",
        "not-found-410",
        "bare-404",
        "something-not-found-404",
        "lowercase-not-found-404",
        "branch-not-found-404",
        "unknown-commit-404",
        "two-line-error",
        "not-found-with-prefix",
        "not-found-with-suffix",
        "not-found-inside-502",
        "status-44-server-error",
        "status-44-plain",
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
        (HOST, "workflow_sha_route"),
        (HOST, "default_sha_route"),
        ("claude-code-review.yml", "repo_route"),
        ("claude-code-review.yml", "head_sha_route"),
        ("claude-code-review.yml", "workflow_sha_route"),
        ("claude-code-review.yml", "default_sha_route"),
    ],
)
def test_both_workflows_propagate_non_404_and_other_404_api_errors(
    workflow: str, failing_route_key: str, api_err: GhRoute, tmp_path
) -> None:
    """Only HTTP 404 `Not Found` counts as a missing file; every other error fails closed."""
    route_kwargs: dict[str, object] = {failing_route_key: api_err}
    compare_kwargs: dict[str, str] = {}
    if failing_route_key == "head_content_route":
        route_kwargs["head_sha_blob"] = HEAD_BLOB_SHA
        route_kwargs["default_sha_blob"] = DEFAULT_BLOB_SHA
        compare_kwargs["allow_branch_preview"] = "true"

    result, outputs, _, unmatched = compare_caller(
        workflow,
        tmp_path,
        caller_routes(**route_kwargs),
        **compare_kwargs,
    )

    assert not unmatched, f"{workflow}: unmatched gh api call(s): {unmatched!r}"
    assert result.returncode != 0
    assert outputs == {}
    assert api_err.stderr.strip() in (result.stdout + result.stderr)


@pytest.mark.parametrize(
    "api_err",
    [
        http_error("Internal Server Error", 500),
        http_error("Resource not accessible by integration", 403),
        http_error("Branch not found", 404),
    ],
    ids=["server-error", "forbidden", "branch-not-found-404"],
)
@pytest.mark.parametrize("skill_ref", ["main", VALID_SKILL_SHA], ids=["floating", "sha"])
@pytest.mark.parametrize(
    "failing_route_key",
    ["repo_route", "head_sha_route", "workflow_sha_route", "default_sha_route"],
)
def test_verification_host_propagates_api_errors_even_with_full_preview_conditions(
    failing_route_key: str, skill_ref: str, api_err: GhRoute, tmp_path
) -> None:
    """API errors at any lookup fail closed on the host even when preview conditions all hold."""
    result, outputs, _, unmatched = compare_caller(
        HOST,
        tmp_path,
        caller_routes(
            head_content_text=BETA_WORKFLOW_TEXT,
            **{failing_route_key: api_err},
        ),
        allow_branch_preview="true",
        head_repo=REPO,
        base_repo=REPO,
        skill_ref=skill_ref,
    )

    assert not unmatched, f"{HOST}: unmatched gh api call(s): {unmatched!r}"
    assert result.returncode != 0
    assert outputs == {}
    assert api_err.stderr.strip() in (result.stdout + result.stderr)


# What the rule gives for the state of the caller's file across the three commits, when
# the three conditions of a preview hold and when one of them does not. The skill
# ref is a full SHA or a branch. None stands for a run that fails.
MATCH = {"matches": "true", "preview": "false"}
PREVIEW = {"matches": "true", "preview": "true"}
SKIPPED = {"matches": "false", "preview": "false"}
STATES = {
    "same": {
        "head_sha_blob": BLOB_SHA,
        "workflow_sha_blob": BLOB_SHA,
        "default_sha_blob": BLOB_SHA,
    },
    "different": {
        "head_sha_blob": HEAD_BLOB_SHA,
        "workflow_sha_blob": BLOB_SHA,
        "default_sha_blob": BLOB_SHA,
    },
    "default-differs": {
        "head_sha_blob": HEAD_BLOB_SHA,
        "workflow_sha_blob": HEAD_BLOB_SHA,
        "default_sha_blob": DEFAULT_BLOB_SHA,
    },
    "workflow-differs": {
        "head_sha_blob": BLOB_SHA,
        "workflow_sha_blob": WORKFLOW_BLOB_SHA,
        "default_sha_blob": BLOB_SHA,
    },
    "not-on-default": {
        "head_sha_blob": BLOB_SHA,
        "workflow_sha_blob": BLOB_SHA,
        "default_sha_blob": None,
    },
    "not-at-workflow": {
        "head_sha_blob": BLOB_SHA,
        "workflow_sha_blob": None,
        "default_sha_blob": BLOB_SHA,
    },
    "not-on-default-or-workflow": {
        "head_sha_blob": BLOB_SHA,
        "workflow_sha_blob": None,
        "default_sha_blob": None,
    },
    "not-on-head": {
        "head_sha_blob": None,
        "head_content_text": None,
        "workflow_sha_blob": BLOB_SHA,
        "default_sha_blob": BLOB_SHA,
    },
    "not-on-either": {
        "head_sha_blob": None,
        "head_content_text": None,
        "workflow_sha_blob": None,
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
        ("default-differs", VALID_SKILL_SHA, PREVIEW, SKIPPED),
        ("default-differs", "main", PREVIEW, None),
        ("workflow-differs", VALID_SKILL_SHA, PREVIEW, SKIPPED),
        ("workflow-differs", "main", PREVIEW, None),
        ("not-on-default", VALID_SKILL_SHA, PREVIEW, SKIPPED),
        ("not-on-default", "main", PREVIEW, None),
        ("not-at-workflow", VALID_SKILL_SHA, PREVIEW, SKIPPED),
        ("not-at-workflow", "main", PREVIEW, None),
        ("not-on-default-or-workflow", VALID_SKILL_SHA, PREVIEW, SKIPPED),
        ("not-on-default-or-workflow", "main", PREVIEW, None),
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
    result, outputs, _, unmatched = compare_caller(
        HOST,
        tmp_path,
        caller_routes(**state_kwargs),
        allow_branch_preview=flag,
        head_repo=REPO if same_repo else "fork/widget",
        skill_ref=skill_ref,
    )

    assert not unmatched, f"{HOST}: unmatched gh api call(s): {unmatched!r}"
    head_exists = state_kwargs.get("head_content_text") is not None
    preview = head_exists and marker and same_repo and flag == "true"
    expected = with_preview if preview else without_preview
    assert result.returncode == (1 if expected is None else 0), result.stderr
    if expected is None:
        assert has_workflow_command(result.stdout, "error")
    elif expected == SKIPPED:
        assert has_workflow_command(result.stdout, "notice")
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
    result, outputs, _, unmatched = compare_caller(
        HOST,
        tmp_path,
        caller_routes(
            head_sha_blob=HEAD_BLOB_SHA,
            default_sha_blob=DEFAULT_BLOB_SHA,
            head_content_text=text,
        ),
        allow_branch_preview="true",
        skill_ref="main",
    )

    assert not unmatched, f"{HOST}: unmatched gh api call(s): {unmatched!r}"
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
    result, outputs, _, unmatched = compare_caller(
        HOST, tmp_path, caller_routes(), skill_ref=skill_ref
    )

    assert not unmatched, f"{HOST}: unmatched gh api call(s): {unmatched!r}"
    assert result.returncode == 1
    assert has_workflow_command(result.stdout, "error")
    assert outputs == {}


@pytest.mark.parametrize(
    ("head_repo", "base_repo", "expected"),
    [
        ("other/widget", "other/widget", PREVIEW),
        (REPO, "other/widget", SKIPPED),
        ("other/widget", REPO, SKIPPED),
        ("", "", SKIPPED),
    ],
    ids=[
        "same",
        "head-is-the-repository",
        "base-is-the-repository",
        "both-empty",
    ],
)
def test_head_repository_is_compared_with_the_base_repository(
    head_repo: str, base_repo: str, expected: dict[str, str], tmp_path
) -> None:
    """The repository the workflow runs in decides nothing here; two empty names are not equal."""
    result, outputs, _, unmatched = compare_caller(
        HOST,
        tmp_path,
        caller_routes(
            head_sha_blob=HEAD_BLOB_SHA,
            default_sha_blob=DEFAULT_BLOB_SHA,
            head_content_text=BETA_WORKFLOW_TEXT,
        ),
        allow_branch_preview="true",
        head_repo=head_repo,
        base_repo=base_repo,
    )

    assert not unmatched, f"{HOST}: unmatched gh api call(s): {unmatched!r}"
    assert result.returncode == 0, result.stderr
    assert outputs == expected
    if expected == SKIPPED:
        assert has_workflow_command(result.stdout, "notice")


def test_two_empty_repositories_reject_floating_skill_ref(tmp_path) -> None:
    """Two empty repository names do not admit a preview or a floating `SKILL_REF`."""
    result, outputs, _, unmatched = compare_caller(
        HOST,
        tmp_path,
        caller_routes(
            head_sha_blob=HEAD_BLOB_SHA,
            default_sha_blob=DEFAULT_BLOB_SHA,
            head_content_text=BETA_WORKFLOW_TEXT,
        ),
        allow_branch_preview="true",
        head_repo="",
        base_repo="",
        skill_ref="main",
    )

    assert not unmatched, f"{HOST}: unmatched gh api call(s): {unmatched!r}"
    assert result.returncode == 1
    assert has_workflow_command(result.stdout, "error")
    assert outputs == {}
