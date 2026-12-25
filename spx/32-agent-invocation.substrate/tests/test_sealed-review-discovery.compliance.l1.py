"""Compliance evidence: the host finds the sealed review without the agent's words.

The resolution step runs over saved runs that differ in age, seal, scope and
verification type, while the agent's final text names the right run, another
one, or none. The step has to post the newest sealed review of the pull
request's scope each time, and to fail when no such run is left.
"""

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
from gh_actions_testing.harnesses.verification_job import (
    REVIEW_TOKEN,
    run_verification_job,
)
from gh_actions_testing.harnesses.verification_runs import SavedRun

OLDER = "2026-01-02_03-04-05-678-ffffffffffff"
NEWER = "2026-01-02_03-04-05-679-000000000000"
NEWEST = "2026-01-03_00-00-00-000-111111111111"
OTHER_SCOPE = f"{BASE_SHA}..{'3' * 40}"


def _review(token: str, *, scope: str = PULL_REQUEST_SCOPE, sealed: bool = True) -> SavedRun:
    head = scope.partition("..")[2]
    event = {"type": "sh.spx.verify.run-context", "data": {"headCommit": head}}
    return SavedRun(token=token, scope=scope, sealed=sealed, events=(event,))


def _resolve(tmp_path: Path, runs: list[SavedRun], agent_output: str) -> Resolution:
    return resolve_sealed_run(
        tmp_path, skill_command="review run", runs=runs, agent_output=agent_output
    )


def _selected_token(resolution: Resolution) -> str:
    assert resolution.process.returncode == 0, resolution.log
    return json.loads(resolution.outputs["verdict"])["runToken"]


@pytest.mark.parametrize("newest_first", [True, False])
@pytest.mark.parametrize(
    "agent_output",
    [
        f"Approved.\n{NEWER}\n",
        f"Approved.\n{OLDER}\n",
        "Approved. The run is sealed.\n",
        "",
    ],
    ids=["names-it", "names-another", "names-none", "says-nothing"],
)
def test_newest_sealed_review_is_selected_whatever_the_agent_says(
    agent_output: str, newest_first: bool, tmp_path: Path
) -> None:
    """The newest sealed review wins, in whichever order the runs were written."""
    runs = [_review(NEWER), _review(OLDER)]
    if not newest_first:
        runs.reverse()

    resolution = _resolve(tmp_path, runs, agent_output)

    assert _selected_token(resolution) == NEWER
    assert resolution.outputs["scope"] == PULL_REQUEST_SCOPE
    assert resolution.outputs["reviewed_head"] == HEAD_SHA


def test_review_sealed_before_the_agent_failed_is_still_selected(
    tmp_path: Path,
) -> None:
    """A finished review is not lost when the agent's step fails after it."""
    resolution = resolve_sealed_run(
        tmp_path,
        skill_command="review run",
        runs=[_review(NEWER)],
        agent_output="Connection lost.\n",
        agent_outcome="failure",
    )

    assert _selected_token(resolution) == NEWER


def test_job_posts_a_review_sealed_before_the_agent_failed(tmp_path: Path) -> None:
    """The verdict reaches the job that posts it, while the agent's job stays failed."""
    job = run_verification_job(
        tmp_path, seals_review=True, agent_prints="Connection lost.\n", agent_exit=1
    )

    assert json.loads(job.run.outputs["verdict"])["runToken"] == REVIEW_TOKEN
    assert job.posts_verdict
    assert job.run.result == "failure"


def test_agent_is_asked_for_no_run_token(tmp_path: Path) -> None:
    """The host finds the run itself, so its prompt asks for no token in the final text."""
    job = run_verification_job(tmp_path, seals_review=True, agent_prints="Done.\n")

    assert job.agent_prompt is not None
    assert "review run" in job.agent_prompt
    assert "token" not in job.agent_prompt.lower()
    assert job.run.result == "success", job.run.log
    assert job.posts_verdict


UNFIT_RUNS = [
    pytest.param(_review(NEWEST, sealed=False), id="unsealed"),
    pytest.param(_review(NEWEST, scope=OTHER_SCOPE), id="other-scope"),
    pytest.param(
        SavedRun(token=NEWEST, scope=PULL_REQUEST_SCOPE, verification_type="audit"),
        id="audit",
    ),
]


@pytest.mark.parametrize("unfit", UNFIT_RUNS)
def test_newer_unfit_run_is_passed_over_even_when_the_agent_names_it(
    unfit: SavedRun, tmp_path: Path
) -> None:
    """An unsealed run, one of another scope and an audit never stand in for the review."""
    resolution = _resolve(tmp_path, [_review(OLDER), unfit], f"{NEWEST}\n")

    assert _selected_token(resolution) == OLDER


@pytest.mark.parametrize("unfit", UNFIT_RUNS)
def test_fails_when_only_an_unfit_run_is_left(unfit: SavedRun, tmp_path: Path) -> None:
    """Without a sealed review of the scope, the step fails and emits no verdict."""
    resolution = _resolve(tmp_path, [unfit], f"{NEWEST}\n")

    assert resolution.process.returncode != 0
    assert "verdict" not in resolution.outputs
