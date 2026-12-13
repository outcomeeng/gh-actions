"""Harness: stage isolated caller-workflow workspaces from inert fixtures."""

from __future__ import annotations

import json
from pathlib import Path

import yaml

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "fixtures"

SCHEMA_VERSION_REJECT_FIXTURES: tuple[str, ...] = (
    "caller_manifest_schema_v2.yaml",
    "caller_manifest_schema_v0.yaml",
    "caller_manifest_schema_str.yaml",
    "caller_manifest_schema_missing.yaml",
)

NON_MAPPING_MANIFEST_FIXTURES: tuple[str, ...] = (
    "caller_manifest_non_mapping_list.yaml",
    "caller_manifest_non_mapping_scalar.yaml",
    "caller_manifest_non_mapping_empty.yaml",
    "caller_manifest_non_mapping_number.yaml",
)

INVALID_DEFAULT_SHA_FIXTURES: tuple[str, ...] = (
    "caller_manifest_sha_short.yaml",
    "caller_manifest_sha_39.yaml",
    "caller_manifest_sha_41.yaml",
    "caller_manifest_sha_non_hex.yaml",
    "caller_manifest_sha_empty.yaml",
    "caller_manifest_sha_ref.yaml",
    "caller_manifest_sha_null.yaml",
)


def fixture_text(name: str) -> str:
    """Read one inert caller-workflow fixture payload by filename."""
    return (FIXTURES_DIR / name).read_text(encoding="utf-8")


def manifest_path(work_directory: Path) -> Path:
    """Return the staged caller manifest path under a workspace root."""
    return work_directory / "examples" / "caller-workflows" / "manifest.yaml"


def valid_manifest_sha() -> str:
    """Return the valid 40-hex default SHA declared by the valid manifest fixture."""
    loaded = yaml.safe_load(fixture_text("caller_manifest_valid.yaml"))
    if not isinstance(loaded, dict):
        msg = "caller_manifest_valid.yaml must hold a YAML mapping"
        raise TypeError(msg)
    sha = loaded.get("default_expected_sha")
    if not isinstance(sha, str):
        msg = "caller_manifest_valid.yaml must declare string default_expected_sha"
        raise TypeError(msg)
    return sha


def invalid_expected_sha_cases() -> list[tuple[str, str]]:
    """Load non-empty invalid CLI ``--expected-sha`` cases as ``(case_id, value)``."""
    raw = json.loads(fixture_text("caller_invalid_expected_shas.json"))
    if not isinstance(raw, list):
        msg = "caller_invalid_expected_shas.json must hold a JSON array"
        raise TypeError(msg)
    cases: list[tuple[str, str]] = []
    for item in raw:
        if not isinstance(item, dict):
            msg = "each invalid SHA entry must be a JSON object"
            raise TypeError(msg)
        case_name = item.get("case")
        sha_value = item.get("value")
        if not isinstance(case_name, str) or not isinstance(sha_value, str):
            msg = "each invalid SHA entry must hold string 'case' and 'value' fields"
            raise TypeError(msg)
        cases.append((case_name, sha_value))
    return cases


def stage_workspace(
    work_directory: Path,
    *,
    manifest_fixture: str = "caller_manifest_valid.yaml",
) -> Path:
    """Populate a temporary caller-workflow workspace from inert fixtures."""
    examples_dir = work_directory / "examples" / "caller-workflows"
    workflows_dir = work_directory / ".github" / "workflows"
    examples_dir.mkdir(parents=True, exist_ok=True)
    workflows_dir.mkdir(parents=True, exist_ok=True)

    (examples_dir / "manifest.yaml").write_text(
        fixture_text(manifest_fixture), encoding="utf-8"
    )
    (examples_dir / "sample.yml").write_text(
        fixture_text("caller_example_valid.yml"), encoding="utf-8"
    )
    (workflows_dir / "sample.yml").write_text(
        fixture_text("caller_reusable_valid.yml"), encoding="utf-8"
    )
    (work_directory / "README.md").write_text(
        fixture_text("caller_readme_valid.md"), encoding="utf-8"
    )
    return work_directory
