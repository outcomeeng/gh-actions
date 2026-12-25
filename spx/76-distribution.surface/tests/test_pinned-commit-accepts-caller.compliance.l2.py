"""Compliance evidence: the commit a caller pins accepts what the caller passes."""

from __future__ import annotations

from pathlib import Path

import pytest

from gh_actions.caller_workflows import check_pinned_commits, load_manifest, main
from gh_actions_testing.generators.caller_manifests import ALTERNATE_VALID_SHA
from gh_actions_testing.harnesses.caller_workspace import (
    EXAMPLE_REL_PATH,
    README_REL_PATH,
    CallerRepository,
)

REUSABLE = """\
on:
  workflow_call:
    inputs:
      timeout_minutes:
        type: string
        default: "30"
      model:
        type: string
    secrets:
      TOKEN:
        required: true
jobs:
  invoke:
    steps:
      - timeout-minutes: ${{ fromJSON(inputs.timeout_minutes || '30') }}
"""
ORDINARY_WORKFLOW = "on:\n  push:\njobs: {}\n"

TEMPLATE_INPUT = "      {name}: value\n"
README_INPUT = "    with:\n      # A comment.\n\n      {name}: value\n"
SECRET = "    secrets:\n      {name}: value\n"
INHERITED_SECRETS = "    secrets: inherit\n"


def drifts(repository: CallerRepository) -> list[tuple[Path, str]]:
    root = repository.root
    return [
        (drift.path, drift.message)
        for drift in check_pinned_commits(root, load_manifest(root))
    ]


def check_exit_code(repository: CallerRepository) -> int:
    return main(["--check", "--repo-root", str(repository.root)])


@pytest.fixture
def repository(tmp_path: Path) -> CallerRepository:
    return CallerRepository(tmp_path)


def test_a_commit_that_declares_all_names_is_accepted(
    repository: CallerRepository,
) -> None:
    sha = repository.commit_reusable(REUSABLE)
    repository.pin_callers(
        sha,
        template=TEMPLATE_INPUT.format(name="model") + SECRET.format(name="TOKEN"),
        readme=SECRET.format(name="TOKEN") + README_INPUT.format(name="model"),
    )

    assert drifts(repository) == []
    assert check_exit_code(repository) == 0


def test_inherited_secrets_name_no_secret(repository: CallerRepository) -> None:
    sha = repository.commit_reusable(REUSABLE)
    repository.pin_callers(sha, template=INHERITED_SECRETS, readme=INHERITED_SECRETS)

    assert drifts(repository) == []


@pytest.mark.parametrize(
    ("template", "readme", "path"),
    [
        (TEMPLATE_INPUT, "", EXAMPLE_REL_PATH),
        (SECRET, "", EXAMPLE_REL_PATH),
        ("", README_INPUT, README_REL_PATH),
        ("", SECRET, README_REL_PATH),
    ],
    ids=["template-input", "template-secret", "readme-input", "readme-secret"],
)
def test_a_name_the_pinned_commit_does_not_declare_is_reported(
    repository: CallerRepository, template: str, readme: str, path: Path
) -> None:
    sha = repository.commit_reusable(REUSABLE)
    # The working tree declares the name; only the pinned commit counts.
    repository.commit_reusable(
        REUSABLE.replace("model:", "added_later:").replace("TOKEN:", "added_later:")
    )
    repository.pin_callers(
        sha,
        template=template.format(name="added_later"),
        readme=readme.format(name="added_later"),
    )

    [(reported_path, message)] = drifts(repository)

    assert reported_path == path
    assert "added_later" in message
    assert sha in message
    assert check_exit_code(repository) == 1


@pytest.mark.parametrize("held", [None, ORDINARY_WORKFLOW], ids=["absent", "ordinary"])
def test_a_commit_without_the_reusable_workflow_is_reported_for_each_caller(
    repository: CallerRepository, held: str | None
) -> None:
    sha = repository.commit() if held is None else repository.commit_reusable(held)
    repository.commit_reusable(REUSABLE)
    repository.pin_callers(sha)

    found = drifts(repository)

    assert [path for path, _ in found] == [EXAMPLE_REL_PATH, README_REL_PATH]
    assert all(sha in message for _, message in found)
    assert check_exit_code(repository) == 1


def test_a_commit_outside_the_history_is_reported_for_each_caller(
    repository: CallerRepository,
) -> None:
    repository.commit_reusable(REUSABLE)
    unmerged = repository.commit_outside_history()

    for sha in (unmerged, ALTERNATE_VALID_SHA):
        repository.pin_callers(sha)
        found = drifts(repository)

        assert [path for path, _ in found] == [EXAMPLE_REL_PATH, README_REL_PATH]
        assert all(sha in message for _, message in found)
        assert check_exit_code(repository) == 1
