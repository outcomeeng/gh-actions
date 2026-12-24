# ISSUES — self-test harness

## 1. The `check-test` recipe installs its Python dependencies with `pip`

**Evidence:** The `check-test` recipe in `Justfile` creates `.venv` with
`python3 -m venv` and installs the test dependencies with
`pip install -q -e ".[test]"`. The `Install Python test dependencies` step in
`.github/workflows/ci.yml` repeats both commands. The root guide names `uv`,
never `pip`, for Python in this repository. `pyproject.toml` pins `PyYAML` and
`pytest`, but not the packages these depend on. The repository tracks no lock
file, because `.gitignore` excludes `uv.lock`.

**Impact:** A local run and a CI run can install different versions of the
packages that `PyYAML` and `pytest` depend on.

**Settlement condition:** The repository tracks `uv.lock`, a local run and a CI
run both install the test dependencies through `uv` from it, and neither
installs with `pip`.
