# ISSUES — review-findings

## 1. Aggregation scenario restates `PathKind` values as string literals

`spx/43-review-findings.capability/tests/test_review-findings.scenario.l1.py`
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

`spx/43-review-findings.capability/tests/test_review-findings.scenario.l1.py`
writes a JSON file to `tmp_path` in `test_main_writes_a_json_report`, crossing
the L1 pure-unit boundary into filesystem I/O (pre-existing at `e4703d43`).

Raised as a standing `level-boundary` finding by the test-evidence audit of
this Node.

**Settled when** the `--out` file-writing scenario is moved to an L2 test file
(`test_review-findings.scenario.l2.py`) or exercises an injected in-memory
writer in the L1 test.

## 4. Cited-path generator imports implementation path constants (`oracle-independence`)

`gh_actions_testing/generators/cited_paths.py:12-91` imports `ADR_SUFFIX`,
`CODE_ROOTS`, `PDR_SUFFIX`, `SPEC_SUFFIX`, `TEST_HOME_DIR`, `TEST_MARKERS`,
and `TREE_ROOT` directly from `gh_actions.review_findings` to build mapping
inputs for `tests/test_review-findings.mapping.l1.py` (pre-existing at
`e4703d43`). Sharing the implementation's own constants weakens oracle
independence against constant-drift mutations.

Raised as an `oracle-independence` finding by the test-evidence audit of this
Node.

**Settled when** `gh_actions_testing/generators/cited_paths.py` defines
independent specification-owned path fixtures without importing pattern
constants from `gh_actions.review_findings`.

## 5. Scenario test leaves `FIELD_LABELS` variants unasserted (`mutation-falsifiability`)

`spx/43-review-findings.capability/tests/test_review-findings.scenario.l1.py`
(`test_finding_comment_parses_into_records`) asserts only `fields["required"]`,
and `test_crlf-and-non-review-comments.scenario.l1.py` asserts
`fields["evidence"]`; `Reference`, `Issue`, `Track under` (present in captured
fixtures `followup_security.txt` and `rest_comment.json`), and `Track` are
unasserted across the suite (pre-existing at `e4703d43`). Removing any of
`Reference`, `Issue`, `Track under`, or `Track` from `FIELD_LABELS` leaves the
scenario suite passing.

Raised as a `mutation-falsifiability` finding by the test-evidence audit of
this Node.

**Settled when** scenario evidence asserts every supported `FIELD_LABELS`
entry (`Reference`, `Evidence`, `Required`, `Issue`, `Track under`, and
`Track`) and fails if any label is dropped from `FIELD_LABELS`.

## 6. Path-kind mapping test lacks independent bucket-value and ADR/PDR-over-test precedence checks (`mutation-falsifiability`)

`spx/43-review-findings.capability/tests/test_review-findings.mapping.l1.py`
(`test_cited_path_maps_to_each_artifact_kind`) parametrizes over
`list(PathKind)` without asserting exact specification bucket string values
(`decision-adr`, `decision-pdr`, `test`, `spec`, `code`, `product-tree-other`,
`other`) independently of `PathKind` enumeration, and
`gh_actions_testing/generators/cited_paths.py` never combines `.adr.md` or
`.pdr.md` with `/tests/` or `.test.` to exercise ADR/PDR precedence over `test`
(pre-existing at `e4703d43`).

Raised as a `mutation-falsifiability` finding by the test-evidence audit of
this Node.

**Settled when** the mapping test asserts every declared bucket string value
independently of `PathKind` enumeration and verifies ADR/PDR precedence over
`test` on `.adr.md` and `.pdr.md` paths carrying `/tests/` or `.test.`.
