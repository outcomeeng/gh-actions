"""Property evidence: caller-workflow manifest and CLI SHA error paths."""

from __future__ import annotations

from pathlib import Path

import pytest

from gh_actions.caller_workflows import load_manifest, main
from gh_actions_testing.generators.caller_manifests import (
    ALTERNATE_VALID_SHA,
    DEFAULT_VALID_SHA,
    CliShaPropertyCase,
    ManifestPropertyCase,
    invalid_default_expected_sha_manifests,
    invalid_non_empty_expected_sha_strings,
    invalid_schema_version_manifests,
    non_mapping_yaml_documents,
)
from gh_actions_testing.harnesses.caller_workspace import (
    CallerRepository,
    stage_caller_workspace,
    stage_manifest_only,
)


def test_valid_manifest_and_cli_expected_sha_baseline(tmp_path: Path) -> None:
    repository = CallerRepository(tmp_path)
    workspace = stage_caller_workspace(tmp_path)
    pinned_sha = repository.commit()
    stage_caller_workspace(tmp_path, expected_sha=pinned_sha)

    loaded = load_manifest(workspace.root)
    assert loaded.default_expected_sha == pinned_sha

    check_exit = main(
        [
            "--check",
            "--repo-root",
            str(workspace.root),
            f"--expected-sha={pinned_sha}",
        ]
    )
    assert check_exit == 0

    write_exit = main(
        [
            "--write",
            "--repo-root",
            str(workspace.root),
            f"--expected-sha={ALTERNATE_VALID_SHA}",
        ]
    )
    assert write_exit == 0
    assert load_manifest(workspace.root).default_expected_sha == ALTERNATE_VALID_SHA


@pytest.mark.parametrize("case", non_mapping_yaml_documents(), ids=lambda c: c.label)
def test_non_mapping_yaml_root_raises_value_error(
    tmp_path: Path,
    case: ManifestPropertyCase,
) -> None:
    stage_manifest_only(tmp_path, case.yaml_text)

    with pytest.raises(ValueError):
        load_manifest(tmp_path)


@pytest.mark.parametrize(
    "case", invalid_schema_version_manifests(), ids=lambda c: c.label
)
def test_invalid_schema_version_raises_value_error(
    tmp_path: Path,
    case: ManifestPropertyCase,
) -> None:
    stage_manifest_only(tmp_path, case.yaml_text)

    with pytest.raises(ValueError):
        load_manifest(tmp_path)


@pytest.mark.parametrize(
    "case", invalid_default_expected_sha_manifests(), ids=lambda c: c.label
)
def test_invalid_default_expected_sha_raises_value_error(
    tmp_path: Path,
    case: ManifestPropertyCase,
) -> None:
    stage_manifest_only(tmp_path, case.yaml_text)

    with pytest.raises(ValueError):
        load_manifest(tmp_path)


@pytest.mark.parametrize("mode", ["--write", "--check"])
@pytest.mark.parametrize(
    "case", invalid_non_empty_expected_sha_strings(), ids=lambda c: c.label
)
def test_invalid_non_empty_expected_sha_cli_exits_without_mutating_manifest(
    tmp_path: Path,
    mode: str,
    case: CliShaPropertyCase,
) -> None:
    workspace = stage_caller_workspace(tmp_path, expected_sha=DEFAULT_VALID_SHA)
    before = workspace.read_snapshot()

    with pytest.raises(SystemExit) as exc_info:
        main(
            [
                mode,
                "--repo-root",
                str(workspace.root),
                f"--expected-sha={case.expected_sha}",
            ]
        )

    assert exc_info.value.code not in (None, 0)
    assert workspace.read_snapshot() == before
