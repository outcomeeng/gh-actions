"""Compliance evidence: verification host check fails on rejected or stale sealed review verdicts."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from gh_actions_testing.harnesses.sealed_run_resolution import (
    BASE_SHA,
    HEAD_SHA,
    PULL_REQUEST_SCOPE,
    Resolution,
    resolve_sealed_run,
)
from gh_actions_testing.harnesses.verification_runs import SavedRun
from gh_actions_testing.harnesses.workflow_steps import (
    read_step_shell,
    run_step_shell,
)

WORKFLOW = "outcomeeng-verification.yml"
GATE_STEP = "Gate check on sealed review verdict"

STALE_SHA = "3333333333333333333333333333333333333333"
RUN_TOKEN = "2026-01-02" + "_" + "03-04-05-678-deadbeef"


def _run_gate(
    *,
    verdict: str,
    head_ref: str = HEAD_SHA,
    scope: str = f"{BASE_SHA}..{HEAD_SHA}",
    reviewed_head: str = HEAD_SHA,
):
    step = read_step_shell(WORKFLOW, GATE_STEP)
    return run_step_shell(
        step,
        {
            "HEAD_REF": head_ref,
            "SCOPE": scope,
            "REVIEWED_HEAD": reviewed_head,
            "VERDICT": verdict,
        },
    )


def _resolve_review(
    tmp_path: Path, *, terminal_status: str, events: tuple[dict[str, object], ...]
) -> Resolution:
    run = SavedRun(
        token=RUN_TOKEN,
        scope=PULL_REQUEST_SCOPE,
        terminal_status=terminal_status,
        events=events,
    )
    return resolve_sealed_run(
        tmp_path,
        skill_command="review run",
        runs=[run],
        agent_output=f"Sealed review run token: {RUN_TOKEN}\n",
    )


def test_approved_matching_head_passes() -> None:
    verdict = json.dumps(
        {
            "runToken": RUN_TOKEN,
            "terminalStatus": "approved",
            "sealed": True,
        }
    )
    result = _run_gate(verdict=verdict, reviewed_head=HEAD_SHA)
    assert result.returncode == 0, result.stderr


def test_missing_reviewed_head_fails_closed_even_when_scope_matches_head() -> None:
    verdict = json.dumps(
        {
            "runToken": RUN_TOKEN,
            "terminalStatus": "approved",
            "sealed": True,
        }
    )
    result = _run_gate(verdict=verdict, reviewed_head="", scope=f"{BASE_SHA}..{HEAD_SHA}")
    assert result.returncode != 0
    assert "::error::" in result.stderr


@pytest.mark.parametrize("status", ["rejected", "failed", "pending", ""])
def test_non_approved_verdict_fails_with_actionable_error(status: str) -> None:
    verdict = json.dumps(
        {
            "runToken": RUN_TOKEN,
            "terminalStatus": status,
            "sealed": True,
        }
    )
    result = _run_gate(verdict=verdict, reviewed_head=HEAD_SHA)
    assert result.returncode != 0
    assert "::error::" in result.stderr
    assert "expected approved" in result.stderr
    assert f"terminalStatus={status}" in result.stderr


def test_stale_reviewed_head_fails_with_actionable_error() -> None:
    verdict = json.dumps(
        {
            "runToken": RUN_TOKEN,
            "terminalStatus": "approved",
            "sealed": True,
        }
    )
    result = _run_gate(verdict=verdict, reviewed_head=STALE_SHA)
    assert result.returncode != 0
    assert "::error::" in result.stderr
    assert STALE_SHA in result.stderr
    assert HEAD_SHA in result.stderr


def test_malformed_verdict_json_fails_with_actionable_error() -> None:
    result = _run_gate(verdict="not-json")
    assert result.returncode != 0
    assert "::error::" in result.stderr


def test_resolve_sealed_review_run_emits_verdict_and_cloud_event_head_for_rejected_run(
    tmp_path: Path,
) -> None:
    resolution = _resolve_review(
        tmp_path,
        terminal_status="rejected",
        events=(
            {
                "type": "sh.spx.verify.run-context",
                "data": {"headCommit": HEAD_SHA, "scope": f"{BASE_SHA}..{HEAD_SHA}"},
            },
        ),
    )
    assert resolution.process.returncode == 0, resolution.log
    assert resolution.outputs["scope"] == f"{BASE_SHA}..{HEAD_SHA}"
    assert resolution.outputs["reviewed_head"] == HEAD_SHA
    assert json.loads(resolution.outputs["verdict"])["terminalStatus"] == "rejected"


def test_resolve_sealed_review_run_preserves_stale_head_from_cloud_event(
    tmp_path: Path,
) -> None:
    resolution = _resolve_review(
        tmp_path,
        terminal_status="approved",
        events=(
            {
                "type": "sh.spx.verify.run-context",
                "data": {"headCommit": STALE_SHA, "scope": f"{BASE_SHA}..{STALE_SHA}"},
            },
        ),
    )
    assert resolution.process.returncode == 0, resolution.log
    assert resolution.outputs["reviewed_head"] == STALE_SHA


def test_resolve_sealed_review_run_emits_empty_reviewed_head_when_absent(
    tmp_path: Path,
) -> None:
    resolution = _resolve_review(
        tmp_path,
        terminal_status="approved",
        events=({"type": "sh.spx.verify.run-started", "data": {}},),
    )
    assert resolution.process.returncode == 0, resolution.log
    assert resolution.outputs["reviewed_head"] == ""


def test_gate_sanitizes_workflow_command_injection_in_error_output() -> None:
    verdict = json.dumps(
        {
            "runToken": f"{RUN_TOKEN}\n::add-mask::secret",
            "terminalStatus": "rejected\r\n::warning::injected",
            "sealed": True,
        }
    )
    result = _run_gate(verdict=verdict, reviewed_head=HEAD_SHA)
    assert result.returncode != 0
    lines = [line for line in result.stderr.splitlines() if line.strip()]
    assert len(lines) == 1
    assert lines[0].startswith("::error::")
    assert "%0A::add-mask::secret" in lines[0]
    assert "%0D%0A::warning::injected" in lines[0]
