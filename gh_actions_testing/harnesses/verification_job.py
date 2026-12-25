"""Run the verification host's job from the base check to the sealed-run resolution.

A stub stands for the agent CLI. It records the prompt it is started with, prints
what the case gives it and ends with the case's exit code. The base check, the
agent step and the resolution are the shipped shell.
"""

from __future__ import annotations

import os
import stat
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from gh_actions_testing.harnesses.job_runner import (
    JobRun,
    JobState,
    condition_holds,
    read_job,
    run_job_steps,
)
from gh_actions_testing.harnesses.pull_request_repository import stage_pull_request
from gh_actions_testing.harnesses.verification_runs import SavedRun, stage_saved_runs

WORKFLOW = "outcomeeng-verification.yml"
JOB = "run-verification"
VERDICT_JOB = "post-verdict"
BASE_CHECK = "Check head contains base tip"
AGENT_STEP = "Run verification skill"
RESOLUTION = "Resolve sealed review run"

FORK_POINT = "1" * 40
REVIEW_TOKEN = "2026-01-02_03-04-05-678-deadbeef0000"


@dataclass(frozen=True)
class VerificationJob:
    """The job's run, the prompt the agent got, and whether a verdict is posted."""

    run: JobRun
    agent_prompt: str | None
    posts_verdict: bool


def run_verification_job(
    work_dir: Path,
    *,
    skill_command: str = "review run",
    seals_review: bool = False,
    agent_prints: str = "",
    agent_exit: int = 0,
    missing_base_subjects: Sequence[str] = (),
    cancelled_during: str | None = None,
) -> VerificationJob:
    """Run the job for a head that lacks `missing_base_subjects` of its base branch."""
    repository = stage_pull_request(
        work_dir / "checkout",
        base_subjects=missing_base_subjects,
        head_has_tip=not missing_base_subjects,
    )
    scope = f"{FORK_POINT}..{repository.head}"
    runs = [SavedRun(token=REVIEW_TOKEN, scope=scope)] if seals_review else []
    bin_dir = stage_saved_runs(work_dir, runs)
    prompt_file = work_dir / "agent_prompt.txt"
    printed = work_dir / "agent_prints.txt"
    printed.write_text(agent_prints, encoding="utf-8")
    agent = bin_dir / "claude"
    agent.write_text(
        "#!/bin/bash\n"
        f"printf '%s' \"${{@: -1}}\" > '{prompt_file}'\n"
        f"cat '{printed}'\n"
        f"exit {agent_exit}\n",
        encoding="utf-8",
    )
    agent.chmod(agent.stat().st_mode | stat.S_IXUSR)

    runner_temp = work_dir / "temp"
    plugin = runner_temp / "verification-skill-source" / "plugin" / ".claude-plugin"
    plugin.mkdir(parents=True)
    (plugin / "plugin.json").write_text('{"name": "product-graph"}', encoding="utf-8")

    run = run_job_steps(
        WORKFLOW,
        JOB,
        (BASE_CHECK, AGENT_STEP, RESOLUTION),
        values={
            "github.event.pull_request.base.ref": repository.base_branch,
            "inputs.agent": "claude-code",
            "inputs.skill": "product-graph",
            "inputs.skill_command": skill_command,
            "needs.filter-changes.outputs.changed_files": "docs/example.md",
            "runner.temp": str(runner_temp),
            "secrets.ANTHROPIC_API_KEY": "",
            "secrets.CLAUDE_CODE_OAUTH_TOKEN": "",
            "steps.diff-refs.outputs.base_ref": FORK_POINT,
            "steps.diff-refs.outputs.head_ref": repository.head,
            "steps.skill-path.outputs.skill_path": "plugin",
            "steps.verification-model.outputs.model": "sonnet",
        },
        environment={
            "PATH": f"{bin_dir}:{os.environ.get('PATH', '')}",
            "GITHUB_WORKSPACE": str(repository.root),
            "RUNNER_TEMP": str(runner_temp),
        },
        work_dir=work_dir,
        working_directory=repository.root,
        cancelled_during=cancelled_during,
    )
    verdict_state = JobState(
        {f"needs.{JOB}.outputs.verdict": run.outputs["verdict"]}, status=run.result
    )
    return VerificationJob(
        run=run,
        agent_prompt=(
            prompt_file.read_text(encoding="utf-8") if prompt_file.exists() else None
        ),
        posts_verdict=condition_holds(
            read_job(WORKFLOW, VERDICT_JOB)["if"], verdict_state
        ),
    )
