"""Compliance evidence: CI and verification workflows reject repository-root scripts/."""

from __future__ import annotations

import pytest

from gh_actions_testing.harnesses.workflow_steps import (
    drifted_copies,
    read_step_shell,
    run_step_shell,
    workflows_carrying_step,
)

STEP_NAME = "Reject repository-root scripts directory"
EXPECTED_WORKFLOWS = ("ci.yml", "outcomeeng-verification.yml")


def test_step_present_and_byte_identical() -> None:
    found = tuple(sorted(workflows_carrying_step(STEP_NAME)))
    assert found == EXPECTED_WORKFLOWS
    assert drifted_copies(STEP_NAME, found) == []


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
