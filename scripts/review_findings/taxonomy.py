"""Governed review taxonomy mirrored from the outcomeeng/plugins spec tree.

These constants mirror the review taxonomy governed by the plugins spec tree:

  - plugins/spx/21-spec-tree.enabler/68-reviewing.enabler/reviewing.md  (five concerns, two severities)
  - plugins/spx/15-merging.pdr.md                                        (reviewer-only decision)

This product cannot import that spec at runtime, so the values are mirrored here.
Their conformance to the governing source is an AUDIT obligation — an agent judges
these constants against those files at review time — not a deterministic test,
because no importable oracle for the taxonomy exists in this repository. Do not
write a pytest that re-asserts these literals against themselves; that proves only
that the constants equal the constants.

A review classifies each finding by one of five concerns paired with one of two
severities. `standards` is the audit verification kind, not review; `follow_up`
(spelled `FOLLOW-UP` in the posted prompt) is a forbidden third scope-shaped
severity. A finding using either is taxonomy-divergent — recorded, not dropped, so
the corpus captures both what the reviewer caught and where its taxonomy drifts.
"""

from __future__ import annotations

GOVERNED_CONCERNS = frozenset(
    {"consistency", "security", "performance", "evidence", "architecture"}
)
GOVERNED_SEVERITIES = frozenset({"blocking", "debt"})

TAXONOMY_SOURCES = (
    "plugins/spx/21-spec-tree.enabler/68-reviewing.enabler/reviewing.md",
    "plugins/spx/15-merging.pdr.md",
)


def normalize_concern(concern: str) -> str:
    return concern.strip().lower()


def normalize_severity(severity: str) -> str:
    """Fold the posted `FOLLOW-UP` spelling onto the governed vocabulary's `follow_up`."""
    return severity.strip().lower().replace("-", "_")


def taxonomy_divergence(severity: str, concern: str) -> list[str]:
    """Return the reasons a (severity, concern) pair falls outside the governed taxonomy."""
    reasons: list[str] = []
    c = normalize_concern(concern)
    if c not in GOVERNED_CONCERNS:
        reasons.append(f"concern '{c}' is not a governed review concern")
    if normalize_severity(severity) not in GOVERNED_SEVERITIES:
        reasons.append(
            f"severity '{severity.strip().lower()}' is not a governed review severity"
        )
    return reasons
