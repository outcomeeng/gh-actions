"""Compliance evidence: agent workflows enforce runner headroom and fail closed on post-start termination."""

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

HEADROOM_STEP = "Validate runner headroom"
POST_START_STEP = "Verify post-start termination"
EXPECTED_WORKFLOWS = (
    "claude-code-review.yml",
    "claude.yml",
    "outcomeeng-verification.yml",
    "outcomeeng.yml",
)
REPO_ROOT = Path(__file__).resolve().parents[3]


def test_headroom_and_post_start_steps_present_and_byte_identical() -> None:
    found_headroom = tuple(sorted(workflows_carrying_step(HEADROOM_STEP)))
    found_post_start = tuple(sorted(workflows_carrying_step(POST_START_STEP)))
    assert found_headroom == EXPECTED_WORKFLOWS
    assert found_post_start == EXPECTED_WORKFLOWS
    assert drifted_copies(HEADROOM_STEP, found_headroom) == []
    assert drifted_copies(POST_START_STEP, found_post_start) == []


@pytest.mark.parametrize("workflow", EXPECTED_WORKFLOWS)
def test_job_timeout_matches_headroom_env_and_post_start_runs_always(workflow: str) -> None:
    parsed = yaml.safe_load((REPO_ROOT / ".github" / "workflows" / workflow).read_text(encoding="utf-8"))
    jobs = parsed["jobs"]
    checked_headroom = False
    checked_post_start = False
    for job_cfg in jobs.values():
        steps = job_cfg.get("steps") or []
        step_names = [s.get("name") for s in steps if isinstance(s, dict)]
        if HEADROOM_STEP in step_names:
            job_timeout = job_cfg.get("timeout-minutes")
            assert isinstance(job_timeout, int) and job_timeout > 0
            h_step = next(s for s in steps if isinstance(s, dict) and s.get("name") == HEADROOM_STEP)
            assert str(h_step["env"]["JOB_TIMEOUT_MINUTES"]) == str(job_timeout)
            checked_headroom = True
        if POST_START_STEP in step_names:
            p_step = next(s for s in steps if isinstance(s, dict) and s.get("name") == POST_START_STEP)
            assert p_step.get("if") == "always()"
            assert "steps." in str(p_step["env"]["AGENT_OUTCOME"])
            checked_post_start = True
    assert checked_headroom
    assert checked_post_start


@pytest.mark.parametrize("workflow", EXPECTED_WORKFLOWS)
def test_headroom_passes_with_positive_headroom(workflow: str) -> None:
    step = read_step_shell(workflow, HEADROOM_STEP)
    result = run_step_shell(
        step,
        {"TIMEOUT_MINUTES": "30", "JOB_TIMEOUT_MINUTES": "60"},
    )
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("workflow", EXPECTED_WORKFLOWS)
@pytest.mark.parametrize(
    "env_vars,expected_fragment",
    [
        ({"TIMEOUT_MINUTES": "60", "JOB_TIMEOUT_MINUTES": "60"}, "headroom"),
        ({"TIMEOUT_MINUTES": "75", "JOB_TIMEOUT_MINUTES": "60"}, "headroom"),
        ({"TIMEOUT_MINUTES": "0", "JOB_TIMEOUT_MINUTES": "60"}, "positive integer"),
    ],
)
def test_headroom_fails_closed_on_missing_headroom(
    workflow: str,
    env_vars: dict[str, str],
    expected_fragment: str,
) -> None:
    step = read_step_shell(workflow, HEADROOM_STEP)
    result = run_step_shell(step, env_vars)
    assert result.returncode != 0
    assert "::error::" in result.stderr
    assert expected_fragment in result.stderr


@pytest.mark.parametrize("workflow", EXPECTED_WORKFLOWS)
def test_post_start_passes_on_clean_success(workflow: str, tmp_path: Path) -> None:
    record = tmp_path / "execution.json"
    record.write_text(json.dumps([{"type": "result", "subtype": "success", "is_error": False}]))
    step = read_step_shell(workflow, POST_START_STEP)
    result = run_step_shell(
        step,
        {
            "AGENT_OUTCOME": "success",
            "STEP_EXIT_CODE": "0",
            "EXECUTION_FILE": str(record),
        },
    )
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("workflow", EXPECTED_WORKFLOWS)
@pytest.mark.parametrize(
    "outcome,exit_code,payload,expected_fragment",
    [
        ("failure", "137", None, "OOM"),
        ("failure", "124", None, "timeout"),
        ("failure", "2", None, "exit code 2"),
        ("failure", "", None, "concluded 'failure'"),
        ("cancelled", "", None, "concluded 'cancelled'"),
        ("success", "0", [{"type": "result", "subtype": "success", "is_error": True}], "is_error: true"),
        ("success", "0", {"sealed": True, "is_error": True}, "is_error: true"),
    ],
)
def test_post_start_fails_closed_on_oom_timeout_abort_or_is_error(
    workflow: str,
    outcome: str,
    exit_code: str,
    payload: object,
    expected_fragment: str,
    tmp_path: Path,
) -> None:
    exec_file = ""
    if payload is not None:
        record = tmp_path / "execution.json"
        record.write_text(json.dumps(payload))
        exec_file = str(record)
    step = read_step_shell(workflow, POST_START_STEP)
    result = run_step_shell(
        step,
        {
            "AGENT_OUTCOME": outcome,
            "STEP_EXIT_CODE": exit_code,
            "EXECUTION_FILE": exec_file,
        },
    )
    assert result.returncode != 0
    assert "::error::" in result.stderr
    assert expected_fragment in result.stderr
