"""Aggregate extracted findings into a classification summary."""

from __future__ import annotations

from collections import Counter, defaultdict


def classify(findings: list[dict], clean_reviews: list[dict]) -> dict:
    """Summarise findings by severity, concern, path kind, PR, and taxonomy conformance."""
    by_sev = Counter(f["severity"] for f in findings)
    by_concern = Counter(f["concern"] for f in findings)
    by_kind = Counter(f["path_kind"] or "unknown" for f in findings)

    by_sev_concern: dict[str, Counter] = defaultdict(Counter)
    by_pr: dict[int, Counter] = defaultdict(Counter)
    for f in findings:
        by_sev_concern[f["severity"]][f["concern"]] += 1
        by_pr[f["pr"]][f["severity"]] += 1

    divergent = [f for f in findings if not f["in_governed_taxonomy"]]
    return {
        "total_findings": len(findings),
        "clean_review_passes": len(clean_reviews),
        "by_severity": dict(by_sev.most_common()),
        "by_concern": dict(by_concern.most_common()),
        "by_severity_and_concern": {k: dict(v.most_common()) for k, v in by_sev_concern.items()},
        "by_path_kind": dict(by_kind.most_common()),
        "by_pr": {str(k): dict(v.most_common()) for k, v in by_pr.items()},
        "taxonomy_conformance": {
            "governed": len(findings) - len(divergent),
            "divergent": len(divergent),
            "standards_concern": sum(1 for f in findings if f["concern"] == "standards"),
            "follow_up_severity": sum(
                1 for f in findings if f["severity_normalized"] == "follow_up"
            ),
            "divergent_findings": [
                {
                    "pr": f["pr"],
                    "severity": f["severity"],
                    "concern": f["concern"],
                    "file": f["file"],
                    "line": f["line"],
                    "url": f["url"],
                    "why": f["taxonomy_divergence"],
                }
                for f in divergent
            ],
        },
    }
