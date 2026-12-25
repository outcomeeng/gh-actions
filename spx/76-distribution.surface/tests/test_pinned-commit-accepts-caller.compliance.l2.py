"""Compliance evidence: the commit a caller pins accepts what the caller passes."""

from __future__ import annotations

from pathlib import Path

import pytest

from gh_actions.caller_workflows import (
    check_default_workspace,
    check_pinned_commits,
    load_manifest,
    main,
)
from gh_actions_testing.generators.caller_manifests import ALTERNATE_VALID_SHA
from gh_actions_testing.generators.pinned_callers import (
    BARE_REUSABLE_WORKFLOWS,
    DECLARED_INPUT,
    DECLARED_SECRET,
    JOB_FORMS,
    OTHER_WORKFLOWS,
    PLAIN_FORM,
    REUSABLE_WORKFLOW,
    SNIPPET_FORMS,
    UNREADABLE_SNIPPETS,
    fill,
    job,
    snippet,
)
from gh_actions_testing.harnesses.caller_workspace import (
    EXAMPLE_REL_PATH,
    README_REL_PATH,
    CallerRepository,
)

EVERY_CALLER = [EXAMPLE_REL_PATH, README_REL_PATH, README_REL_PATH]


def drifts(repository: CallerRepository) -> list[tuple[Path, str]]:
    root = repository.root
    return [
        (drift.path, drift.message)
        for drift in check_pinned_commits(root, load_manifest(root))
    ]


def check_exit_code(repository: CallerRepository) -> int:
    return main(["--check", "--repo-root", str(repository.root)])


def assert_names_judged(repository: CallerRepository, path: Path, form: str) -> None:
    """The form passes with declared names, and each undeclared one is reported."""
    sha = repository.commit_reusable(REUSABLE_WORKFLOW)
    # HEAD and the working tree declare the later names; only the pin counts.
    repository.commit_reusable(
        REUSABLE_WORKFLOW.replace(DECLARED_INPUT, "later_input").replace(
            DECLARED_SECRET, "LATER_SECRET"
        )
    )
    declared = fill(form, input_name=DECLARED_INPUT, secret_name=DECLARED_SECRET)
    undeclared = fill(form, input_name="later_input", secret_name="LATER_SECRET")
    caller = "template" if path == EXAMPLE_REL_PATH else "readme"

    repository.pin_callers(sha, **{caller: declared})
    assert drifts(repository) == []

    repository.pin_callers(sha, **{caller: undeclared})
    [(input_path, for_input), (secret_path, for_secret)] = drifts(repository)
    assert input_path == secret_path == path
    assert "input later_input" in for_input
    assert "secret LATER_SECRET" in for_secret
    assert sha in for_input
    assert sha in for_secret


@pytest.mark.parametrize("form", JOB_FORMS)
def test_a_template_is_judged_in_every_form(
    repository: CallerRepository, form: str
) -> None:
    assert_names_judged(repository, EXAMPLE_REL_PATH, JOB_FORMS[form])


@pytest.mark.parametrize("form", JOB_FORMS)
def test_a_readme_snippet_is_judged_in_every_form(
    repository: CallerRepository, form: str
) -> None:
    text = snippet("backticks", JOB_FORMS[form])
    assert_names_judged(repository, README_REL_PATH, f"Copy this:\n\n{text}\nDone.\n")


@pytest.mark.parametrize("form", SNIPPET_FORMS)
def test_a_readme_snippet_is_judged_in_every_fence(
    repository: CallerRepository, form: str
) -> None:
    before = snippet("backticks", job())
    text = f"{before}\nOr this:\n\n{snippet(form, PLAIN_FORM)}"
    assert_names_judged(repository, README_REL_PATH, text)


@pytest.fixture
def repository(tmp_path: Path) -> CallerRepository:
    return CallerRepository(tmp_path)


@pytest.mark.parametrize("line_end", ["\r\n", "\n"], ids=["windows", "unix"])
def test_line_ends_do_not_hide_a_call(
    repository: CallerRepository, line_end: str
) -> None:
    text = snippet("backticks", PLAIN_FORM).replace("\n", line_end)
    assert_names_judged(repository, README_REL_PATH, text)


