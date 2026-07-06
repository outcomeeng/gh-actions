"""Orchestrate extraction: fetch a reviewer's comments, parse findings, classify."""

from __future__ import annotations

from collections.abc import Callable

from .classify import classify
from .github import fetch_pr_comments
from .parse import parse_comment
from .taxonomy import GOVERNED_CONCERNS, GOVERNED_SEVERITIES, TAXONOMY_SOURCES

DEFAULT_REVIEWER = "claude[bot]"

# Injectable fetcher signature so build() runs against fixtures in tests.
Fetcher = Callable[[str, int], list[dict]]


def build(
    repo: str,
    prs: list[int],
    reviewer: str = DEFAULT_REVIEWER,
    fetch: Fetcher = fetch_pr_comments,
) -> dict:
    """Extract and classify every `reviewer` finding across `prs` in `repo`."""
    findings: list[dict] = []
    clean_reviews: list[dict] = []
    for pr in prs:
        for c in fetch(repo, pr):
            if c["login"] != reviewer:
                continue
            parsed, is_clean = parse_comment(c["body"] or "")
            context = {
                "pr": pr,
                "comment_id": c["id"],
                "url": c["url"],
                "created_at": c["created_at"],
            }
            if is_clean and not parsed:
                clean_reviews.append(dict(context))
            for f in parsed:
                f.update(context)
                findings.append(f)
    return {
        "meta": {
            "repo": repo,
            "reviewer": reviewer,
            "prs": prs,
            "governed_taxonomy": {
                "concerns": sorted(GOVERNED_CONCERNS),
                "severities": sorted(GOVERNED_SEVERITIES),
                "source": list(TAXONOMY_SOURCES),
            },
        },
        "findings": findings,
        "clean_reviews": clean_reviews,
        "classification": classify(findings, clean_reviews),
    }
