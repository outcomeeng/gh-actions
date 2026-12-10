"""Scenario evidence: end-to-end extraction over real reviewer comment bodies.

The comment payloads of the retired review format are inert fixture files captured
from the product-tree review gate's own findings on outcomeeng/spx pull requests,
loaded through the ``gh_actions_testing`` review-comments harness. The comments of
posted Review runs are the ones the verification host's own steps write, obtained
through the posted-review-runs harness.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from gh_actions.review_findings import (
    DEFAULT_REVIEWER,
    PathKind,
    build,
    main,
    parse_comment,
)
from gh_actions_testing.harnesses.posted_review_runs import (
    WORKFLOW_TOKEN_LOGIN,
    overflowing,
    posted_body,
    posted_comment,
    rendered_run,
)
from gh_actions_testing.harnesses.review_comments import (
    api_comment,
    comment_from_fixture,
    fixture_body,
)


def test_finding_comment_parses_into_records() -> None:
    findings, is_clean = parse_comment(fixture_body("blocking_evidence.txt"))
    assert not is_clean
    assert len(findings) == 2
    assert all(f.severity == "blocking" and f.concern == "evidence" for f in findings)
    assert findings[0].file is not None and findings[0].file.endswith(
        "evidence-append.md"
    )
    assert findings[0].line == "11"
    assert findings[0].fields["required"].startswith("Either narrow the assertion")


def test_debt_comment_parses_both_entries_with_their_kinds() -> None:
    findings, is_clean = parse_comment(fixture_body("debt_consistency.txt"))
    assert not is_clean
    assert len(findings) == 2

    assert findings[0].severity == "debt"
    assert findings[0].concern == "consistency"
    assert findings[0].file == "src/domains/verify/verify.ts"
    assert findings[0].line == "351"
    assert findings[0].path_kind is PathKind.CODE

    assert findings[1].severity == "debt"
    assert findings[1].concern == "evidence"
    assert findings[1].file == "testing/generators/verify/verify.ts"
    assert findings[1].line is None
    assert findings[1].path_kind is PathKind.TEST


def test_backticked_location_parses_into_a_file_with_no_line() -> None:
    """A backtick-wrapped location trailed by a symbol yields a bare file path.

    `followup_security.txt` cites ``  `path` — `symbol` `` rather than the plain
    `path:line` the other fixtures carry, so the record holds the stripped path,
    no line, and the artifact kind that path resolves to.
    """
    findings, _ = parse_comment(fixture_body("followup_security.txt"))

    assert findings[0].location_raw.startswith("`src/domains/release")
    assert findings[0].file == "src/domains/release/release-notes.ts"
    assert findings[0].line is None
    assert findings[0].path_kind is PathKind.CODE


def test_no_findings_comment_is_a_clean_pass() -> None:
    findings, is_clean = parse_comment(fixture_body("no_findings.txt"))
    assert findings == []
    assert is_clean is True


def test_build_aggregates_counting_only_the_configured_reviewer() -> None:
    comments = {
        7: [
            comment_from_fixture(
                "blocking_evidence.txt", id=1, url="u1", login=DEFAULT_REVIEWER
            ),
            comment_from_fixture(
                "no_findings.txt", id=3, url="u3", login=DEFAULT_REVIEWER
            ),
            comment_from_fixture(
                "blocking_evidence.txt", id=4, url="u4", login="an-author"
            ),
        ],
        9: [
            comment_from_fixture(
                "debt_consistency.txt", id=2, url="u2", login=DEFAULT_REVIEWER
            ),
        ],
    }
    result = build("owner/repo", [7, 9], fetch=lambda _repo, pr: comments[pr])

    classification = result["classification"]
    # PR 7 contributes two blocking/evidence/spec entries; PR 9 two debt entries
    # (consistency/code and evidence/test). The non-reviewer comment on PR 7 and
    # PR 7's clean pass contribute no findings.
    assert classification["total_findings"] == 4
    assert classification["clean_review_passes"] == 1
    assert classification["by_severity"] == {"blocking": 2, "debt": 2}
    assert classification["by_concern"] == {"evidence": 3, "consistency": 1}
    assert classification["by_path_kind"] == {"spec": 2, "code": 1, "test": 1}
    assert classification["by_pr"] == {"7": {"blocking": 2}, "9": {"debt": 2}}


def test_build_filters_by_an_explicitly_configured_reviewer() -> None:
    """The filter follows the configured reviewer rather than the default.

    The reviewer's own comment carries the blocking entries and the default
    reviewer's carries the debt ones, so an extractor that compared against
    `DEFAULT_REVIEWER` instead of the argument would report the other set.
    """
    reviewer = "a-different-reviewer"
    comments = {
        7: [
            comment_from_fixture(
                "blocking_evidence.txt", id=1, url="u1", login=reviewer
            ),
            comment_from_fixture(
                "debt_consistency.txt", id=2, url="u2", login=DEFAULT_REVIEWER
            ),
        ]
    }

    result = build(
        "owner/repo", [7], reviewer=reviewer, fetch=lambda _repo, pr: comments[pr]
    )

    assert result["meta"]["reviewer"] == reviewer
    assert result["classification"]["total_findings"] == 2
    assert result["classification"]["by_severity"] == {"blocking": 2}


def test_build_counts_a_real_rest_payload_under_the_default_reviewer() -> None:
    """The default reviewer login matches the one the REST API really reports.

    The payload is a real captured `repos/{repo}/issues/{pr}/comments` object whose
    author login comes from the fixture rather than from `DEFAULT_REVIEWER`, and
    `build()` runs with no explicit reviewer. If the default drifts from the login
    REST attaches to the reviewer's comments — for instance to the unsuffixed login
    GraphQL reports — the reviewer filter admits nothing and this reports zero.
    """
    comment = api_comment()

    result = build("outcomeeng/spx", [137], fetch=lambda _repo, _pr: [comment])

    assert result["meta"]["reviewer"] == comment.login
    assert result["classification"]["total_findings"] == 3
    assert result["classification"]["by_severity"] == {"debt": 2, "follow-up": 1}


def test_main_writes_a_json_report(tmp_path: Path) -> None:
    out = tmp_path / "report.json"
    comments = {
        7: [
            comment_from_fixture(
                "blocking_evidence.txt", id=1, url="u1", login=DEFAULT_REVIEWER
            ),
        ]
    }

    exit_code = main(
        ["7", "--repo", "owner/repo", "--out", str(out)],
        fetch=lambda _repo, pr: comments[pr],
    )

    assert exit_code == 0
    report = json.loads(out.read_text(encoding="utf-8"))
    assert report["meta"]["repo"] == "owner/repo"
    assert report["classification"]["total_findings"] == 2


def test_main_prints_the_json_report_when_no_out_path_is_given(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Without `--out` the entrypoint writes the same report to stdout."""
    comments = {
        7: [
            comment_from_fixture(
                "blocking_evidence.txt", id=1, url="u1", login=DEFAULT_REVIEWER
            ),
        ]
    }

    exit_code = main(
        ["7", "--repo", "owner/repo"], fetch=lambda _repo, pr: comments[pr]
    )

    assert exit_code == 0
    report = json.loads(capsys.readouterr().out)
    assert report["meta"]["repo"] == "owner/repo"
    assert report["classification"]["total_findings"] == 2


