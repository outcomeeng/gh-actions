"""Scenario evidence: concrete end-to-end extraction over real comment bodies."""

from __future__ import annotations

from review_findings.build import build
from review_findings.parse import parse_comment

from .fixtures import (
    BODY_AUTHOR_REPLY,
    BODY_FOLLOWUP_SECURITY,
    BODY_MIXED,
    BODY_NO_FINDINGS,
    BODY_TWO_BLOCKING,
)


def test_one_comment_yields_two_findings():
    findings, is_clean = parse_comment(BODY_TWO_BLOCKING)
    assert not is_clean
    assert len(findings) == 2
    assert all(
        f["severity"] == "blocking" and f["concern"] == "evidence" for f in findings
    )
    assert findings[0]["file"].endswith("evidence-append.md")
    assert findings[0]["line"] == "11"
    assert findings[0]["required"].startswith("Either narrow the assertion")


def test_mixed_concern_comment_splits_by_finding():
    findings, _ = parse_comment(BODY_MIXED)
    assert [(f["severity"], f["concern"]) for f in findings] == [
        ("debt", "consistency"),
        ("debt", "evidence"),
    ]
    assert findings[1]["path_kind"] == "test"


def test_labeled_fields_captured_and_absent_ones_are_none():
    # The field parser captures whichever labels a block carries and leaves
    # absent labels None. It has no per-severity branch: this fixture uses
    # Issue/Track under (as posted findings carrying them do), so those are
    # captured while the Evidence/Required labels absent here stay None.
    findings, _ = parse_comment(BODY_FOLLOWUP_SECURITY)
    assert len(findings) == 1
    f = findings[0]
    assert f["issue"] is not None
    assert f["track_under"] is not None
    assert f["required"] is None
    assert f["evidence"] is None


def test_no_findings_comment_is_a_clean_pass():
    findings, is_clean = parse_comment(BODY_NO_FINDINGS)
    assert findings == []
    assert is_clean is True


def test_author_reply_is_neither_finding_nor_clean():
    findings, is_clean = parse_comment(BODY_AUTHOR_REPLY)
    assert findings == []
    assert is_clean is False


def test_build_ignores_non_reviewer_and_aggregates():
    comments = {
        7: [
            {
                "id": 1,
                "created_at": "t",
                "url": "u1",
                "login": "claude[bot]",
                "body": BODY_TWO_BLOCKING,
            },
            {
                "id": 2,
                "created_at": "t",
                "url": "u2",
                "login": "simonheimlicher",
                "body": BODY_AUTHOR_REPLY,
            },
            {
                "id": 3,
                "created_at": "t",
                "url": "u3",
                "login": "claude[bot]",
                "body": BODY_NO_FINDINGS,
            },
            {
                "id": 4,
                "created_at": "t",
                "url": "u4",
                "login": "sonarqubecloud[bot]",
                "body": "## Quality Gate",
            },
        ]
    }
    result = build("owner/repo", [7], fetch=lambda repo, pr: comments[pr])
    c = result["classification"]
    assert c["total_findings"] == 2
    assert c["clean_review_passes"] == 1
    assert c["by_severity"] == {"blocking": 2}
    assert result["meta"]["repo"] == "owner/repo"
    assert all(f["pr"] == 7 for f in result["findings"])
