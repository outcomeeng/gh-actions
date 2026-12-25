"""Compliance evidence: no agent run starts for a head that lacks the base tip.

The base-tip check of the verification host runs in a real repository that
stands as a full-history pull-request checkout does. The check passes when the
head holds the tip of the fetched base branch. Otherwise it fails with one error
that tells the author what is missing and how to bring it in, and the job's
agent step does not start.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

from gh_actions_testing.harnesses.github_commands import (
    error_commands,
    fenced_blocks,
    unescape_command_data,
)
from gh_actions_testing.harnesses.pull_request_repository import (
    PullRequestRepository,
    stage_pull_request,
)
from gh_actions_testing.harnesses.verification_job import (
    AGENT_STEP,
    run_verification_job,
)
from gh_actions_testing.harnesses.workflow_steps import read_step_shell, run_step_shell

WORKFLOW = "outcomeeng-verification.yml"
STEP_NAME = "Check head contains base tip"
ABBREVIATED = 7


def _run_check(
    repository: PullRequestRepository, tmp_path: Path
) -> subprocess.CompletedProcess[str]:
    summary = tmp_path / "summary.md"
    summary.touch()
    return run_step_shell(
        read_step_shell(WORKFLOW, STEP_NAME),
        {
            "BASE_BRANCH": repository.base_branch,
            "HEAD_SHA": repository.head,
            "GITHUB_STEP_SUMMARY": str(summary),
        },
        working_directory=repository.root,
    )


def _only_error(check: subprocess.CompletedProcess[str]) -> str:
    errors = error_commands(check.stdout + check.stderr)
    assert len(errors) == 1, f"expected one error, got {errors}"
    return errors[0]


@pytest.mark.parametrize("base_subjects", [(), ("fix: one",), ("fix: one", "fix: two")])
def test_head_that_holds_the_base_tip_passes(
    base_subjects: tuple[str, ...], tmp_path: Path
) -> None:
    """A head that merged the base branch, or whose base never moved, passes."""
    repository = stage_pull_request(
        tmp_path / "checkout", base_subjects=base_subjects, head_has_tip=True
    )

    check = _run_check(repository, tmp_path)

    assert check.returncode == 0, check.stdout + check.stderr
    assert error_commands(check.stdout + check.stderr) == []


@pytest.mark.parametrize("base_branch", ["main", "release/2.x"])
@pytest.mark.parametrize(
    "base_subjects",
    [("chore(deps): update one",), ("fix: first", "feat: second", "docs: third")],
)
def test_head_that_lacks_the_base_tip_fails_and_says_what_clears_it(
    base_subjects: tuple[str, ...], base_branch: str, tmp_path: Path
) -> None:
    """The error names head, tip, number and subjects of the commits, and the remedy."""
    repository = stage_pull_request(
        tmp_path / "checkout", base_branch=base_branch, base_subjects=base_subjects
    )

    check = _run_check(repository, tmp_path)

    assert check.returncode != 0
    error = unescape_command_data(_only_error(check))
    assert repository.head[:ABBREVIATED] in error
    assert repository.tip[:ABBREVIATED] in error
    assert re.search(rf"\b{len(base_subjects)} commits?\b", error), error
    for subject in base_subjects:
        assert subject in error
    remedy = rf"(?i)\b(merge|rebase)\b[^.]*{re.escape(base_branch)}"
    assert re.search(remedy, error), error


def test_commit_subjects_and_branch_name_reach_the_error_escaped(tmp_path: Path) -> None:
    """A `%` or line break in a subject or branch name starts no second command."""
    base_branch = "release/50%0Aoff"
    base_subjects = ("fix: 100% done %0A", "fix: return\r::warning::injected")
    repository = stage_pull_request(
        tmp_path / "checkout", base_branch=base_branch, base_subjects=base_subjects
    )

    check = _run_check(repository, tmp_path)

    assert check.returncode != 0
    output = check.stdout + check.stderr
    assert not re.search(r"(?m)^::warning::", output)
    error = unescape_command_data(_only_error(check))
    for value in (base_branch, *base_subjects):
        assert value in error


def test_commit_subjects_stay_one_block_in_the_summary(tmp_path: Path) -> None:
    """A subject that carries a fence after a line break does not end the block."""
    repository = stage_pull_request(
        tmp_path / "checkout", base_subjects=("fix: one\r```\r# not a heading",)
    )

    check = _run_check(repository, tmp_path)

    assert check.returncode != 0
    summary = (tmp_path / "summary.md").read_bytes().decode("utf-8")
    blocks = fenced_blocks(summary)
    assert len(blocks) == 1
    assert "# not a heading" in blocks[0]


def test_agent_does_not_start_for_a_head_that_lacks_the_base_tip(tmp_path: Path) -> None:
    """The job ends with the check's error alone, before it spends an agent run."""
    job = run_verification_job(tmp_path, missing_base_subjects=("fix: one",))

    assert job.agent_prompt is None
    assert job.run.outcomes[AGENT_STEP] == "skipped"
    assert len(error_commands(job.run.log)) == 1, job.run.log
    assert job.run.result == "failure"


def test_agent_starts_for_a_head_that_holds_the_base_tip(tmp_path: Path) -> None:
    """The check holds back no pull request that is up to date."""
    job = run_verification_job(tmp_path)

    assert job.agent_prompt is not None
