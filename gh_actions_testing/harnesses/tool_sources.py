"""Run the verification host's steps that choose and check its tool versions."""

from __future__ import annotations

import json
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

from gh_actions_testing.harnesses.workflow_steps import read_step_shell, run_step_shell

WORKFLOW = "outcomeeng-verification.yml"
RESOLVE_STEP = "Resolve tool sources"
VALIDATE_STEP = "Validate spx commit"
HOST_PATH = ".github/workflows/outcomeeng-verification.yml"


def job_context(repository: str, ref: str) -> str:
    """What `toJSON(job)` holds for a job of the host called at this ref."""
    return json.dumps(
        {
            "status": "success",
            "workflow_ref": f"{repository}/{HOST_PATH}@{ref}",
            "workflow_repository": repository,
            "workflow_file_path": HOST_PATH,
        },
        indent=2,
    )


@dataclass(frozen=True)
class ToolSources:
    """How the step ended, and the raw text of both files it writes to."""

    process: subprocess.CompletedProcess[str]
    output_text: str
    summary_text: str


def resolve_tool_sources(
    work_dir: Path,
    context: str,
    *,
    ref: str,
    spx_commit: str,
    skill_repository: str,
) -> ToolSources:
    """Execute the shipped step for one call of the host."""
    github_output = work_dir / "github_output"
    github_output.touch()
    step_summary = work_dir / "step_summary"
    step_summary.touch()
    process = run_step_shell(
        read_step_shell(WORKFLOW, RESOLVE_STEP),
        {
            "PATH": os.environ.get("PATH", ""),
            "GITHUB_OUTPUT": str(github_output),
            "GITHUB_STEP_SUMMARY": str(step_summary),
            "JOB_CONTEXT": context,
            "INPUT_REF": ref,
            "INPUT_SPX_COMMIT": spx_commit,
            "SKILL_REPOSITORY": skill_repository,
        },
        working_directory=work_dir,
    )
    return ToolSources(
        process=process,
        output_text=github_output.read_text(encoding="utf-8"),
        summary_text=step_summary.read_text(encoding="utf-8"),
    )


def validate_spx_commit(
    *, spx_ref: str, spx_from_main: str
) -> subprocess.CompletedProcess[str]:
    """Execute the shipped step that checks the form of the chosen `spx` ref."""
    return run_step_shell(
        read_step_shell(WORKFLOW, VALIDATE_STEP),
        {"SPX_REF": spx_ref, "SPX_FROM_MAIN": spx_from_main},
    )
