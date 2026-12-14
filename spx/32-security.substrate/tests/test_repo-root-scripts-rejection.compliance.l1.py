"""Compliance evidence: CI and verification workflows reject repository-root scripts/."""

from __future__ import annotations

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
VERIFICATION_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "outcomeeng-verification.yml"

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


@pytest.mark.parametrize(
    "step_name",
    [
        "Run plugin-build hardened container fallback probe",
        "Emit CI-signed spx trial manifest",
    ],
)
def test_probe_and_signing_pythonpath_excludes_untrusted_workspace(step_name: str) -> None:
    step = read_step_shell("outcomeeng-verification.yml", step_name)
    pythonpath_lines = [line for line in step.body.splitlines() if "PYTHONPATH=" in line]
    assert pythonpath_lines, f"{step_name} must set PYTHONPATH explicitly"
    for line in pythonpath_lines:
        assert "GITHUB_WORKSPACE" not in line, f"Untrusted GITHUB_WORKSPACE on PYTHONPATH in {step_name}: {line}"
        assert "GH_ACTIONS_HOST_ROOT" in line, f"Pinned gh-actions host root missing from PYTHONPATH in {step_name}"


def test_sign_trial_manifest_job_is_standalone_and_isolated() -> None:
    workflow = yaml.safe_load(VERIFICATION_WORKFLOW.read_text(encoding="utf-8"))
    jobs = workflow["jobs"]
    assert "sign-trial-manifest" in jobs
    sign_job = jobs["sign-trial-manifest"]
    assert sign_job.get("permissions") == {}
    assert sign_job.get("needs") == "run-verification"
    condition = str(sign_job.get("if", ""))
    assert "inputs.spx_manifest_signing == true" in condition
    assert "needs.run-verification.outputs.probe_artifact_uploaded == 'true'" in condition
    for step in sign_job.get("steps", []):
        uses = str(step.get("uses", ""))
        assert not uses.startswith("actions/checkout@"), (
            f"sign-trial-manifest must not check out untrusted consumer PR code: {uses}"
        )
    post_verdict_steps = [step.get("name", "") for step in jobs["post-verdict"].get("steps", [])]
    assert "Emit CI-signed spx trial manifest" not in post_verdict_steps
    assert "Checkout repository for manifest signing" not in post_verdict_steps
