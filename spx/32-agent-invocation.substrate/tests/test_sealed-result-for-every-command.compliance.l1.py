"""Compliance evidence: no skill command passes without a sealed verification run.

The resolution step runs for the review, for another command and for an empty
one. Without a sealed run it fails and shows how the agent's output ends, also
when the agent's step failed. With one, a command other than the review passes,
whatever type the run has. Where no agent ran, there is no result to ask for.
The last tests run the agent's step and the resolution as the job ships them,
so they also show when the resolution runs.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from gh_actions_testing.harnesses.github_commands import (
    error_commands,
    fenced_blocks,
    unescape_command_data,
)
from gh_actions_testing.harnesses.sealed_run_resolution import (
    PULL_REQUEST_SCOPE,
    Resolution,
    resolve_sealed_run,
)
from gh_actions_testing.harnesses.verification_job import (
    AGENT_STEP,
    RESOLUTION,
    run_verification_job,
)
from gh_actions_testing.harnesses.verification_runs import SavedRun

TOKEN = "2026-01-02_03-04-05-678-deadbeef0000"
REVIEW = "review run"
OTHER_COMMANDS = ["audit evidence", ""]
SHOWN_LINES = 20


def _only_error(resolution: Resolution) -> str:
    errors = error_commands(resolution.log)
    assert len(errors) == 1, f"expected one error, got {errors}"
    return errors[0]


def _numbered_lines(count: int) -> list[str]:
    return [f"agent line {number:02d}" for number in range(1, count + 1)]


@pytest.mark.parametrize(
    "runs",
    [[], [SavedRun(token=TOKEN, scope=PULL_REQUEST_SCOPE, sealed=False)]],
    ids=["no-run", "unsealed-run"],
)
@pytest.mark.parametrize("agent_outcome", ["success", "failure"])
@pytest.mark.parametrize("skill_command", [REVIEW, *OTHER_COMMANDS])
def test_command_without_a_sealed_run_fails(
    skill_command: str, agent_outcome: str, runs: list[SavedRun], tmp_path: Path
) -> None:
    """The agent's claim of a sealed run counts for nothing without the run."""
    resolution = resolve_sealed_run(
        tmp_path,
        skill_command=skill_command,
        runs=runs,
        agent_output=f"Approved and sealed.\n{TOKEN}\n",
        agent_outcome=agent_outcome,
    )

    assert resolution.process.returncode != 0
    assert re.search(r"(?i)\bno sealed\b", _only_error(resolution))


@pytest.mark.parametrize("skill_command", [REVIEW, *OTHER_COMMANDS])
def test_agent_that_fails_before_any_output_gets_the_same_error(
    skill_command: str, tmp_path: Path
) -> None:
    """A missing output file hides neither the failure nor its error."""
    resolution = resolve_sealed_run(
        tmp_path,
        skill_command=skill_command,
        runs=[],
        agent_output=None,
        agent_outcome="failure",
    )

    assert resolution.process.returncode != 0
    assert re.search(r"(?i)\bno sealed\b", _only_error(resolution))


@pytest.mark.parametrize("skill_command", [REVIEW, *OTHER_COMMANDS])
def test_agent_that_never_ran_owes_no_result(
    skill_command: str, tmp_path: Path
) -> None:
    """An earlier failed step is not reported a second time as a missing run."""
    resolution = resolve_sealed_run(
        tmp_path,
        skill_command=skill_command,
        runs=[],
        agent_output=None,
        agent_outcome="skipped",
    )

    assert resolution.process.returncode == 0, resolution.log
    assert error_commands(resolution.log) == []
    assert resolution.outputs == {}


def test_error_is_the_same_whatever_left_the_run_missing(tmp_path: Path) -> None:
    """The host names no cause, because it knows only that it found no sealed run."""
    unsealed = SavedRun(token=TOKEN, scope=PULL_REQUEST_SCOPE, sealed=False)
    situations = [
        (skill_command, runs)
        for skill_command in (REVIEW, *OTHER_COMMANDS)
        for runs in ([], [unsealed])
    ]

    errors = {
        _only_error(
            resolve_sealed_run(
                tmp_path / f"situation-{number}",
                skill_command=skill_command,
                runs=runs,
                agent_output="The review was refused.\n",
            )
        )
        for number, (skill_command, runs) in enumerate(situations)
    }

    assert len(errors) == 1, errors


