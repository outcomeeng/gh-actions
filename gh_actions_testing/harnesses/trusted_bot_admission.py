"""Run the verification host's bot admission step for one pull request."""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

from gh_actions_testing.harnesses.github_commands import read_file_commands
from gh_actions_testing.harnesses.workflow_steps import read_step_shell, run_step_shell

WORKFLOW = "outcomeeng-verification.yml"
STEP = "Admit trusted bot"
BASE_REPO = "acme/widget"


def _split_output_lines(text: str) -> list[str]:
    """Split `GITHUB_OUTPUT` only on line feeds, keeping trailing carriage returns."""
    if not text:
        return []
    lines = text.split("\n")
    if lines[-1] == "":
        lines.pop()
    return lines


@dataclass(frozen=True)
class PullRequest:
    """What GitHub's event says about a pull request and its author."""

    author: str
    author_type: str
    head_repo: str = BASE_REPO


@dataclass(frozen=True)
class Admission:
    """How the step ended, and every line it wrote to `GITHUB_OUTPUT`."""

    process: subprocess.CompletedProcess[str]
    output_lines: list[str]

    @property
    def decision(self) -> tuple[int, list[str]]:
        """The exit code with every line written, as one value to compare."""
        return self.process.returncode, self.output_lines


def admit(
    work_dir: Path,
    pull_request: PullRequest,
    *,
    trusted_bots: str,
    permission_authorized: str = "false",
    base_repo: str = BASE_REPO,
) -> Admission:
    """Execute the shipped step after a permission check that ended without an error."""
    github_output = work_dir / "github_output"
    github_output.touch()
    process = run_step_shell(
        read_step_shell(WORKFLOW, STEP),
        {
            "PATH": os.environ.get("PATH", ""),
            "GITHUB_OUTPUT": str(github_output),
            "PERMISSION_AUTHORIZED": permission_authorized,
            "PR_AUTHOR": pull_request.author,
            "PR_AUTHOR_TYPE": pull_request.author_type,
            "HEAD_REPO": pull_request.head_repo,
            "REPO": base_repo,
            "TRUSTED_BOTS": trusted_bots,
        },
        working_directory=work_dir,
    )
    return Admission(
        process=process,
        output_lines=_split_output_lines(read_file_commands(github_output)),
    )
