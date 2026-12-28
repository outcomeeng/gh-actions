"""Compliance evidence: only a bot the caller names is admitted beside collaborators.

The admission step runs after the permission check and decides alone. A pull
request passes when the permission check passed, or when a bot opened it from a
branch of the same repository and the caller's list holds exactly its login.
Everything else is refused, and the step itself never fails.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from gh_actions_testing.generators.near_values import near_values
from gh_actions_testing.harnesses.trusted_bot_admission import (
    PullRequest,
    admit,
)

RENOVATE = PullRequest(author="renovate[bot]", author_type="Bot")
ADMITTED = (0, ["authorized=true"])
REFUSED = (0, ["authorized=false"])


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
    assert admit(tmp_path, RENOVATE, trusted_bots=trusted_bots).decision == ADMITTED


@pytest.mark.parametrize(
    "trusted_bots",
    ["", "  ", ",", "dependabot[bot]"],
    ids=["empty", "blank", "comma-alone", "another-bot"],
)
def test_bot_the_caller_does_not_name_is_refused(
    trusted_bots: str, tmp_path: Path
) -> None:
    """The default list is empty, and no bot passes it."""
    assert admit(tmp_path, RENOVATE, trusted_bots=trusted_bots).decision == REFUSED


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
    assert admit(tmp_path, RENOVATE, trusted_bots=entry).decision == REFUSED


def test_brackets_of_an_entry_match_no_other_login(tmp_path: Path) -> None:
    """Read as a glob, `renovate[bot]` would match `renovateb`, also as a file name."""
    (tmp_path / "renovateb").touch()
    look_alike = PullRequest(author="renovateb", author_type="Bot")

    assert (
        admit(tmp_path, look_alike, trusted_bots="renovate[bot]")
    ).decision == REFUSED


@pytest.mark.parametrize("login", near_values("renovate[bot]").values(), ids=repr)
def test_login_that_only_resembles_an_entry_is_refused(
    login: str, tmp_path: Path
) -> None:
    """The login is compared whole and in its own letter case."""
    look_alike = PullRequest(author=login, author_type="Bot")

    assert (
        admit(tmp_path, look_alike, trusted_bots="renovate[bot]")
    ).decision == REFUSED


@pytest.mark.parametrize(
    "author_type", ["User", "Organization", "", *near_values("Bot").values()], ids=repr
)
def test_named_login_that_is_no_bot_is_refused(
    author_type: str, tmp_path: Path
) -> None:
    """The list admits no person, whoever the caller writes into it."""
    person = PullRequest(author="alice", author_type=author_type)

    assert admit(tmp_path, person, trusted_bots="alice").decision == REFUSED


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

    assert admit(tmp_path, foreign, trusted_bots="renovate[bot]").decision == REFUSED


def test_empty_repositories_do_not_count_as_the_same_repository(
    tmp_path: Path,
) -> None:
    """Two empty repository names do not admit a bot."""
    empty_repo_pr = PullRequest(author="renovate[bot]", author_type="Bot", head_repo="")

    assert (
        admit(
            tmp_path,
            empty_repo_pr,
            trusted_bots="renovate[bot]",
            base_repo="",
        ).decision
        == REFUSED
    )


def test_missing_author_is_refused(tmp_path: Path) -> None:
    """An event without an author names nobody the list could hold."""
    nobody = PullRequest(author="", author_type="Bot")

    assert admit(tmp_path, nobody, trusted_bots="renovate[bot] ,").decision == REFUSED


@pytest.mark.parametrize(
    "permission_authorized", ["false", "", "1", *near_values("true").values()], ids=repr
)
def test_only_the_word_true_carries_the_permission_over(
    permission_authorized: str, tmp_path: Path
) -> None:
    """A missing or odd answer of the permission check admits nobody."""
    person = PullRequest(author="alice", author_type="User")

    assert (
        admit(
            tmp_path,
            person,
            trusted_bots="",
            permission_authorized=permission_authorized,
        )
    ).decision == REFUSED


@pytest.mark.parametrize("trusted_bots", ["", "renovate[bot]"])
@pytest.mark.parametrize("head_repo", ["acme/widget", "alice/widget"])
def test_collaborator_stays_admitted(
    head_repo: str, trusted_bots: str, tmp_path: Path
) -> None:
    """The list takes nothing away from an author the permission check passed."""
    collaborator = PullRequest(author="alice", author_type="User", head_repo=head_repo)

    assert (
        admit(
            tmp_path,
            collaborator,
            trusted_bots=trusted_bots,
            permission_authorized="true",
        )
    ).decision == ADMITTED


@pytest.mark.parametrize("separator", list(", \t\n\r\v\f"), ids=repr)
@pytest.mark.parametrize("place", [0, 1, 2], ids=["first", "middle", "last"])
def test_every_separator_alone_parts_the_entries(
    place: int, separator: str, tmp_path: Path
) -> None:
    """The named bot is found at each place of a list of three."""
    entries = ["dependabot[bot]", "github-actions[bot]"]
    entries.insert(place, "renovate[bot]")

    admission = admit(tmp_path, RENOVATE, trusted_bots=separator.join(entries))

    assert admission.decision == ADMITTED


@pytest.mark.parametrize("sign", list(";|/\\+:&#'\"."), ids=repr)
def test_no_other_sign_parts_the_entries(sign: str, tmp_path: Path) -> None:
    """Two logins with another sign between them are one entry, and no login."""
    trusted_bots = f"dependabot[bot]{sign}renovate[bot]{sign}x"

    assert admit(tmp_path, RENOVATE, trusted_bots=trusted_bots).decision == REFUSED


@pytest.mark.parametrize("listed", [True, False], ids=["listed", "not-listed"])
@pytest.mark.parametrize("bot", [True, False], ids=["bot", "person"])
@pytest.mark.parametrize("same_repo", [True, False], ids=["same-repo", "fork"])
@pytest.mark.parametrize("permitted", ["true", "false"], ids=["permitted", "not"])
def test_every_combination_of_the_conditions(
    permitted: str, same_repo: bool, bot: bool, listed: bool, tmp_path: Path
) -> None:
    """The permission admits alone; without it all three other conditions must hold."""
    pull_request = PullRequest(
        author="renovate[bot]",
        author_type="Bot" if bot else "User",
        head_repo="acme/widget" if same_repo else "mallory/widget",
    )

    admission = admit(
        tmp_path,
        pull_request,
        trusted_bots="renovate[bot]" if listed else "dependabot[bot]",
        permission_authorized=permitted,
    )

    admitted = permitted == "true" or (same_repo and bot and listed)
    assert admission.decision == (ADMITTED if admitted else REFUSED)