def test_posted_review_run_parses_into_records(tmp_path: Path) -> None:
    """Each finding of the run becomes a record, whatever anchor it carries."""
    body = posted_body(rendered_run("review_run_rejected.json"), tmp_path)

    result = build("owner/repo", [7], fetch=lambda _repo, _pr: [posted_comment(body)])

    on_a_line, on_a_path, on_the_changeset, labelled = result["findings"]

    assert on_a_line["severity"] == "blocking"
    assert on_a_line["location_raw"] == "src/settings.py:2"
    assert on_a_line["file"] == "src/settings.py"
    assert on_a_line["line"] == "2"
    assert on_a_line["path_kind"] is PathKind.CODE
    assert on_a_line["fields"]["summary"] == "load() leaks its file handle"
    assert on_a_line["fields"]["required"] == "open the file in a `with` block."

    assert on_a_path["file"] == "README.md"
    assert on_a_path["line"] is None

    assert on_the_changeset["location_raw"] is None
    assert on_the_changeset["file"] is None
    assert on_the_changeset["line"] is None
    assert on_the_changeset["path_kind"] is None

    # The payload names no path, so the header opening the body locates it.
    assert labelled["severity"] == "debt"
    assert labelled["concern"] == "triage"
    assert labelled["file"] == "src/settings.py"
    assert labelled["line"] == "2-3"
    assert "```python\nreturn text or None\n```" in labelled["fields"]["evidence"]

    assert all(f["pr"] == 7 and f["comment_id"] == 1 for f in result["findings"])
    assert result["clean_reviews"] == []
    assert result["review_runs"][0]["terminal_status"] == "rejected"
    assert result["classification"]["total_findings"] == 4
    assert result["classification"]["unlisted_findings"] == 0
    assert result["classification"]["by_severity"] == {"blocking": 3, "debt": 1}


