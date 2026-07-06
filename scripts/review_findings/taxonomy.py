"""Governed review taxonomy — the single source extraction and classification cite.

Source of truth (the outcomeeng/plugins spec tree, cross-referenced never restated
per `spx/gh-actions.product.md` and `spx/54-verification-gates.enabler`):

  - plugins/spx/21-spec-tree.enabler/68-reviewing.enabler/reviewing.md  (concerns, severities)
  - plugins/spx/15-merging.pdr.md                                        (reviewer-only decision)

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
        reasons.append(f"severity '{severity.strip().lower()}' is not a governed review severity")
    return reasons
