"""Run the verification host's sealed-run resolution over staged saved runs."""

from __future__ import annotations

import os
import subprocess
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from gh_actions_testing.harnesses.github_commands import parse_github_file_commands
from gh_actions_testing.harnesses.verification_runs import SavedRun, stage_saved_runs
from gh_actions_testing.harnesses.workflow_steps import read_step_shell, run_step_shell

WORKFLOW = "outcomeeng-verification.yml"
STEP_NAME = "Resolve sealed review run"

BASE_SHA = "1" * 40
HEAD_SHA = "2" * 40
PULL_REQUEST_SCOPE = f"{BASE_SHA}..{HEAD_SHA}"


@dataclass(frozen=True)
class Resolution:
    """What the step left behind: its exit, its log, its outputs and its summary."""

    process: subprocess.CompletedProcess[str]
    outputs: dict[str, str]
    summary: str

    @property
    def log(self) -> str:
        return self.process.stdout + self.process.stderr


def resolve_sealed_run(
    work_dir: Path,
    *,
    skill_command: str,
    runs: Iterable[SavedRun],
    agent_output: str | None,
    agent_outcome: str = "success",
) -> Resolution:
    """Execute the shipped step for the pull request `BASE_SHA..HEAD_SHA`.

    `agent_outcome` is how GitHub Actions reports the agent's step. An
    `agent_output` of `None` leaves out the file the agent's output goes to.
    """
    runner_temp = work_dir / "temp"
    runner_temp.mkdir(parents=True)
    if agent_output is not None:
        agent_log = runner_temp / "outcomeeng-verification-output.txt"
        agent_log.write_bytes(agent_output.encode("utf-8"))
    github_output = work_dir / "github_output.txt"
    github_output.touch()
    summary = work_dir / "summary.md"
    summary.touch()
    bin_dir = stage_saved_runs(work_dir, runs)

    process = run_step_shell(
        read_step_shell(WORKFLOW, STEP_NAME),
        {
            "PATH": f"{bin_dir}:{os.environ.get('PATH', '')}",
            "RUNNER_TEMP": str(runner_temp),
            "GITHUB_OUTPUT": str(github_output),
            "GITHUB_STEP_SUMMARY": str(summary),
            "BASE_REF": BASE_SHA,
            "HEAD_REF": HEAD_SHA,
            "SKILL_COMMAND": skill_command,
            "AGENT_OUTCOME": agent_outcome,
        },
        working_directory=work_dir,
    )
    outputs = parse_github_file_commands(github_output.read_text(encoding="utf-8"))
    return Resolution(process, outputs, summary.read_text(encoding="utf-8"))
