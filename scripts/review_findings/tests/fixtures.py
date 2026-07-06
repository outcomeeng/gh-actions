"""Real spec-tree review comment bodies, preserved from outcomeeng/spx PRs.

These are trimmed but structurally faithful copies of findings the CI reviewer
(`claude[bot]`) posted on #366 and #137 — the examples the local review-changes
skill let slide. They double as the extractor's regression fixtures.
"""

from __future__ import annotations

# outcomeeng/spx#366, comment 4893650892 — one comment carrying two findings.
BODY_TWO_BLOCKING = """\
### BLOCKING [evidence]: spx/34-verification.enabler/32-verify.enabler/32-evidence-append.enabler/evidence-append.md:11
Reference: CLAUDE.md states an assertion tagged [test] requires "its co-located test is written via /apply" as the verification mechanism.
Evidence: The assertion was broadened to cover scope evidence, but no test in this enabler exercises the new scope-evidence half of the claim.
Required: Either narrow the assertion back to finding evidence only, or add scope-evidence validation test coverage before merging.

### BLOCKING [evidence]: spx/34-verification.enabler/32-verify.enabler/43-terminal-projection.enabler/terminal-projection.md:17
Reference: Same CLAUDE.md [test]-marker rule as above; this enabler spx.status.json also records "overall": "passed".
Evidence: The mechanism is specified for the audit type only, whose spx.status.json is still {}, so no test anywhere in the tree currently backs this claim.
Required: Add a test exercising verification-type-registered terminal validation before merging, or defer this assertion.
"""

# outcomeeng/spx#366, comment 4896580117 — mixed concerns in one comment.
BODY_MIXED = """\
### DEBT [consistency]: src/domains/verify/verify.ts:351
Reference: spx/34-verification.enabler/32-verify.enabler/65-review.enabler/15-review-payload.pdr.md product property 1-2.
Evidence: readOptionalString (verify.ts:351-357) is byte-for-byte identical to readRequiredString, so a present-but-wrong-type value is silently coerced to absent.
Required: give the optional-field readers a distinct present-but-invalid outcome so validators reject a wrong-type optional field.

### DEBT [evidence]: testing/generators/verify/verify.ts (arbitraryReviewScopeUnit)
Reference: spx/34-verification.enabler/32-verify.enabler/65-review.enabler/15-review-payload.pdr.md product property 3.
Evidence: arbitraryReviewScopeUnit always sets a fixed line and never sets position, so the harness only exercises one of the several accepted shapes.
Required: extend arbitraryReviewScopeUnit to cover position-only, neither-anchor, and providerIdentity/url-present shapes.
"""

# outcomeeng/spx#137, comment 4657986486 — FOLLOW-UP severity (out of taxonomy).
BODY_FOLLOWUP_SECURITY = """\
### FOLLOW-UP [security]: `src/domains/release/release-notes.ts` — `buildReleaseNotesPrompt`
Reference: `18-release-architecture.adr.md` on prompt construction from changed content.
Issue: the prompt is assembled from changelog text without an escaping boundary.
Track under: spx/26-release.enabler/32-release-notes.enabler/ISSUES.md
"""

# outcomeeng/spx#137, comment 4885584276 — standards concern (audit kind, not review).
BODY_STANDARDS_DEBT = """\
### DEBT [standards]: spx/41-test.enabler/95-changed-set-planning.enabler
Reference: CLAUDE.md, "## Pull request (PR) authoring" naming convention.
Evidence: the enabler directory name does not follow the declared first-concrete-behavior shape.
Required: rename the enabler to match the convention.
"""

# outcomeeng/spx#137, comment 4657717951 — a clean review pass.
BODY_NO_FINDINGS = """\
No findings.

Cross-checks performed:
1. `isPathContained` vs. the existing `checkPath` helper — agree on all documented inputs.
2. release-notes composition against the governing ADR — consistent.
"""

# A PR author reply — not a review comment; yields no findings and is not clean.
BODY_AUTHOR_REPLY = """\
**Addressed the review findings (head `68c129b`).**

- extracted `isPathContained` into a shared helper.
"""