@pytest.mark.parametrize("form", UNREADABLE_SNIPPETS)
def test_a_call_the_check_cannot_read_is_reported(
    repository: CallerRepository, form: str
) -> None:
    sha = repository.commit_reusable(REUSABLE_WORKFLOW)
    readable = snippet("backticks", job())
    repository.pin_callers(sha, readme=f"{readable}\n{UNREADABLE_SNIPPETS[form]}")

    [(path, message)] = drifts(repository)

    assert path == README_REL_PATH
    assert sha in message


def test_a_template_that_is_no_yaml_is_reported(repository: CallerRepository) -> None:
    sha = repository.commit_reusable(REUSABLE_WORKFLOW)
    repository.pin_callers(sha, template=f"{job()}  broken: [\n")

    assert [path for path, _ in drifts(repository)] == [EXAMPLE_REL_PATH]


def test_a_commented_out_call_is_no_call(repository: CallerRepository) -> None:
    without = repository.commit()
    sha = repository.commit_reusable(REUSABLE_WORKFLOW)
    old = f"    # uses: <old> # main\n    #uses: <old>\n{'':4}name: x # uses: <old>\n"
    old = old.replace(
        "<old>", f"outcomeeng/gh-actions/.github/workflows/old.yml@{without}"
    )
    repository.pin_callers(
        sha, template=f"{job()}{old}", readme=snippet("backticks", f"{job()}{old}")
    )

    assert drifts(repository) == []


@pytest.mark.parametrize(
    "reference",
    [
        "someone/else/.github/workflows/example.yml@<sha>",
        "outcomeeng/gh-actions/.github/workflows/example.yml@main",
        "./.github/workflows/example.yml",
    ],
    ids=["another-repository", "beta-lane", "same-repository"],
)
def test_a_reference_that_is_no_release_pin_is_left_alone(
    repository: CallerRepository, reference: str
) -> None:
    sha = repository.commit_reusable(REUSABLE_WORKFLOW)
    other = job(inputs=("unknown",)).replace(
        "<pin>", reference.replace("<sha>", ALTERNATE_VALID_SHA)
    )
    repository.pin_callers(sha, template=other, readme=snippet("backticks", other))

    assert drifts(repository) == []


def test_the_repository_name_is_read_in_any_case(repository: CallerRepository) -> None:
    repository.commit_reusable(REUSABLE_WORKFLOW)
    shouted = job().replace(
        "<pin>",
        f"OutcomeEng/GH-Actions/.github/workflows/example.yml@{ALTERNATE_VALID_SHA}",
    )
    repository.pin_callers(ALTERNATE_VALID_SHA, readme=snippet("backticks", shouted))

    assert [path for path, _ in drifts(repository)] == [
        EXAMPLE_REL_PATH,
        README_REL_PATH,
    ]


def test_inherited_secrets_name_no_secret(repository: CallerRepository) -> None:
    sha = repository.commit_reusable(REUSABLE_WORKFLOW)
    inherits = f"{job()}    secrets: inherit\n"
    repository.pin_callers(
        sha, template=inherits, readme=snippet("backticks", inherits)
    )

    assert drifts(repository) == []


def test_each_kind_of_name_is_judged_by_its_own_declarations(
    repository: CallerRepository,
) -> None:
    sha = repository.commit_reusable(REUSABLE_WORKFLOW)
    swapped = job(inputs=(DECLARED_SECRET,), secrets=(DECLARED_INPUT,))
    repository.pin_callers(sha, template=swapped)

    [(_, for_input), (_, for_secret)] = drifts(repository)

    assert f"input {DECLARED_SECRET}" in for_input
    assert f"secret {DECLARED_INPUT}" in for_secret


def test_every_undeclared_name_of_a_caller_is_reported(
    repository: CallerRepository,
) -> None:
    sha = repository.commit_reusable(REUSABLE_WORKFLOW)
    names = ("first", "second")
    repository.pin_callers(sha, template=job(inputs=names, secrets=names))

    messages = [message for _, message in drifts(repository)]

    assert len(messages) == 4
    for kind in ("input", "secret"):
        for name in names:
            assert sum(f"{kind} {name}" in message for message in messages) == 1


