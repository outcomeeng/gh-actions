"""Compliance evidence: manifest schema, YAML mapping, and 40-hex SHA error paths."""

from __future__ import annotations

from pathlib import Path

import pytest

from gh_actions import caller_workflows
from gh_actions_testing.harnesses.caller_workflows import (
    INVALID_DEFAULT_SHA_FIXTURES,
    NON_MAPPING_MANIFEST_FIXTURES,
    SCHEMA_VERSION_REJECT_FIXTURES,
    invalid_expected_sha_cases,
    manifest_path,
    stage_workspace,
    valid_manifest_sha,
)


def test_valid_manifest_and_expected_sha_pass(tmp_path: Path) -> None:
    """Positive control: a schema_version=1 mapping with 40-hex SHA passes cleanly."""
    workspace = stage_workspace(tmp_path)
    expected_sha = valid_manifest_sha()

    manifest = caller_workflows.load_manifest(workspace)

    assert manifest.default_expected_sha == expected_sha
    assert len(manifest.workflows) == 1
    assert (
        caller_workflows.main(
            [
                "--check",
                "--repo-root",
                str(workspace),
                "--expected-sha",
                expected_sha,
            ]
        )
        == 0
    )


@pytest.mark.parametrize("manifest_fixture", SCHEMA_VERSION_REJECT_FIXTURES)
def test_load_manifest_rejects_unsupported_schema_version(
    tmp_path: Path, manifest_fixture: str
) -> None:
    """Any manifest whose schema_version != 1 is rejected with ValueError."""
    workspace = stage_workspace(tmp_path, manifest_fixture=manifest_fixture)

    with pytest.raises(ValueError):
        caller_workflows.load_manifest(workspace)


@pytest.mark.parametrize("manifest_fixture", NON_MAPPING_MANIFEST_FIXTURES)
def test_load_manifest_rejects_non_mapping_yaml_document(
    tmp_path: Path, manifest_fixture: str
) -> None:
    """A manifest that parses to a list, scalar, number, or null raises ValueError."""
    workspace = stage_workspace(tmp_path, manifest_fixture=manifest_fixture)

    with pytest.raises(ValueError):
        caller_workflows.load_manifest(workspace)


@pytest.mark.parametrize("manifest_fixture", INVALID_DEFAULT_SHA_FIXTURES)
def test_load_manifest_rejects_non_40_hex_default_expected_sha(
    tmp_path: Path, manifest_fixture: str
) -> None:
    """A manifest default_expected_sha other than a 40-hex SHA raises ValueError."""
    workspace = stage_workspace(tmp_path, manifest_fixture=manifest_fixture)

    with pytest.raises(ValueError):
        caller_workflows.load_manifest(workspace)


@pytest.mark.parametrize("mode", ["--check", "--write"])
@pytest.mark.parametrize(("case_name", "bad_sha"), invalid_expected_sha_cases())
def test_cli_rejects_non_empty_non_40_hex_expected_sha(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    mode: str,
    case_name: str,
    bad_sha: str,
) -> None:
    """Non-empty --expected-sha values outside 40-hex exit non-zero via CLI error."""
    assert bad_sha != "", f"{case_name} must supply a non-empty SHA candidate"
    workspace = stage_workspace(tmp_path)
    before_manifest = manifest_path(workspace).read_text(encoding="utf-8")

    with pytest.raises(SystemExit) as exc_info:
        caller_workflows.main(
            [mode, "--repo-root", str(workspace), "--expected-sha", bad_sha]
        )

    assert exc_info.value.code not in (None, 0), (
        f"{mode} accepted invalid --expected-sha ({case_name})"
    )
    assert capsys.readouterr().err.strip(), (
        f"{mode} exited without an error message on stderr ({case_name})"
    )
    assert manifest_path(workspace).read_text(encoding="utf-8") == before_manifest
