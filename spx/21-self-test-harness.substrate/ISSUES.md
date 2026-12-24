# ISSUES — self-test harness

## 1. The `check-test` recipe installs its Python dependencies with `pip`

The `check-test` recipe in `Justfile` creates `.venv` with `python3 -m venv`
and installs the test dependencies with `pip install -q -e ".[test]"`. The
`Install Python test dependencies` step in `.github/workflows/ci.yml` repeats
both commands. The root guide names `uv`, never `pip`, for Python in this
repository.

`pyproject.toml` pins `PyYAML` and `pytest`, but not the packages these depend
on. The repository tracks no lock file, because `.gitignore` excludes
`uv.lock`. A local run and a CI run can install different versions of those
packages.

**Settled when** `check-test` installs and runs through `uv` from a tracked
lock file, and no step of `ci.yml` installs with `pip`.
