"""Compliance evidence: a draft and a check that is not green start no agent.

The step runs first in the agent's job, so its exit code decides whether any
later step of that job, the agent included, runs at all.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from gh_actions_testing.harnesses.agent_conditions import CheckRun, Outcome, judge

CHECK = "Lint and test"
MINUTE = 60


def _assert_refused(outcome: Outcome, *named: str) -> None:
    assert outcome.returncode != 0
    [error] = outcome.errors
    for part in (*named, "no verdict"):
        assert part in error


def test_a_draft_starts_no_agent_and_reads_no_check(tmp_path: Path) -> None:
    outcome = judge(
        tmp_path, draft=True, required_check=CHECK, runs=[CheckRun(name=CHECK)]
    )

    _assert_refused(outcome, "draft")
    assert outcome.requests == 0


def test_a_ready_pull_request_goes_on_to_the_required_check(tmp_path: Path) -> None:
    outcome = judge(
        tmp_path,
        required_check=CHECK,
        runs=[CheckRun(name=CHECK, conclusion="failure")],
    )

    _assert_refused(outcome, CHECK, "failure")
    assert outcome.requests == 1


@pytest.mark.parametrize("unnamed", ["", " \n"], ids=["empty", "blank"])
def test_no_named_check_starts_the_agent(tmp_path: Path, unnamed: str) -> None:
    outcome = judge(tmp_path, required_check=unnamed)

    assert outcome.returncode == 0, outcome.stdout
    assert outcome.errors == []
    assert outcome.requests == 0


@pytest.mark.parametrize("name", [CHECK, "ci / test (3.11, a&b=c) 100%", "@file"])
def test_a_green_check_starts_the_agent_at_once(tmp_path: Path, name: str) -> None:
    outcome = judge(
        tmp_path,
        required_check=name,
        runs=[
            CheckRun(name=name),
            CheckRun(name=name),
            CheckRun(name="Another check", conclusion="failure"),
            CheckRun(name=name, conclusion="failure", superseded=True),
            CheckRun(name=name, conclusion="failure", sha="f" * 40),
        ],
    )

    assert outcome.returncode == 0, outcome.stdout + outcome.stderr
    assert outcome.errors == []
    assert outcome.slept == 0


@pytest.mark.parametrize(
    "conclusion",
    [
        "failure",
        "cancelled",
        "timed_out",
        "action_required",
        "stale",
        "startup_failure",
        "skipped",
        "neutral",
        None,
    ],
)
def test_any_other_conclusion_starts_no_agent(
    tmp_path: Path, conclusion: str | None
) -> None:
    outcome = judge(
        tmp_path,
        required_check=CHECK,
        runs=[CheckRun(name=CHECK, conclusion=conclusion)],
    )

    _assert_refused(outcome, CHECK, conclusion or "null")
    assert outcome.slept == 0


@pytest.mark.parametrize("others", ["completed", "in_progress"])
def test_one_red_run_among_several_ends_the_wait_at_once(
    tmp_path: Path, others: str
) -> None:
    conclusion = "success" if others == "completed" else None
    other = CheckRun(name=CHECK, status=others, conclusion=conclusion)
    outcome = judge(
        tmp_path,
        required_check=CHECK,
        runs=[other, CheckRun(name=CHECK, conclusion="failure"), other],
    )

    _assert_refused(outcome, CHECK, "failure")
    assert outcome.slept == 0


@pytest.mark.parametrize("status", ["queued", "in_progress", "waiting", "pending"])
def test_the_host_waits_until_the_check_is_green(tmp_path: Path, status: str) -> None:
    """The check has no run for five minutes, then runs for five more."""
    outcome = judge(
        tmp_path,
        required_check=CHECK,
        runs=[
            CheckRun(
                name=CHECK,
                status=status,
                conclusion=None,
                since=5 * MINUTE,
                until=10 * MINUTE,
            ),
            CheckRun(name=CHECK, since=10 * MINUTE),
        ],
    )

    assert outcome.returncode == 0, outcome.stdout + outcome.stderr
    assert 10 * MINUTE <= outcome.slept < 11 * MINUTE


def test_a_green_run_beside_a_running_one_is_not_enough(tmp_path: Path) -> None:
    outcome = judge(
        tmp_path,
        required_check=CHECK,
        runs=[
            CheckRun(name=CHECK),
            CheckRun(
                name=CHECK, status="in_progress", conclusion=None, until=5 * MINUTE
            ),
            CheckRun(name=CHECK, conclusion="failure", since=5 * MINUTE),
        ],
    )

    _assert_refused(outcome, CHECK, "failure")
    assert outcome.slept >= 5 * MINUTE


@pytest.mark.parametrize(
    ("runs", "state"),
    [
        ([], "no run"),
        ([CheckRun(name=CHECK, status="queued", conclusion=None)], "queued"),
    ],
    ids=["missing", "unfinished"],
)
@pytest.mark.parametrize("limit", ["0", "1", "08"])
def test_the_wait_ends_red_at_the_time_limit(
    tmp_path: Path, runs: list[CheckRun], state: str, limit: str
) -> None:
    outcome = judge(tmp_path, required_check=CHECK, runs=runs, timeout_minutes=limit)

    _assert_refused(outcome, CHECK, state)
    assert outcome.slept == int(limit) * MINUTE


def test_an_unreadable_answer_is_asked_again(tmp_path: Path) -> None:
    outcome = judge(
        tmp_path,
        required_check=CHECK,
        runs=[CheckRun(name=CHECK)],
        outage_seconds=MINUTE,
    )

    assert outcome.returncode == 0, outcome.stdout
    assert outcome.slept >= MINUTE


def test_a_lasting_outage_starts_no_agent(tmp_path: Path) -> None:
    outcome = judge(
        tmp_path,
        required_check=CHECK,
        runs=[CheckRun(name=CHECK)],
        timeout_minutes="3",
        outage_seconds=60 * MINUTE,
    )

    _assert_refused(outcome, CHECK, "could not be read")
    assert outcome.slept == 3 * MINUTE


@pytest.mark.parametrize("limit", ["", "-1", "1.5", "1000", "soon", "a[$(id)]"])
def test_a_limit_that_is_no_number_of_minutes_starts_no_agent(
    tmp_path: Path, limit: str
) -> None:
    outcome = judge(
        tmp_path,
        required_check=CHECK,
        runs=[CheckRun(name=CHECK)],
        timeout_minutes=limit,
    )

    _assert_refused(outcome, CHECK, "required_check_timeout_minutes")
    assert outcome.requests == 0


@pytest.mark.parametrize(
    ("runs", "limit"),
    [
        ([], "0"),
        ([CheckRun(name="50%\r\n::warning::x", conclusion="failure")], "30"),
        ([], "soon"),
    ],
    ids=["late", "red", "bad-limit"],
)
def test_the_name_of_the_check_reaches_each_error_escaped(
    tmp_path: Path, runs: list[CheckRun], limit: str
) -> None:
    outcome = judge(
        tmp_path,
        required_check="50%\r\n::warning::x",
        runs=runs,
        timeout_minutes=limit,
    )

    _assert_refused(outcome, "50%25%0D%0A::warning::x")
    assert not any(
        line.startswith("::warning::") for line in outcome.stdout.splitlines()
    )
