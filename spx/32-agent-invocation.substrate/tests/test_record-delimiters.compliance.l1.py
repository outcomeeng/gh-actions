"""Compliance evidence: two runs over the same input close a record differently.

A step that writes a value in several lines closes it with a line of its own. A
value that held that line would end the record and write another one, so two
runs over the same input must close the record with different delimiters.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from gh_actions_testing.generators.review_journals import APPROVED, HEAD_SHA
from gh_actions_testing.harnesses import additional_env, claude_args, plugin_derivation
from gh_actions_testing.harnesses.github_commands import (
    delimiters_of_two_runs,
)
from gh_actions_testing.harnesses.review_run import (
    resolve_changed_files,
    resolve_run,
    set_review_prompt,
)
from gh_actions_testing.harnesses.verification_model import resolve_model


@pytest.mark.parametrize("workflow", plugin_derivation.WORKFLOWS)
def test_plugin_and_marketplace_lists(workflow: str, tmp_path: Path) -> None:
    first, second = delimiters_of_two_runs(
        tmp_path,
        "github_output",
        lambda run_dir: plugin_derivation.derive_plugins(
            workflow, run_dir, None, extra_plugins="lint@acme"
        ),
    )

    assert first.keys() == second.keys() == {"plugins", "marketplaces"}
    assert not set(first.values()) & set(second.values())


@pytest.mark.parametrize("workflow", additional_env.WORKFLOWS)
def test_every_additional_variable(workflow: str, tmp_path: Path) -> None:
    first, second = delimiters_of_two_runs(
        tmp_path,
        "github_env",
        lambda run_dir: additional_env.apply_additional_env(
            workflow, '{"ONE": "value", "TWO": "value"}', run_dir
        ),
    )

    assert first.keys() == second.keys() == {"ONE", "TWO"}
    assert not set(first.values()) & set(second.values())


@pytest.mark.parametrize("workflow", claude_args.WORKFLOWS)
def test_composed_arguments(workflow: str, tmp_path: Path) -> None:
    first, second = delimiters_of_two_runs(
        tmp_path,
        "github_output",
        lambda run_dir: claude_args.compose_claude_args(
            workflow, run_dir, model="sonnet"
        ),
    )

    assert first.keys() == second.keys() == {"args"}
    assert first["args"] != second["args"]


def test_verification_model(tmp_path: Path) -> None:
    first, second = delimiters_of_two_runs(
        tmp_path,
        "github_output.txt",
        lambda run_dir: resolve_model(run_dir, agent="codex", model=""),
    )

    assert first.keys() == second.keys() == {"model"}
    assert first["model"] != second["model"]


def test_reviewed_head(tmp_path: Path) -> None:
    first, second = delimiters_of_two_runs(
        tmp_path,
        "github_output",
        lambda run_dir: resolve_run(run_dir, APPROVED | {"headCommit": HEAD_SHA}),
    )

    assert first.keys() == second.keys() == {"reviewed_head"}
    assert first["reviewed_head"] != second["reviewed_head"]


def test_changed_files_list(tmp_path: Path) -> None:
    first, second = delimiters_of_two_runs(
        tmp_path,
        "github_output",
        lambda run_dir: resolve_changed_files(run_dir, ["a.py", "b.py"]),
    )

    assert first.keys() == second.keys() == {"changed_files"}
    assert first["changed_files"] != second["changed_files"]


@pytest.mark.parametrize("custom_prompt", ["Review this PR.", ""], ids=["custom", "default"])
def test_review_prompt(custom_prompt: str, tmp_path: Path) -> None:
    first, second = delimiters_of_two_runs(
        tmp_path,
        "github_output",
        lambda run_dir: set_review_prompt(run_dir, custom_prompt=custom_prompt),
    )

    assert first.keys() == second.keys() == {"prompt"}
    assert first["prompt"] != second["prompt"]
