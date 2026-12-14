"""Compliance evidence: verification host check fails on rejected or stale sealed review verdicts."""

from __future__ import annotations

import json
import os
import stat
from pathlib import Path

import pytest

from gh_actions_testing.harnesses.workflow_steps import (
    read_step_shell,
    run_step_shell,
)

WORKFLOW = "outcomeeng-verification.yml"
GATE_STEP = "Gate check on sealed review verdict"
RESOLVE_STEP = "Resolve sealed review run"

BASE_SHA = "1111111111111111111111111111111111111111"
HEAD_SHA = "2222222222222222222222222222222222222222"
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


def test_approved_matching_head_passes() -> None:
    verdict = json.dumps(
        {
            "runToken": RUN_TOKEN,
            "terminalStatus": "approved",
            "sealed": True,
            "headCommit": HEAD_SHA,
        }
    )
    result = _run_gate(verdict=verdict)
    assert result.returncode == 0, result.stderr


def test_approved_matching_head_via_scope_fallback_passes() -> None:
    verdict = json.dumps(
        {
            "runToken": RUN_TOKEN,
            "terminalStatus": "approved",
            "sealed": True,
        }
    )
    result = _run_gate(verdict=verdict, reviewed_head="", scope=f"{BASE_SHA}..{HEAD_SHA}")
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("status", ["rejected", "failed", "pending", ""])
def test_non_approved_verdict_fails_with_actionable_error(status: str) -> None:
    verdict = json.dumps(
        {
            "runToken": RUN_TOKEN,
            "terminalStatus": status,
            "sealed": True,
            "headCommit": HEAD_SHA,
        }
    )
    result = _run_gate(verdict=verdict)
    assert result.returncode != 0
    assert "::error::" in result.stderr
    assert status or "expected approved" in result.stderr


def test_stale_reviewed_head_fails_with_actionable_error() -> None:
    verdict = json.dumps(
        {
            "runToken": RUN_TOKEN,
            "terminalStatus": "approved",
            "sealed": True,
            "headCommit": STALE_SHA,
        }
    )
    result = _run_gate(verdict=verdict, reviewed_head=STALE_SHA)
    assert result.returncode != 0
    assert "::error::" in result.stderr
    assert STALE_SHA in result.stderr
    assert HEAD_SHA in result.stderr


def test_stale_scope_head_when_reviewed_head_empty_fails() -> None:
    verdict = json.dumps(
        {
            "runToken": RUN_TOKEN,
            "terminalStatus": "approved",
            "sealed": True,
        }
    )
    result = _run_gate(verdict=verdict, reviewed_head="", scope=f"{BASE_SHA}..{STALE_SHA}")
    assert result.returncode != 0
    assert "::error::" in result.stderr


def test_malformed_verdict_json_fails_with_actionable_error() -> None:
    result = _run_gate(verdict="not-json")
    assert result.returncode != 0
    assert "::error::" in result.stderr


def test_resolve_sealed_review_run_emits_verdict_for_rejected_run(tmp_path: Path) -> None:
    runner_temp = tmp_path / "temp"
    runner_temp.mkdir()
    github_output = tmp_path / "github_output.txt"
    github_output.write_text("", encoding="utf-8")

    output_file = runner_temp / "outcomeeng-verification-output.txt"
    output_file.write_text(f"Sealed review run token: {RUN_TOKEN}\n", encoding="utf-8")

    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    fake_spx = fake_bin / "spx"
    journal_payload = json.dumps(
        {
            "runToken": RUN_TOKEN,
            "sealed": True,
            "terminalStatus": "rejected",
            "headCommit": HEAD_SHA,
            "scope": f"{BASE_SHA}..{HEAD_SHA}",
            "events": [{"kind": "run_started", "payload": {"headCommit": HEAD_SHA}}],
        }
    )
    fake_spx.write_text(
        f"#!/usr/bin/env bash\nprintf '%s\\n' '{journal_payload}'\n",
        encoding="utf-8",
    )
    fake_spx.chmod(fake_spx.stat().st_mode | stat.S_IEXEC)

    step = read_step_shell(WORKFLOW, RESOLVE_STEP)
    result = run_step_shell(
        step,
        {
            "RUNNER_TEMP": str(runner_temp),
            "GITHUB_OUTPUT": str(github_output),
            "BASE_REF": BASE_SHA,
            "HEAD_REF": HEAD_SHA,
            "PATH": f"{fake_bin}:{os.environ.get('PATH', '')}",
        },
    )
    assert result.returncode == 0, result.stderr
    emitted = github_output.read_text(encoding="utf-8")
    assert f"scope={BASE_SHA}..{HEAD_SHA}" in emitted
    assert f"reviewed_head={HEAD_SHA}" in emitted
    assert '"terminalStatus":"rejected"' in emitted
