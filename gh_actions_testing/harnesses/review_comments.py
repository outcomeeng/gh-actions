"""Harness: load comment fixtures and assemble Comment inputs.

The comment fixtures loaded here fall into two groups:

- Captured payloads recorded from the review gate's own findings and clean
  passes on ``outcomeeng/spx`` pull requests (``blocking_evidence.txt``,
  ``debt_consistency.txt``, ``followup_security.txt``, ``no_findings.txt``,
  ``standards_concern.txt``, and ``rest_comment.json``).
- Synthetic edge-case payloads authored to exercise uncaptured parser and
  classifier paths (``arbitrary_labels.txt``, ``finding_multiline_fields.txt``,
  ``location_edge_cases.txt``, ``location_empty.txt``, and ``non_review_*.txt``).

This harness owns reading those inert fixture files from disk by name,
optionally rewriting line endings in memory to CRLF for normalization tests, and
constructing ``gh_actions.review_findings.Comment`` inputs around them for
``build()``-level tests. It owns no severity, concern, or expected-classification
value — those come from the source module under test and from the fixture
content itself — and it replaces no behavior an assertion verifies: parsing and
classification stay in ``gh_actions.review_findings``.
"""

from __future__ import annotations

import json
from pathlib import Path

from gh_actions.review_findings import Comment, comment_from_api

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "fixtures"


def fixture_body(name: str) -> str:
    """Read one inert comment fixture (captured or synthetic) from disk by name."""
    return (FIXTURES_DIR / name).read_text(encoding="utf-8")


def crlf_fixture_body(name: str) -> str:
    """Read one fixture body and rewrite its line endings in memory to CRLF.

    Collapses any existing CRLF pairs to LF before converting every LF to CRLF,
    synthesizing a CRLF-delimited payload rather than returning the raw fixture
    text verbatim.
    """
    return fixture_body(name).replace("\r\n", "\n").replace("\n", "\r\n")


def api_comment(name: str = "rest_comment.json") -> Comment:
    """Load a captured REST issue-comment payload and map it through the source.

    The mapping is ``gh_actions.review_findings.comment_from_api`` — the same one
    ``fetch_pr_comments`` applies to live ``gh api`` output — so the login a test
    sees is the one the REST API really reports, never a value this harness invents.
    """
    raw = json.loads((FIXTURES_DIR / name).read_text(encoding="utf-8"))
    return comment_from_api(raw)


def comment_from_fixture(
    fixture: str,
    *,
    id: int,
    login: str,
    url: str = "u",
    created_at: str = "t",
) -> Comment:
    """Build one ``Comment`` around a captured or synthetic fixture for ``build()``-level tests.

    The envelope fields (``id``, ``login``, ``url``, ``created_at``) are supplied
    per case by the caller; only the comment body comes from the named fixture.
    """
    return Comment(
        id=id,
        created_at=created_at,
        url=url,
        login=login,
        body=fixture_body(fixture),
    )


def crlf_comment_from_fixture(
    fixture: str,
    *,
    id: int,
    login: str,
    url: str = "u",
    created_at: str = "t",
) -> Comment:
    """Build one ``Comment`` whose body rewrites a fixture's line endings to CRLF.

    The envelope fields (``id``, ``login``, ``url``, ``created_at``) are supplied
    per case by the caller, while the body comes from ``crlf_fixture_body``
    rather than the raw fixture verbatim.
    """
    return Comment(
        id=id,
        created_at=created_at,
        url=url,
        login=login,
        body=crlf_fixture_body(fixture),
    )
