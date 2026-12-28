"""Compliance evidence: `spx` is built from its main branch or from a full commit SHA.

The step that chose the source says whether it took main. A caller's own
`main` therefore stays refused, although both read the same.
"""

from __future__ import annotations

import pytest

from gh_actions_testing.harnesses.tool_sources import validate_spx_commit

FULL_SHA = "0123456789abcdef0123456789abcdef01234567"


@pytest.mark.parametrize(
    ("spx_ref", "spx_from_main"),
    [("main", "true"), (FULL_SHA, "false"), (FULL_SHA.upper(), "false")],
    ids=["main-chosen", "commit-passed", "commit-in-capitals"],
)
def test_chosen_main_and_full_sha_pass(spx_ref: str, spx_from_main: str) -> None:
    """Main counts when the host chose it, and a full SHA when the caller passed it."""
    process = validate_spx_commit(spx_ref=spx_ref, spx_from_main=spx_from_main)

    assert process.returncode == 0, process.stdout


@pytest.mark.parametrize(
    ("spx_ref", "spx_from_main"),
    [
        ("main", "false"),
        ("refs/heads/main", "false"),
        ("v1.0.0", "false"),
        ("", "false"),
        (FULL_SHA[:-1], "false"),
        (FULL_SHA + "0", "false"),
        ("g" + FULL_SHA[1:], "false"),
        (FULL_SHA + "\n" + FULL_SHA, "false"),
        (FULL_SHA, "true"),
        ("", "true"),
        ("main-next", "true"),
        ("Main", "true"),
        ("main", ""),
        (FULL_SHA, ""),
    ],
    ids=[
        "main-passed",
        "main-passed-in-full",
        "tag",
        "empty",
        "39-characters",
        "41-characters",
        "not-hexadecimal",
        "two-lines",
        "commit-called-main",
        "empty-called-main",
        "another-branch-called-main",
        "main-with-a-capital",
        "main-of-unknown-source",
        "commit-of-unknown-source",
    ],
)
def test_every_other_ref_fails_with_an_error(spx_ref: str, spx_from_main: str) -> None:
    """Nothing else is built, a caller's own `main` included."""
    process = validate_spx_commit(spx_ref=spx_ref, spx_from_main=spx_from_main)

    assert process.returncode != 0
    assert "::error::" in process.stdout
