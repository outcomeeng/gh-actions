# Evidence Model

CONSTRAINS how assertions across the `gh-actions` Product Tree are verified and where test infrastructure lives
TO `actionlint` plus `shellcheck` conformance for workflow structure and shell safety, the self-test harness for end-to-end reusable execution, pytest over deterministic `gh_actions` Python and extracted inline workflow shell with test infrastructure under `gh_actions_testing/`, and audit for non-falsifiable workflow governance
SO THAT every assertion carries honest evidence matched to its artifact without YAML-string assertions, eval lanes, or fabricated test-infrastructure spec subtrees

## Verification

### Test.Conformance: workflow lint

- workflow-conformance-lint: ALWAYS: structural and shell-injection rules — full-SHA pinning, top-level `permissions: {}` with explicit per-job grants, and no secrets in `run:` bodies — are evidenced by `actionlint` and `shellcheck` conformance in `.github/workflows/ci.yml`.

### Audit: evidence lanes

- pytest-lane-subjects: ALWAYS: every pytest assertion in the tree targets either deterministic Python in the top-level `gh_actions` package or inline shell extracted from the workflow file it ships in and executed against fixture inputs, co-located at the serving Node's `tests/` directory under `test_<subject>.<evidence>.<level>.py`.
- duplicated-shell-agreement: ALWAYS: every inline workflow shell step duplicated across workflow files carries extracted-shell test evidence proving all copies agree.
- test-infrastructure-home: ALWAYS: pytest-lane test infrastructure — harnesses, generators, and inert fixtures — lives under `gh_actions_testing/{harnesses,generators,fixtures}/`, outside `spx/` and outside every `tests/` directory, and every `tests/` directory holds only typed assertion files.
- reusable-end-to-end-harness: ALWAYS: a reusable workflow's end-to-end runtime behavior is evidenced by a self-test caller in `spx/21-self-test-harness.enabler`, never by assertions over workflow YAML strings.
- no-yaml-string-tests: NEVER: a workflow Node carries a test assertion matching workflow YAML text, step keys, or step ordering rather than executing workflow shell or Python logic.
- no-fabricated-testing-spec-subtree: NEVER: the Product Tree declares a top-level testing-infrastructure spec subtree solely because test infrastructure exists; the owning Node governs its test infrastructure under `gh_actions_testing/`.
- no-eval-assertions: NEVER: an assertion in this product takes eval evidence, because this product ships no LLM-graded output of its own and cross-references agent review governance in `outcomeeng/plugins-src` (`spx/61-verification.domain/41-review.capability`).
