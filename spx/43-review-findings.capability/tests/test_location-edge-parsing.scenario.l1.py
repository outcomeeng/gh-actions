"""Scenario evidence: edge-case location parsing and unknown-kind classification."""

from __future__ import annotations

import pytest

from gh_actions.review_findings import (
    DEFAULT_REVIEWER,
    PathKind,
    build,
    classify,
    parse_comment,
)
from gh_actions_testing.harnesses.review_comments import (
    api_comment,
    comment_from_fixture,
    fixture_body,
)


def test_line_range_location_keeps_range_as_line() -> None:
    captured = api_comment()
    captured_findings, captured_clean = parse_comment(captured.body)

    assert captured_clean is False
    assert captured_findings[0].file == "src/domains/release/release-notes.ts"
    assert captured_findings[0].line == "65-67"
    assert captured_findings[0].path_kind is PathKind.CODE

    edge_findings, edge_clean = parse_comment(fixture_body("location_edge_cases.txt"))

    assert edge_clean is False
    assert edge_findings[0].file == "src/domains/release/release-notes.ts"
    assert edge_findings[0].line == "65-67"
    assert edge_findings[0].path_kind is PathKind.CODE


def test_lint_style_path_line_col_is_not_split_as_line_number() -> None:
    findings, _ = parse_comment(fixture_body("location_edge_cases.txt"))

    lint_finding = findings[1]
    assert lint_finding.location_raw == "src/domains/verify/verify.ts:351:12"
    assert lint_finding.file == "src/domains/verify/verify.ts:351:12"
    assert lint_finding.line is None
    assert lint_finding.path_kind is PathKind.CODE


@pytest.mark.parametrize(
    ("index", "suffix"),
    [
        (3, "`"),
        (4, ","),
        (5, ";"),
        (6, "."),
    ],
)
def test_trailing_punctuation_is_stripped_from_cited_paths(
    index: int, suffix: str
) -> None:
    findings, _ = parse_comment(fixture_body("location_edge_cases.txt"))

    finding = findings[index]
    assert finding.location_raw.endswith(suffix)
    assert finding.file == "spx/21-example.enabler/example.md"
    assert finding.line is None
    assert finding.path_kind is PathKind.SPEC


def test_empty_location_yields_none_fields_and_buckets_as_unknown() -> None:
    findings, is_clean = parse_comment(fixture_body("location_empty.txt"))

    assert is_clean is False
    assert len(findings) == 1
    assert findings[0].location_raw == ""
    assert findings[0].file is None
    assert findings[0].line is None
    assert findings[0].path_kind is None

    summary = classify(findings, 0)
    assert summary["by_path_kind"] == {"unknown": 1}


def test_build_buckets_empty_location_as_unknown_alongside_classified_paths() -> None:
    comments = {
        15: [
            comment_from_fixture(
                "location_edge_cases.txt", id=1, url="u1", login=DEFAULT_REVIEWER
            ),
        ],
    }

    result = build("owner/repo", [15], fetch=lambda _repo, pr: comments[pr])

    assert result["classification"]["total_findings"] == 7
    assert result["classification"]["by_path_kind"] == {
        PathKind.SPEC: 4,
        PathKind.CODE: 2,
        "unknown": 1,
    }