@pytest.mark.parametrize("written", [1, SHOWN_LINES, SHOWN_LINES + 1, 3 * SHOWN_LINES])
@pytest.mark.parametrize("skill_command", [REVIEW, *OTHER_COMMANDS])
def test_error_carries_the_last_lines_of_the_agent(
    skill_command: str, written: int, tmp_path: Path
) -> None:
    """The error ends with the last 20 lines, or with all of them when there are fewer."""
    lines = _numbered_lines(written)

    resolution = resolve_sealed_run(
        tmp_path,
        skill_command=skill_command,
        runs=[],
        agent_output="\n".join(lines) + "\n",
    )

    error = unescape_command_data(_only_error(resolution))
    shown = re.findall(r"agent line \d{2}", error)
    assert shown == lines[-SHOWN_LINES:]


@pytest.mark.parametrize("skill_command", [REVIEW, *OTHER_COMMANDS])
def test_agent_lines_reach_the_error_escaped(
    skill_command: str, tmp_path: Path
) -> None:
    """A `%` or line break in the agent's output starts no second command."""
    agent_output = "100% done %0A\nreturn\r::warning::injected\n::error::injected\n"

    resolution = resolve_sealed_run(
        tmp_path, skill_command=skill_command, runs=[], agent_output=agent_output
    )

    assert not re.search(r"(?m)^::warning::", resolution.log)
    assert agent_output.rstrip("\n") in unescape_command_data(_only_error(resolution))


@pytest.mark.parametrize("verification_type", ["review", "audit", "test", "probe"])
@pytest.mark.parametrize("skill_command", OTHER_COMMANDS)
def test_other_command_passes_with_a_sealed_run_of_any_type(
    skill_command: str, verification_type: str, tmp_path: Path
) -> None:
    """A sealed run is a result for another command, a rejected one included."""
    run = SavedRun(
        token=TOKEN,
        scope="docs/example.md",
        verification_type=verification_type,
        terminal_status="rejected",
    )

    resolution = resolve_sealed_run(
        tmp_path, skill_command=skill_command, runs=[run], agent_output="Done.\n"
    )

    assert resolution.process.returncode == 0, resolution.log
    assert error_commands(resolution.log) == []


@pytest.mark.parametrize("fence", ["```", "`````"])
def test_agent_lines_stay_one_block_in_the_summary(fence: str, tmp_path: Path) -> None:
    """A fence in the agent's output does not end the block that shows the output."""
    agent_output = f"before\n{fence}\n# not a heading\n{fence}text\nafter"

    resolution = resolve_sealed_run(
        tmp_path, skill_command=REVIEW, runs=[], agent_output=f"{agent_output}\n"
    )

    assert fenced_blocks(resolution.summary) == [agent_output]


@pytest.mark.parametrize("agent_exit", [0, 1])
@pytest.mark.parametrize("skill_command", [REVIEW, *OTHER_COMMANDS])
def test_job_reports_the_missing_run_however_the_agent_ended(
    skill_command: str, agent_exit: int, tmp_path: Path
) -> None:
    """The resolution runs after a failed agent too, and the job fails either way."""
    job = run_verification_job(
        tmp_path,
        skill_command=skill_command,
        agent_prints="Connection lost.\n",
        agent_exit=agent_exit,
    )

    assert job.run.outcomes[AGENT_STEP] == ("failure" if agent_exit else "success")
    errors = error_commands(job.run.logs[RESOLUTION])
    assert len(errors) == 1, job.run.log
    assert re.search(r"(?i)\bno sealed\b", errors[0])
    assert "Connection lost." in errors[0]
    assert job.run.result == "failure"
    assert not job.posts_verdict


def test_canceled_job_reports_no_missing_run(tmp_path: Path) -> None:
    """Whoever cancels the run gets no error about a result the agent could not save."""
    job = run_verification_job(tmp_path, cancelled_during=AGENT_STEP)

    assert job.run.outcomes[RESOLUTION] == "skipped"
    assert error_commands(job.run.log) == []
    assert not job.posts_verdict
