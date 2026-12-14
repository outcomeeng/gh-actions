"""Compliance evidence: CI and verification workflows reject repository-root scripts/."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
import yaml

from gh_actions_testing.harnesses.workflow_steps import (
    drifted_copies,
    read_step_shell,
    run_step_shell,
    workflows_carrying_step,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
WORKFLOWS_DIR = REPO_ROOT / ".github" / "workflows"

STEP_NAME = "Reject repository-root scripts directory"
EXPECTED_WORKFLOWS = ("ci.yml", "outcomeeng-verification.yml")


def test_step_present_and_byte_identical() -> None:
    found = tuple(sorted(workflows_carrying_step(STEP_NAME)))
    assert found == EXPECTED_WORKFLOWS
    assert drifted_copies(STEP_NAME, found) == []


def test_workflow_yaml_wires_repo_root_scripts_step_directly() -> None:
    ci_workflow = yaml.safe_load((WORKFLOWS_DIR / "ci.yml").read_text(encoding="utf-8"))
    ci_steps = {step.get("name"): step for step in ci_workflow["jobs"]["lint"]["steps"]}
    assert STEP_NAME in ci_steps

    verif_workflow = yaml.safe_load(
        (WORKFLOWS_DIR / "outcomeeng-verification.yml").read_text(encoding="utf-8")
    )
    filter_steps = {
        step.get("name"): step for step in verif_workflow["jobs"]["filter-changes"]["steps"]
    }
    assert STEP_NAME in filter_steps
    assert (
        filter_steps[STEP_NAME]["env"]["CHANGED_FILES"]
        == "${{ steps.filter.outputs.non_removed_files }}"
    )
    filter_step = next(
        step for step in verif_workflow["jobs"]["filter-changes"]["steps"] if step.get("id") == "filter"
    )
    assert 'select(.status != "removed")' in filter_step["run"]


@pytest.mark.parametrize("workflow", EXPECTED_WORKFLOWS)
def test_rejects_repo_root_scripts_paths(workflow: str) -> None:
    step = read_step_shell(workflow, STEP_NAME)
    result = run_step_shell(
        step,
        {"CHANGED_FILES": "README.md\nscripts/probe.py\nscripts/nested/helper.sh\n"},
    )
    assert result.returncode != 0
    assert "::error::" in result.stderr
    assert "scripts/probe.py" in result.stderr
    assert "scripts/nested/helper.sh" in result.stderr


@pytest.mark.parametrize("workflow", EXPECTED_WORKFLOWS)
def test_allows_nested_package_and_plugin_scripts(workflow: str) -> None:
    step = read_step_shell(workflow, STEP_NAME)
    result = run_step_shell(
        step,
        {
            "CHANGED_FILES": (
                "README.md\n"
                "src/plugins/product-graph/scripts/apply.py\n"
                "gh_actions/caller_workflows.py\n"
            )
        },
    )
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("workflow", EXPECTED_WORKFLOWS)
def test_empty_changed_files_outside_git_worktree_exits_zero(
    workflow: str, tmp_path: Path
) -> None:
    step = read_step_shell(workflow, STEP_NAME)
    result = run_step_shell(step, {"CHANGED_FILES": ""}, working_directory=tmp_path)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("workflow", EXPECTED_WORKFLOWS)
def test_empty_changed_files_inside_git_worktree_catches_retained_scripts(
    workflow: str, tmp_path: Path
) -> None:
    subprocess.run(["git", "init"], cwd=tmp_path, check=True, capture_output=True)
    scripts_dir = tmp_path / "scripts"
    scripts_dir.mkdir()
    (scripts_dir / "legacy.py").write_text("print('legacy')\n", encoding="utf-8")
    subprocess.run(["git", "add", "scripts/legacy.py"], cwd=tmp_path, check=True, capture_output=True)

    step = read_step_shell(workflow, STEP_NAME)
    result = run_step_shell(step, {"CHANGED_FILES": ""}, working_directory=tmp_path)
    assert result.returncode != 0
    assert "scripts/legacy.py" in result.stderr
