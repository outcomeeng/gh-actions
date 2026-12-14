"""Compliance evidence: runner-headroom and post-start termination fail-closed wiring."""

from __future__ import annotations

import json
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

HEADROOM_STEP = "Validate runner headroom"
POST_START_STEP = "Verify post-start termination"
ALL_AGENT_WORKFLOWS = (
    "claude-code-review.yml",
    "claude.yml",
    "outcomeeng-verification.yml",
    "outcomeeng.yml",
)
ACTION_WRAPPED_WORKFLOWS = (
    "claude-code-review.yml",
    "claude.yml",
    "outcomeeng.yml",
)
EXPECTED_AGENT_WIRING = {
    "claude.yml": ("claude", "claude"),
    "outcomeeng.yml": ("outcomeeng", "claude"),
    "claude-code-review.yml": ("claude-review", "claude-review"),
    "outcomeeng-verification.yml": ("run-verification", "verify"),
}


def test_headroom_step_present_and_byte_identical() -> None:
    found = tuple(sorted(workflows_carrying_step(HEADROOM_STEP)))
    assert found == ALL_AGENT_WORKFLOWS
    assert drifted_copies(HEADROOM_STEP, found) == []


def test_post_start_step_present_in_all_agent_workflows() -> None:
    found = tuple(sorted(workflows_carrying_step(POST_START_STEP)))
    assert found == ALL_AGENT_WORKFLOWS
    assert drifted_copies(POST_START_STEP, ACTION_WRAPPED_WORKFLOWS) == []


@pytest.mark.parametrize("workflow", ALL_AGENT_WORKFLOWS)
def test_non_mocked_yaml_wiring_headroom_and_post_start(workflow: str) -> None:
    data = yaml.safe_load((WORKFLOWS_DIR / workflow).read_text(encoding="utf-8"))
    job_name, agent_step_id = EXPECTED_AGENT_WIRING[workflow]
    job = data["jobs"][job_name]

    job_timeout = job.get("timeout-minutes")
    assert isinstance(job_timeout, int) and job_timeout > 30, (
        f"{workflow}:{job_name} must declare positive job timeout-minutes > 30 (got {job_timeout!r})"
    )

    steps_by_name = {step.get("name"): step for step in job["steps"]}
    headroom = steps_by_name[HEADROOM_STEP]
    assert headroom["env"]["JOB_TIMEOUT_MINUTES"] == str(job_timeout)
    assert "inputs.timeout_minutes" in str(headroom["env"]["TIMEOUT_MINUTES"])

    post_start = steps_by_name[POST_START_STEP]
    assert post_start.get("if") == "always()"
    env = post_start["env"]
    assert env["AGENT_OUTCOME"] == f"${{{{ steps.{agent_step_id}.outcome }}}}"

    if workflow == "outcomeeng-verification.yml":
        assert env["STEP_EXIT_CODE"] == "${{ steps.verify.outputs.exit_code }}"
        assert env["EXECUTION_FILE"] == "${{ runner.temp }}/outcomeeng-review-journal.json"
        verify_step = steps_by_name["Run verification skill"]
        assert verify_step["id"] == "verify"
        assert 'echo "exit_code=$agent_exit" >> "$GITHUB_OUTPUT"' in verify_step["run"]
    else:
        assert "STEP_EXIT_CODE" not in env, (
            f"{workflow} must not hard-code an empty STEP_EXIT_CODE env var"
        )
        assert env["EXECUTION_FILE"] == f"${{{{ steps.{agent_step_id}.outputs.execution_file }}}}"


@pytest.mark.parametrize("workflow", ALL_AGENT_WORKFLOWS)
def test_headroom_passes_when_job_timeout_exceeds_step_timeout(workflow: str) -> None:
    step = read_step_shell(workflow, HEADROOM_STEP)
    result = run_step_shell(step, {"TIMEOUT_MINUTES": "30", "JOB_TIMEOUT_MINUTES": "60"})
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("workflow", ALL_AGENT_WORKFLOWS)
@pytest.mark.parametrize(
    ("timeout_minutes", "job_timeout"),
    [("60", "60"), ("90", "60"), ("0", "60"), ("abc", "60")],
)
def test_headroom_rejects_non_positive_headroom_or_invalid_timeout(
    workflow: str,
    timeout_minutes: str,
    job_timeout: str,
) -> None:
    step = read_step_shell(workflow, HEADROOM_STEP)
    result = run_step_shell(
        step, {"TIMEOUT_MINUTES": timeout_minutes, "JOB_TIMEOUT_MINUTES": job_timeout}
    )
    assert result.returncode != 0
    assert "::error::" in result.stderr


@pytest.mark.parametrize("workflow", ALL_AGENT_WORKFLOWS)
@pytest.mark.parametrize("outcome", ["failure", "cancelled"])
def test_post_start_fails_closed_on_failure_or_cancelled_outcome(
    workflow: str, outcome: str
) -> None:
    step = read_step_shell(workflow, POST_START_STEP)
    env = {"AGENT_OUTCOME": outcome, "EXECUTION_FILE": ""}
    if workflow == "outcomeeng-verification.yml":
        env["STEP_EXIT_CODE"] = "0"
    result = run_step_shell(step, env)
    assert result.returncode != 0
    assert "::error::" in result.stderr


@pytest.mark.parametrize("workflow", ALL_AGENT_WORKFLOWS)
def test_post_start_fails_closed_on_is_error_true_record(
    workflow: str, tmp_path: Path
) -> None:
    record = tmp_path / "execution.json"
    record.write_text(
        json.dumps([{"type": "result", "subtype": "success", "is_error": True}]),
        encoding="utf-8",
    )
    step = read_step_shell(workflow, POST_START_STEP)
    env = {"AGENT_OUTCOME": "success", "EXECUTION_FILE": str(record)}
    if workflow == "outcomeeng-verification.yml":
        env["STEP_EXIT_CODE"] = "0"
    result = run_step_shell(step, env)
    assert result.returncode != 0
    assert "is_error: true" in result.stderr


@pytest.mark.parametrize(("exit_code", "expected"), [("137", "OOM"), ("124", "timeout"), ("2", "2")])
def test_verification_post_start_fails_closed_on_nonzero_exit_code(
    exit_code: str, expected: str
) -> None:
    step = read_step_shell("outcomeeng-verification.yml", POST_START_STEP)
    result = run_step_shell(
        step,
        {"AGENT_OUTCOME": "success", "STEP_EXIT_CODE": exit_code, "EXECUTION_FILE": ""},
    )
    assert result.returncode != 0
    assert "::error::" in result.stderr
    assert expected in result.stderr
