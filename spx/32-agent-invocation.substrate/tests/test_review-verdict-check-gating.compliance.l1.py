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


def _run_resolve(tmp_path: Path, journal: dict[str, object]):
    runner_temp = tmp_path / "temp"
    runner_temp.mkdir()
    github_output = tmp_path / "github_output.txt"
    github_output.write_text("", encoding="utf-8")

    output_file = runner_temp / "outcomeeng-verification-output.txt"
    output_file.write_text(f"Sealed review run token: {RUN_TOKEN}\n", encoding="utf-8")

    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    fake_spx = fake_bin / "spx"
    journal_payload = json.dumps(journal)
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
    return result, github_output.read_text(encoding="utf-8")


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
    journal = {
        "runToken": RUN_TOKEN,
        "sealed": True,
        "terminalStatus": "rejected",
        "events": [
            {
                "type": "sh.spx.verify.run-context",
                "data": {"headCommit": HEAD_SHA, "scope": f"{BASE_SHA}..{HEAD_SHA}"},
            }
        ],
    }
    result, emitted = _run_resolve(tmp_path, journal)
    assert result.returncode == 0, result.stderr
    assert f"scope={BASE_SHA}..{HEAD_SHA}\n" in emitted
    assert f"reviewed_head={HEAD_SHA}\n" in emitted
    assert '"terminalStatus":"rejected"' in emitted


def test_resolve_sealed_review_run_preserves_stale_head_from_cloud_event(
    tmp_path: Path,
) -> None:
    journal = {
        "runToken": RUN_TOKEN,
        "sealed": True,
        "terminalStatus": "approved",
        "events": [
            {
                "type": "sh.spx.verify.run-context",
                "data": {"headCommit": STALE_SHA, "scope": f"{BASE_SHA}..{STALE_SHA}"},
            }
        ],
    }
    result, emitted = _run_resolve(tmp_path, journal)
    assert result.returncode == 0, result.stderr
    assert f"reviewed_head={STALE_SHA}\n" in emitted


def test_resolve_sealed_review_run_emits_empty_reviewed_head_when_absent(
    tmp_path: Path,
) -> None:
    journal = {
        "runToken": RUN_TOKEN,
        "sealed": True,
        "terminalStatus": "approved",
        "events": [{"type": "sh.spx.verify.run-started", "data": {}}],
    }
    result, emitted = _run_resolve(tmp_path, journal)
    assert result.returncode == 0, result.stderr
    assert "reviewed_head=\n" in emitted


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
