# ISSUES — self-test harness

## 1. The `check-test` recipe installs its Python dependencies with `pip`

**Evidence:** The `check-test` recipe in `Justfile` creates `.venv` with
`python3 -m venv` and installs the test dependencies with
`pip install -q -e ".[test]"`. CI runs the same recipe through `just check` in
`.github/workflows/ci.yml`. The root guide names `uv`, never `pip`, for Python
in this repository. `pyproject.toml` pins `PyYAML` and `pytest`, but not the
packages these depend on. The repository tracks no lock file, because
`.gitignore` excludes `uv.lock`.

**Impact:** A local run and a CI run can install different versions of the
packages that `PyYAML` and `pytest` depend on.

**Settlement condition:** The repository tracks `uv.lock`, a local run and a CI
run both install the test dependencies through `uv` from it, and neither
installs with `pip`.

## 2. Two rules of the evidence decision ask for opposite things

**Evidence:** In
[`spx/21-self-test-harness.substrate/15-evidence-model.adr.md`](spx/21-self-test-harness.substrate/15-evidence-model.adr.md),
`no-yaml-string-tests` forbids a test that matches workflow YAML text or step
keys. `duplicated-shell-agreement` asks for test evidence that all copies of a
duplicated step agree. Under the second rule, 16 test functions in
`spx/32-agent-invocation.substrate`, `spx/32-security.substrate` and
`spx/54-agent-trigger.surface` compare the text of steps or check which
workflow files carry a step.

**Impact:** These tests pass or fail on text and show nothing about what a step
does. An author cannot follow both rules, so new tests of this kind keep being
written.

**Settlement condition:** `duplicated-shell-agreement` is judged by an Audit
that compares the copies. The rules of the three Nodes that ask for equal text
become Audit rows, and the 16 functions are gone. The tests that run a step's
shell against inputs stay, for every workflow that carries the step, and fail
when no workflow carries it.
