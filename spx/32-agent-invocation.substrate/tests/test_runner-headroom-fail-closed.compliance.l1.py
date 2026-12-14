"""Compliance evidence: agent workflows enforce runner headroom and fail closed on OOM/timeout/is_error."""

from __future__ import annotations

import pytest

from gh_actions_testing.harnesses.workflow_steps import (
    drifted_copies,
    read_step_shell,
    run_step_shell,
    workflows_carrying_step,
)

STEP_NAME = "Validate runner headroom"
EXPECTED_WORKFLOWS = (
    "claude-code-review.yml",
    "claude.yml",
    "outcomeeng-verification.yml",
    "outcomeeng.yml",
)


def test_step_present_and_byte_identical() -> None:
    found = tuple(sorted(workflows_carrying_step(STEP_NAME)))
    assert found == EXPECTED_WORKFLOWS
    assert drifted_copies(STEP_NAME, found) == []


@pytest.mark.parametrize("workflow", EXPECTED_WORKFLOWS)
def test_passes_with_positive_headroom_and_clean_exit(workflow: str) -> None:
    step = read_step_shell(workflow, STEP_NAME)
    result = run_step_shell(
        step,
        {
            "TIMEOUT_MINUTES": "30",
            "JOB_TIMEOUT_MINUTES": "60",
            "STEP_EXIT_CODE": "0",
            "IS_ERROR": "false",
        },
    )
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("workflow", EXPECTED_WORKFLOWS)
@pytest.mark.parametrize(
    "env_vars,expected_fragment",
    [
        (
            {
                "TIMEOUT_MINUTES": "60",
                "JOB_TIMEOUT_MINUTES": "60",
                "STEP_EXIT_CODE": "",
                "IS_ERROR": "",
            },
            "headroom",
        ),
        (
            {
                "TIMEOUT_MINUTES": "0",
                "JOB_TIMEOUT_MINUTES": "60",
                "STEP_EXIT_CODE": "",
                "IS_ERROR": "",
            },
            "positive integer",
        ),
        (
            {
                "TIMEOUT_MINUTES": "30",
                "JOB_TIMEOUT_MINUTES": "60",
                "STEP_EXIT_CODE": "137",
                "IS_ERROR": "",
            },
            "OOM",
        ),
        (
            {
                "TIMEOUT_MINUTES": "30",
                "JOB_TIMEOUT_MINUTES": "60",
                "STEP_EXIT_CODE": "124",
                "IS_ERROR": "",
            },
            "timeout",
        ),
        (
            {
                "TIMEOUT_MINUTES": "30",
                "JOB_TIMEOUT_MINUTES": "60",
                "STEP_EXIT_CODE": "0",
                "IS_ERROR": "true",
            },
            "is_error: true",
        ),
    ],
)
def test_fails_closed_on_headroom_oom_timeout_or_is_error(
    workflow: str,
    env_vars: dict[str, str],
    expected_fragment: str,
) -> None:
    step = read_step_shell(workflow, STEP_NAME)
    result = run_step_shell(step, env_vars)
    assert result.returncode != 0
    assert "::error::" in result.stderr
    assert expected_fragment in result.stderr
