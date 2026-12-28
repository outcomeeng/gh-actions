"""Compliance evidence: only a bot the caller names is admitted beside collaborators.

The admission step runs after the permission check and decides alone. A pull
request passes when the permission check passed, or when a bot opened it from a
branch of the same repository and the caller's list holds exactly its login.
Everything else is refused, and the step itself never fails.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from gh_actions_testing.harnesses.near_values import near_values
from gh_actions_testing.harnesses.trusted_bot_admission import (
    Admission,
    PullRequest,
    admit,
)

RENOVATE = PullRequest(author="renovate[bot]", author_type="Bot")
ADMITTED = ["authorized=true"]
REFUSED = ["authorized=false"]


def _assert_decision(admission: Admission, expected: list[str]) -> None:
    assert admission.process.returncode == 0, admission.process.stderr
    assert admission.output_lines == expected


@pytest.mark.parametrize(
    "trusted_bots",
    [
        "renovate[bot]",
        "dependabot[bot] renovate[bot]",
        "dependabot[bot],renovate[bot]",
        "dependabot[bot], renovate[bot]",
        "\n  dependabot[bot]\n\trenovate[bot]\n",
        "dependabot[bot]\r\nrenovate[bot]\r\n",
        "renovate[bot]\r\ndependabot[bot]",
        "dependabot[bot],renovate[bot]\r",
        "dependabot[bot]\x0b\x0crenovate[bot]",
    ],
    ids=[
        "alone",
        "space",
        "comma",
        "comma-and-space",
        "lines-and-tab",
        "windows-lines",
        "windows-line-before-the-end",
        "carriage-return-at-the-end",
        "other-whitespace",
    ],
)
def test_named_bot_is_admitted(trusted_bots: str, tmp_path: Path) -> None:
    """The list takes whitespace and commas between its entries."""
    _assert_decision(admit(tmp_path, RENOVATE, trusted_bots=trusted_bots), ADMITTED)


@pytest.mark.parametrize(
    "trusted_bots",
    ["", "  ", ",", "dependabot[bot]"],
    ids=["empty", "blank", "comma-alone", "another-bot"],
)
def test_bot_the_caller_does_not_name_is_refused(
    trusted_bots: str, tmp_path: Path
) -> None:
    """The default list is empty, and no bot passes it."""
    _assert_decision(admit(tmp_path, RENOVATE, trusted_bots=trusted_bots), REFUSED)


@pytest.mark.parametrize(
    "entry",
    [
        "*",
        "renovate*",
        "renovate?bot?",
        "renovate",
        "[bot]",
        "my-renovate[bot]",
        "dependabot[bot];renovate[bot]",
        # Blanks separate the entries, so none can stand at the end of one.
        *near_values(
            "renovate[bot]",
            without=("blank-before", "blank-after", "line-feed-after"),
        ).values(),
    ],
)
def test_entry_that_only_resembles_the_login_is_refused(
    entry: str, tmp_path: Path
) -> None:
    """An entry is no glob, no prefix and no part of a login."""
    _assert_decision(admit(tmp_path, RENOVATE, trusted_bots=entry), REFUSED)


def test_brackets_of_an_entry_match_no_other_login(tmp_path: Path) -> None:
    """Read as a glob, `renovate[bot]` would match `renovateb`, also as a file name."""
    (tmp_path / "renovateb").touch()
    look_alike = PullRequest(author="renovateb", author_type="Bot")

    _assert_decision(admit(tmp_path, look_alike, trusted_bots="renovate[bot]"), REFUSED)


@pytest.mark.parametrize("login", near_values("renovate[bot]").values(), ids=repr)
def test_login_that_only_resembles_an_entry_is_refused(
    login: str, tmp_path: Path
) -> None:
    """The login is compared whole and in its own letter case."""
    look_alike = PullRequest(author=login, author_type="Bot")

    _assert_decision(admit(tmp_path, look_alike, trusted_bots="renovate[bot]"), REFUSED)


@pytest.mark.parametrize(
    "author_type", ["User", "Organization", "", *near_values("Bot").values()], ids=repr
)
def test_named_login_that_is_no_bot_is_refused(
    author_type: str, tmp_path: Path
) -> None:
    """The list admits no person, whoever the caller writes into it."""
    person = PullRequest(author="alice", author_type=author_type)

    _assert_decision(admit(tmp_path, person, trusted_bots="alice"), REFUSED)


@pytest.mark.parametrize(
    "head_repo",
    [
        "mallory/widget",
        "acme/widget-fork",
        "acme",
        "",
        *near_values("acme/widget").values(),
    ],
    ids=repr,
)
def test_named_bot_from_another_repository_is_refused(
    head_repo: str, tmp_path: Path
) -> None:
    """A named bot counts only on a branch of the base repository."""
    foreign = PullRequest(
        author="renovate[bot]", author_type="Bot", head_repo=head_repo
    )

    _assert_decision(admit(tmp_path, foreign, trusted_bots="renovate[bot]"), REFUSED)


def test_missing_author_is_refused(tmp_path: Path) -> None:
    """An event without an author names nobody the list could hold."""
    nobody = PullRequest(author="", author_type="Bot")

    _assert_decision(admit(tmp_path, nobody, trusted_bots="renovate[bot] ,"), REFUSED)


@pytest.mark.parametrize(
    "permission_authorized", ["false", "", "1", *near_values("true").values()], ids=repr
)
def test_only_the_word_true_carries_the_permission_over(
    permission_authorized: str, tmp_path: Path
) -> None:
    """A missing or odd answer of the permission check admits nobody."""
    person = PullRequest(author="alice", author_type="User")

    _assert_decision(
        admit(
            tmp_path,
            person,
            trusted_bots="",
            permission_authorized=permission_authorized,
        ),
        REFUSED,
    )


@pytest.mark.parametrize("trusted_bots", ["", "renovate[bot]"])
@pytest.mark.parametrize("head_repo", ["acme/widget", "alice/widget"])
def test_collaborator_stays_admitted(
    head_repo: str, trusted_bots: str, tmp_path: Path
) -> None:
    """The list takes nothing away from an author the permission check passed."""
    collaborator = PullRequest(author="alice", author_type="User", head_repo=head_repo)

    _assert_decision(
        admit(
            tmp_path,
            collaborator,
            trusted_bots=trusted_bots,
            permission_authorized="true",
        ),
        ADMITTED,
    )
