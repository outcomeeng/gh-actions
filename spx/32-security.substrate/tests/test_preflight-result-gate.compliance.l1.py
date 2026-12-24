"""Compliance evidence: the preflight result gate stops a review without a passed preflight.

The verification host runs a preflight that its caller names in a job of its
own, and only that job's result reaches the job that runs the agent. Executing
the shipped gate step's shell proves that the review goes on when the caller
names no preflight or the named one succeeded, and stops with a stated reason
for every other result a job can report.
"""

from __future__ import annotations

import subprocess

import pytest

from gh_actions_testing.generators.job_results import (
    SUCCESS,
    every_result,
    results_other_than_success,
)
from gh_actions_testing.harnesses.workflow_steps import read_step_shell, run_step_shell

WORKFLOW = "outcomeeng-verification.yml"
STEP_NAME = "Require preflight success"

NAMED_PREFLIGHT = ".github/preflight.sh"
NO_PREFLIGHT = ""
STOP_REASON = "preflight failed, no verdict"


def _run_gate(preflight: str, result: str) -> subprocess.CompletedProcess[str]:
    step = read_step_shell(WORKFLOW, STEP_NAME)
    return run_step_shell(step, {"PREFLIGHT": preflight, "PREFLIGHT_RESULT": result})


def test_named_preflight_that_succeeded_lets_the_review_go_on() -> None:
    """A named preflight with the result `success` passes the gate."""
    gate = _run_gate(NAMED_PREFLIGHT, SUCCESS)

    assert gate.returncode == 0, gate.stderr
    assert STOP_REASON not in gate.stdout + gate.stderr


@pytest.mark.parametrize("result", results_other_than_success())
def test_named_preflight_that_did_not_succeed_stops_the_review(result: str) -> None:
    """A failed, cancelled, skipped or absent result fails the gate with the reason."""
    gate = _run_gate(NAMED_PREFLIGHT, result)

    assert gate.returncode != 0, f"gate accepted the result {result!r}"
    assert STOP_REASON in gate.stdout + gate.stderr


@pytest.mark.parametrize("result", every_result())
def test_caller_without_preflight_passes_whatever_the_result(result: str) -> None:
    """A caller that names no preflight passes the gate for every job result."""
    gate = _run_gate(NO_PREFLIGHT, result)

    assert gate.returncode == 0, f"gate stopped on {result!r}: {gate.stderr}"
    assert STOP_REASON not in gate.stdout + gate.stderr
