"""Compliance evidence: the extractor validates labels against no fixed set.

The extractor gates neither the severity nor the concern label against a fixed
set, so it owns no taxonomy and judges no label. It records each label verbatim
rather than dropping, normalizing, or reclassifying it, so whatever vocabulary a
reviewer configuration emits reaches the extracted output for a maintainer to
assess. These cases name no label governed or otherwise: which taxonomy sanctions
which label is the reviewing decision's to state, and this node cross-references
it rather than restating or judging it.

`followup_security.txt` and `standards_concern.txt` are real reviewer comments
captured from live review runs, carrying the severity `FOLLOW-UP` and the concern
`standards`. Some taxonomy sanctions each of those labels, so on their own they
leave a gating extractor and a non-gating one indistinguishable. `NITPICK` and
`triage` in `arbitrary_labels.txt` are sanctioned by nothing — that fixture is
authored rather than captured for exactly this reason, and it is what separates
the two.

A posted Review run states its severity as the finding's disposition and has no
field for a concern. The cases over it give a finding a disposition nothing
sanctions, and hold that a concern no finding states is reported as absent rather
than guessed.
"""

from __future__ import annotations

from pathlib import Path

from gh_actions.review_findings import (
    ABSENT_LABEL,
    build,
    parse_comment,
    parse_review_run,
)
from gh_actions_testing.harnesses.posted_review_runs import (
    posted_body,
    posted_comment,
    rendered_run,
)
from gh_actions_testing.harnesses.review_comments import fixture_body


def test_severity_label_is_recorded_verbatim() -> None:
    findings, is_clean = parse_comment(fixture_body("followup_security.txt"))

    assert not is_clean
    assert len(findings) == 1
    assert findings[0].severity == "follow-up"
    assert findings[0].concern == "security"


def test_concern_label_is_recorded_verbatim() -> None:
    findings, _ = parse_comment(fixture_body("standards_concern.txt"))

    assert findings[0].severity == "debt"
    assert findings[0].concern == "standards"


def test_labels_no_taxonomy_sanctions_are_recorded_verbatim() -> None:
    """An allowlist keyed to any known vocabulary would drop this entry."""
    findings, is_clean = parse_comment(fixture_body("arbitrary_labels.txt"))

    assert not is_clean
    assert len(findings) == 1
    assert findings[0].severity == "nitpick"
    assert findings[0].concern == "triage"


def test_posted_run_labels_no_taxonomy_sanctions_are_recorded(tmp_path: Path) -> None:
    """A disposition outside any known vocabulary, in a group of its own name."""
    rendered = rendered_run("review_run_rejected.json")
    rendered["findings"]["nitpick"] = rendered["findings"].pop("debt")
    rendered["findings"]["nitpick"][0]["payload"]["finding"]["disposition"] = "NITPICK"

    run = parse_review_run(posted_body(rendered, tmp_path))

    assert run is not None
    assert run.findings[-1].severity == "nitpick"
    assert run.findings[-1].concern == "triage"


def test_label_a_posted_run_does_not_carry_is_absent(tmp_path: Path) -> None:
    body = posted_body(rendered_run("review_run_approved_filed.json"), tmp_path)

    result = build("owner/repo", [7], fetch=lambda _repo, _pr: [posted_comment(body)])

    assert result["findings"][0]["concern"] is None
    assert result["classification"]["by_concern"] == {ABSENT_LABEL: 1}