@pytest.mark.parametrize("form", BARE_REUSABLE_WORKFLOWS)
def test_a_reusable_workflow_that_declares_no_name_accepts_none(
    repository: CallerRepository, form: str
) -> None:
    sha = repository.commit_reusable(BARE_REUSABLE_WORKFLOWS[form])
    repository.pin_callers(
        sha,
        template=job(),
        readme=snippet("backticks", job(inputs=(DECLARED_INPUT,))),
    )

    [(path, message)] = drifts(repository)

    assert path == README_REL_PATH
    assert f"input {DECLARED_INPUT}" in message


@pytest.mark.parametrize("held", [None, *OTHER_WORKFLOWS])
def test_a_commit_without_the_reusable_workflow_is_reported_for_each_caller(
    repository: CallerRepository, held: str | None
) -> None:
    sha = (
        repository.commit()
        if held is None
        else repository.commit_reusable(OTHER_WORKFLOWS[held])
    )
    good = repository.commit_reusable(REUSABLE_WORKFLOW)
    # The manifest's own commit is good; the commit each caller names counts.
    repository.pin_callers(sha, manifest_sha=good)

    found = drifts(repository)

    assert [path for path, _ in found] == EVERY_CALLER
    assert all(sha in message for _, message in found)


def test_a_workflow_the_manifest_does_not_name_is_checked_too(
    repository: CallerRepository,
) -> None:
    sha = repository.commit_reusable(REUSABLE_WORKFLOW)
    renamed = job().replace(
        "<pin>", f"outcomeeng/gh-actions/.github/workflows/old-name.yml@{sha}"
    )
    repository.pin_callers(sha, readme=snippet("backticks", renamed))

    [(path, message)] = drifts(repository)

    assert path == README_REL_PATH
    assert "old-name.yml" in message


@pytest.mark.parametrize("exists", [True, False], ids=["unmerged", "unknown"])
def test_a_commit_outside_the_history_is_reported_for_each_caller(
    repository: CallerRepository, exists: bool
) -> None:
    repository.commit_reusable(REUSABLE_WORKFLOW)
    sha = repository.commit_outside_history() if exists else ALTERNATE_VALID_SHA
    repository.pin_callers(sha)

    found = drifts(repository)

    assert [path for path, _ in found] == EVERY_CALLER
    assert all(sha in message for _, message in found)


def test_each_of_several_bare_references_is_checked(
    repository: CallerRepository,
) -> None:
    """A README snippet may list references alone, under one repeated key."""
    sha = repository.commit_reusable(REUSABLE_WORKFLOW)
    listed = (
        "# Correct\nuses: <pin> # main\nuses: <pin> # main\n\n# Wrong\nuses: x/y@v1\n"
    )
    repository.pin_callers(sha, readme=snippet("backticks", listed))
    assert drifts(repository) == []

    repository.pin_callers(
        ALTERNATE_VALID_SHA, readme=snippet("backticks", listed), template=job()
    )
    assert [path for path, _ in drifts(repository)] == EVERY_CALLER


def test_a_missing_template_leaves_the_readme_checked(
    repository: CallerRepository,
) -> None:
    sha = repository.commit()
    repository.pin_callers(sha)
    repository.remove_template()

    assert [path for path, _ in drifts(repository)] == [README_REL_PATH] * 2


def test_the_command_fails_on_a_pin_that_does_not_accept_its_caller(
    repository: CallerRepository,
) -> None:
    without = repository.commit()
    sha = repository.commit_reusable(REUSABLE_WORKFLOW)

    repository.pin_callers(sha)
    assert check_exit_code(repository) == 0

    repository.pin_callers(without)
    assert check_exit_code(repository) == 1


def test_the_default_check_covers_the_pinned_commits(
    repository: CallerRepository, monkeypatch: pytest.MonkeyPatch
) -> None:
    without = repository.commit()
    sha = repository.commit_reusable(REUSABLE_WORKFLOW)
    monkeypatch.chdir(repository.root)

    repository.pin_callers(sha)
    assert check_default_workspace() == []

    repository.pin_callers(without)
    assert [drift.path for drift in check_default_workspace()] == EVERY_CALLER
