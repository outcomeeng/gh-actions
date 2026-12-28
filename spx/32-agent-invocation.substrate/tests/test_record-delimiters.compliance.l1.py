"""Compliance evidence: repeated runs over the same input draw distinct non-counter delimiters.

A step that writes a value in several lines closes it with a line of its own
drawn at random in that run. A value that held that line would end the record
and write another one, so repeated runs over the same input must emit pairwise
distinct delimiters that do not advance by a fixed step.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from gh_actions_testing.generators.review_journals import APPROVED, HEAD_SHA
from gh_actions_testing.harnesses import additional_env, claude_args, plugin_derivation
from gh_actions_testing.harnesses.github_commands import (
    delimiters_of_runs,
)
from gh_actions_testing.harnesses.review_run import resolve_run
from gh_actions_testing.harnesses.verification_model import resolve_model

RUN_COUNT = 5


def _assert_not_constant_or_counter(values: list[str]) -> None:
    assert len(set(values)) == len(values), f"repeated delimiters: {values}"
    numbers = [int(match.group()) for value in values if (match := re.search(r"\d+$", value))]
    if len(numbers) == len(values):
        diffs = {b - a for a, b in zip(numbers, numbers[1:])}
        assert len(diffs) > 1, f"constant-step counter delimiters: {values}"


@pytest.mark.parametrize("workflow", plugin_derivation.WORKFLOWS)
def test_plugin_and_marketplace_lists(workflow: str, tmp_path: Path) -> None:
    runs = delimiters_of_runs(
        tmp_path,
        "github_output",
        lambda run_dir: plugin_derivation.derive_plugins(
            workflow, run_dir, None, extra_plugins="lint@acme"
        ),
        count=RUN_COUNT,
    )

    for run in runs:
        assert run.keys() == {"plugins", "marketplaces"}
    _assert_not_constant_or_counter([run["plugins"] for run in runs])
    _assert_not_constant_or_counter([run["marketplaces"] for run in runs])


@pytest.mark.parametrize("workflow", additional_env.WORKFLOWS)
def test_every_additional_variable(workflow: str, tmp_path: Path) -> None:
    runs = delimiters_of_runs(
        tmp_path,
        "github_env",
        lambda run_dir: additional_env.apply_additional_env(
            workflow, '{"ONE": "value", "TWO": "value"}', run_dir
        ),
        count=RUN_COUNT,
    )

    for run in runs:
        assert run.keys() == {"ONE", "TWO"}
    _assert_not_constant_or_counter([run["ONE"] for run in runs])
    _assert_not_constant_or_counter([run["TWO"] for run in runs])


@pytest.mark.parametrize("workflow", claude_args.WORKFLOWS)
def test_composed_arguments(workflow: str, tmp_path: Path) -> None:
    runs = delimiters_of_runs(
        tmp_path,
        "github_output",
        lambda run_dir: claude_args.compose_claude_args(
            workflow, run_dir, model="sonnet"
        ),
        count=RUN_COUNT,
    )

    for run in runs:
        assert run.keys() == {"args"}
    _assert_not_constant_or_counter([run["args"] for run in runs])


def test_verification_model(tmp_path: Path) -> None:
    runs = delimiters_of_runs(
        tmp_path,
        "github_output.txt",
        lambda run_dir: resolve_model(run_dir, agent="codex", model=""),
        count=RUN_COUNT,
    )

    for run in runs:
        assert run.keys() == {"model"}
    _assert_not_constant_or_counter([run["model"] for run in runs])


def test_reviewed_head(tmp_path: Path) -> None:
    runs = delimiters_of_runs(
        tmp_path,
        "github_output",
        lambda run_dir: resolve_run(run_dir, APPROVED | {"headCommit": HEAD_SHA}),
        count=RUN_COUNT,
    )

    for run in runs:
        assert run.keys() == {"reviewed_head"}
    _assert_not_constant_or_counter([run["reviewed_head"] for run in runs])
