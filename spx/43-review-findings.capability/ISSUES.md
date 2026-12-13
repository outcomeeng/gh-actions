# ISSUES — review-findings

## 1. Aggregation scenario restates `PathKind` values as string literals

`spx/43-review-findings.capability/tests/test_review_findings.scenario.l1.py`
asserts `classification["by_path_kind"] == {"spec": 2, "code": 1, "test": 1}`
in `test_build_aggregates_counting_only_the_configured_reviewer`. The keys are
`PathKind` values copied as literals, while `PathKind` in
`gh_actions/review_findings.py` owns that vocabulary and the test file already
imports it. A renamed member value leaves the literal expectation stale.

Raised as a filed source-ownership finding by the test-evidence audit of this
node.

**Settled when** the expected `by_path_kind` keys derive from `PathKind`
members rather than literal strings.

## 2. The extractor does not read the verdict the verification host posts

`gh_actions/review_findings.py` keeps only comments of the login `claude[bot]`
and parses the finding format of the retired review reusable. The review gate
now ships only as `.github/workflows/outcomeeng-verification.yml`, whose
`post-verdict` job posts the sealed Review run's rendered verdict as JSON under
the workflow token's login, so the extractor finds none of the gate's findings.

**Settled when** the extractor reads the findings of the Review run the
verification host posts.