def test_posted_approved_run_without_findings_is_a_clean_pass(tmp_path: Path) -> None:
    body = posted_body(rendered_run("review_run_approved.json"), tmp_path)

    result = build("owner/repo", [7], fetch=lambda _repo, _pr: [posted_comment(body)])

    assert result["findings"] == []
    assert [c["comment_id"] for c in result["clean_reviews"]] == [1]
    assert result["classification"]["clean_review_passes"] == 1


def test_posted_approved_run_with_findings_is_not_a_clean_pass(tmp_path: Path) -> None:
    body = posted_body(rendered_run("review_run_approved_filed.json"), tmp_path)

    result = build("owner/repo", [7], fetch=lambda _repo, _pr: [posted_comment(body)])

    assert result["classification"]["clean_review_passes"] == 0
    assert result["classification"]["by_severity"] == {"filed": 1}


@pytest.mark.parametrize(
    "name", ["review_run_rejected.json", "review_run_approved_filed.json"]
)
def test_posted_run_whose_findings_were_omitted_is_not_a_clean_pass(
    name: str, tmp_path: Path
) -> None:
    """The host leaves out findings a comment cannot hold; the count still shows."""
    run = rendered_run(name)
    body = posted_body(overflowing(run), tmp_path)

    result = build("owner/repo", [7], fetch=lambda _repo, _pr: [posted_comment(body)])

    assert result["findings"] == []
    assert result["clean_reviews"] == []
    assert result["review_runs"][0]["finding_count"] == run["findingCount"]
    assert result["review_runs"][0]["unlisted_findings"] == run["findingCount"]
    assert result["classification"]["clean_review_passes"] == 0
    assert result["classification"]["unlisted_findings"] == run["findingCount"]


@pytest.mark.parametrize("login", ["an-author", DEFAULT_REVIEWER])
@pytest.mark.parametrize(
    "name", ["review_run_rejected.json", "review_run_approved.json"]
)
def test_posted_run_copied_under_another_login_is_not_a_review(
    name: str, login: str, tmp_path: Path
) -> None:
    body = posted_body(rendered_run(name), tmp_path)
    copied = posted_comment(body, login=login)

    result = build("owner/repo", [7], fetch=lambda _repo, _pr: [copied])

    assert result["findings"] == []
    assert result["review_runs"] == []
    assert result["classification"]["clean_review_passes"] == 0


def test_other_comments_of_the_workflow_token_are_not_reviews(tmp_path: Path) -> None:
    """Every workflow comments under this login, so the login alone is no review."""
    body = posted_body(rendered_run("review_run_rejected.json"), tmp_path)
    token = rendered_run("review_run_rejected.json")["runToken"]
    comments = [
        posted_comment("A workflow's status report."),
        posted_comment(fixture_body("no_findings.txt")),
        posted_comment(fixture_body("blocking_evidence.txt")),
        posted_comment(f"A workflow quoting a review:\n\n{body}"),
        posted_comment(body.replace(f"`{token}`", "`0000`")),
        posted_comment(body.replace("**rejected**", "**approved**")),
    ]

    result = build("owner/repo", [7], fetch=lambda _repo, _pr: comments)

    assert result["findings"] == []
    assert result["review_runs"] == []
    assert result["classification"]["clean_review_passes"] == 0


def test_main_reads_both_review_formats_by_default(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A pull request reviewed before the Review run was posted stays extractable."""
    body = posted_body(rendered_run("review_run_rejected.json"), tmp_path)
    comments = {
        7: [api_comment()],
        9: [posted_comment(body)],
    }

    exit_code = main(
        ["7", "9", "--repo", "owner/repo"], fetch=lambda _repo, pr: comments[pr]
    )

    assert exit_code == 0
    report = json.loads(capsys.readouterr().out)
    assert report["classification"]["by_pr"] == {
        "7": {"debt": 2, "follow-up": 1},
        "9": {"blocking": 3, "debt": 1},
    }


def test_an_explicitly_configured_reviewer_is_the_only_one_read(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The configured login's comments count in either format, and no other's do."""
    reviewer = "a-different-reviewer"
    body = posted_body(rendered_run("review_run_approved_filed.json"), tmp_path)
    comments = [
        posted_comment(body, id=1, login=reviewer),
        comment_from_fixture("blocking_evidence.txt", id=2, login=reviewer),
        posted_comment(body, id=3, login=WORKFLOW_TOKEN_LOGIN),
        comment_from_fixture("debt_consistency.txt", id=4, login=DEFAULT_REVIEWER),
    ]

    main(
        ["7", "--repo", "owner/repo", "--reviewer", reviewer],
        fetch=lambda _repo, _pr: comments,
    )

    report = json.loads(capsys.readouterr().out)
    assert report["classification"]["by_severity"] == {"blocking": 2, "filed": 1}
