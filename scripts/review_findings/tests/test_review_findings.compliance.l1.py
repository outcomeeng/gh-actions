"""Compliance evidence: the governed-taxonomy rule, exercised against violating cases.

Rule: a finding is in the governed taxonomy iff its concern is one of the five and
its severity is one of the two. `standards` (audit kind) and `FOLLOW-UP` (forbidden
third severity) are ALWAYS flagged divergent; a governed pair is NEVER flagged.
"""

from __future__ import annotations

import pytest

from review_findings.parse import parse_comment
from review_findings.taxonomy import (
    GOVERNED_CONCERNS,
    GOVERNED_SEVERITIES,
    taxonomy_divergence,
)

from .fixtures import BODY_FOLLOWUP_SECURITY, BODY_STANDARDS_DEBT


def test_governed_pairs_are_never_flagged():
    for concern in GOVERNED_CONCERNS:
        for severity in GOVERNED_SEVERITIES:
            assert taxonomy_divergence(severity, concern) == []


def test_standards_concern_is_always_divergent():
    reasons = taxonomy_divergence("debt", "standards")
    assert reasons
    assert any("standards" in r for r in reasons)


@pytest.mark.parametrize("spelling", ["FOLLOW-UP", "follow-up", "follow_up"])
def test_follow_up_severity_is_always_divergent(spelling):
    reasons = taxonomy_divergence(spelling, "security")
    assert any("severity" in r for r in reasons)


def test_followup_fixture_flagged_and_fields_captured():
    findings, _ = parse_comment(BODY_FOLLOWUP_SECURITY)
    assert len(findings) == 1
    f = findings[0]
    assert f["in_governed_taxonomy"] is False
    assert f["severity_normalized"] == "follow_up"
    assert f["issue"] is not None
    assert f["track_under"] is not None
    # FOLLOW-UP carries no Required field.
    assert f["required"] is None


def test_standards_fixture_flagged_for_concern_only():
    findings, _ = parse_comment(BODY_STANDARDS_DEBT)
    f = findings[0]
    assert f["in_governed_taxonomy"] is False
    assert f["taxonomy_divergence"] == ["concern 'standards' is not a governed review concern"]
