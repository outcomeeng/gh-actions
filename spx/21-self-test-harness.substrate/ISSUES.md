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

## 2. The levels in the names of the tests are defined nowhere

**Evidence:** `pytest-lane-subjects` in
[`spx/21-self-test-harness.substrate/15-evidence-model.adr.md`](spx/21-self-test-harness.substrate/15-evidence-model.adr.md)
names each test file `test_<subject>.<evidence>.<level>.py`. The methodology
admits the levels `l1`, `l2` and `l3` and leaves it to the product to define
what each one means. No spec, Decision Record or guide of this product does.
The test files carry a level all the same. For example,
`spx/32-security.substrate/tests/test_trusted-bot-admission.compliance.l1.py`
runs extracted shell with `/bin/bash` over temporary files and is named `l1`, and
`spx/76-distribution.surface/tests/test_caller-manifest-and-sha-error-paths.property.l2.py`
runs Python of `gh_actions` over temporary files and is named `l2`. Entry 3 of
[`spx/76-distribution.surface/ISSUES.md`](spx/76-distribution.surface/ISSUES.md) and entry 3 of
[`spx/43-review-findings.capability/ISSUES.md`](spx/43-review-findings.capability/ISSUES.md)
already hold tests to a boundary of `l1` that no record states.

**Impact:** Nobody can tell from this product's own records whether a test
carries the right level, so two audits of one file can judge its name
differently.

**Settlement condition:** A Decision Record of this product says what `l1`, `l2`
and `l3` mean, the name of every test file matches it, and each of the two
entries named above that still stands is judged by it.
