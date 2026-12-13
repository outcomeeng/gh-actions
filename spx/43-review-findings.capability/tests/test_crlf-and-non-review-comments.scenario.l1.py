"""Scenario evidence: CRLF line normalization and non-review comment handling."""

from __future__ import annotations

import pytest

from gh_actions.review_findings import (
    DEFAULT_REVIEWER,
    PathKind,
    build,
    parse_comment,
)
from gh_actions_testing.harnesses.review_comments import (
    comment_from_fixture,
    crlf_comment_from_fixture,
    crlf_fixture_body,
    fixture_body,
)


def test_crlf_finding_comment_normalizes_before_header_and_field_matching() -> None:
    crlf_body = crlf_fixture_body("finding_multiline_fields.txt")
    lf_body = fixture_body("finding_multiline_fields.txt")
    assert "\r\n" in crlf_body

    findings, is_clean = parse_comment(crlf_body)

    assert is_clean is False
    assert len(findings) == 2
    assert findings[0].severity == "blocking"
    assert findings[0].concern == "evidence"
    assert findings[0].file == "src/domains/verify/verify.ts"
    assert findings[0].line == "351"
    assert findings[0].path_kind is PathKind.CODE
    assert (
        findings[0].fields["evidence"]
        == "First line of evidence\ncontinues on a second line."
    )
    assert findings[1].severity == "debt"
    assert findings[1].concern == "consistency"
    assert findings[1].file == "spx/21-example.enabler/example.md"
    assert findings[1].line == "12"
    assert findings[1].path_kind is PathKind.SPEC
    assert all("\r" not in f.raw and "\r" not in f.location_raw for f in findings)
    assert all("\r" not in val for f in findings for val in f.fields.values())
    assert (findings, is_clean) == parse_comment(lf_body)


def test_crlf_clean_review_comment_parses_as_clean_pass() -> None:
    crlf_body = crlf_fixture_body("no_findings.txt")
    assert "\r\n" in crlf_body

    findings, is_clean = parse_comment(crlf_body)

    assert findings == []
    assert is_clean is True


@pytest.mark.parametrize(
    "fixture",
    [
        "non_review_prose.txt",
        "non_review_midbody_no_findings.txt",
        "non_review_heading.txt",
        "non_review_empty.txt",
    ],
)
def test_non_review_comment_returns_empty_and_not_clean(fixture: str) -> None:
    lf_findings, lf_clean = parse_comment(fixture_body(fixture))
    crlf_findings, crlf_clean = parse_comment(crlf_fixture_body(fixture))

    assert lf_findings == []
    assert lf_clean is False
    assert crlf_findings == []
    assert crlf_clean is False


def test_build_ignores_non_review_comments_when_counting_clean_passes() -> None:
    non_review_only = {
        11: [
            comment_from_fixture(
                "non_review_prose.txt", id=1, url="u1", login=DEFAULT_REVIEWER
            ),
            comment_from_fixture(
                "non_review_midbody_no_findings.txt",
                id=2,
                url="u2",
                login=DEFAULT_REVIEWER,
            ),
            crlf_comment_from_fixture(
                "non_review_heading.txt", id=3, url="u3", login=DEFAULT_REVIEWER
            ),
            comment_from_fixture(
                "non_review_empty.txt", id=4, url="u4", login=DEFAULT_REVIEWER
            ),
        ],
    }

    only_non_review_result = build(
        "owner/repo", [11], fetch=lambda _repo, pr: non_review_only[pr]
    )

    assert only_non_review_result["findings"] == []
    assert only_non_review_result["clean_reviews"] == []
    assert only_non_review_result["classification"]["total_findings"] == 0
    assert only_non_review_result["classification"]["clean_review_passes"] == 0

    mixed_comments = {
        **non_review_only,
        12: [
            crlf_comment_from_fixture(
                "no_findings.txt", id=5, url="u5", login=DEFAULT_REVIEWER
            ),
            crlf_comment_from_fixture(
                "finding_multiline_fields.txt",
                id=6,
                url="u6",
                login=DEFAULT_REVIEWER,
            ),
        ],
    }

    mixed_result = build(
        "owner/repo", [11, 12], fetch=lambda _repo, pr: mixed_comments[pr]
    )

    assert mixed_result["classification"]["clean_review_passes"] == 1
    assert [entry["pr"] for entry in mixed_result["clean_reviews"]] == [12]
    assert mixed_result["classification"]["total_findings"] == 2
    assert all("\r" not in entry["raw"] for entry in mixed_result["findings"])
