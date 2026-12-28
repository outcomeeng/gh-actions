# Evidence Model

CONSTRAINS how assertions in the containing and citing `gh-actions` Nodes are verified and where test infrastructure lives
TO `just check` as the one verification step of `.github/workflows/ci.yml`, `actionlint` plus `shellcheck` workflow validation for YAML syntax, expression types, and inline shell safety, the self-test harness for end-to-end reusable execution, pytest over deterministic `gh_actions` Python and extracted inline workflow shell with test infrastructure under `gh_actions_testing/`, and audit for non-falsifiable workflow governance and, as long as `duplicated-shell-agreement` stands, for the agreement of copied steps
SO THAT every assertion carries honest evidence matched to its artifact without YAML-string assertions, eval lanes, or fabricated test-infrastructure spec subtrees

## Verification

### Audit: evidence lanes

- workflow-lint-validation: ALWAYS: workflow YAML syntax, GitHub Actions expression validity, and inline `run:` shell safety are validated by `actionlint` and `shellcheck` in `.github/workflows/ci.yml`.
- ci-runs-local-check: ALWAYS: `.github/workflows/ci.yml` verifies a commit in one step that runs `just check`, and its other steps only check out the repository and install the tools the recipes call.
- pytest-lane-subjects: ALWAYS: every pytest assertion in a containing or citing Node targets either deterministic Python in the top-level `gh_actions` package or inline shell extracted from the workflow file it ships in and executed against fixture inputs, co-located at the serving Node's `tests/` directory under `test_<subject>.<evidence>.<level>.py`.
- duplicated-shell-agreement: ALWAYS: the copies of an inline shell step that several workflow files owned by a containing or citing Node hold agree, save for the differences the owning Node names. An Audit row of that Node asks for it, and the Audit compares the copies; no test compares them. A test that runs such a step runs it from every workflow that holds it, and fails when a workflow it names has lost the step. This rule is temporary and ends with outcomeeng/changes#2158, which generates the workflows from steps written once.
- test-infrastructure-home: ALWAYS: pytest-lane test infrastructure — harnesses, generators, and inert fixtures — lives under `gh_actions_testing/{harnesses,generators,fixtures}/`, outside `spx/` and outside every `tests/` directory, and every `tests/` directory holds only typed assertion files.
- reusable-end-to-end-harness: ALWAYS: a reusable workflow's end-to-end runtime behavior is evidenced by this Node's in-repo self-test callers, never by assertions over workflow YAML strings.
- no-yaml-string-tests: NEVER: a workflow Node carries a test assertion matching workflow YAML text, step keys, or step ordering rather than executing workflow shell or Python logic.
- no-fabricated-testing-spec-subtree: NEVER: a containing or citing Node declares a top-level testing-infrastructure spec subtree solely because test infrastructure exists; the owning Node governs its test infrastructure under `gh_actions_testing/`.
- no-eval-assertions: NEVER: an assertion in a containing or citing Node takes eval evidence.
