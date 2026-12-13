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

## 3. L1 scenario test performs `tmp_path` filesystem I/O

`spx/43-review-findings.capability/tests/test_review_findings.scenario.l1.py`
writes a JSON file to `tmp_path` in `test_main_writes_a_json_report`, crossing
the L1 pure-unit boundary into filesystem I/O (pre-existing at `e4703d43`).

Raised as a standing `level-boundary` finding by the test-evidence audit of
this Node.

**Settled when** the `--out` file-writing scenario is moved to an L2 test file
(`test_review_findings.scenario.l2.py`) or exercises an injected in-memory
writer in the L1 test.
