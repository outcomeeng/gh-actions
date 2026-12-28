"""Compliance evidence: the ref the host is called at decides where its tools come from.

A caller at the main branch of `outcomeeng/gh-actions` gets `spx` and the skill
of `outcomeeng/plugins` from their main branches. Every other caller keeps the
versions it passes. The step says in the job summary which values it replaced.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from gh_actions_testing.harnesses.github_commands import parse_github_file_commands
from gh_actions_testing.harnesses.tool_sources import (
    ToolSources,
    job_context,
    resolve_tool_sources,
)

HOST = "outcomeeng/gh-actions"
PLUGINS = "outcomeeng/plugins"
MAIN = "refs/heads/main"
SKILL_SHA = "a" * 40
SPX_SHA = "b" * 40


def _resolve(
    tmp_path: Path,
    *,
    host: str = HOST,
    called_at: str = MAIN,
    ref: str = SKILL_SHA,
    spx_commit: str = SPX_SHA,
    skill_repository: str = PLUGINS,
) -> ToolSources:
    return resolve_tool_sources(
        tmp_path,
        job_context(host, called_at),
        ref=ref,
        spx_commit=spx_commit,
        skill_repository=skill_repository,
    )


def _assert_outputs(
    sources: ToolSources, *, skill: tuple[str, str], spx: tuple[str, str]
) -> None:
    assert sources.process.returncode == 0, sources.process.stderr
    assert parse_github_file_commands(sources.output_text) == {
        "skill_ref": skill[0],
        "skill_from_main": skill[1],
        "spx_ref": spx[0],
        "spx_from_main": spx[1],
    }


@pytest.mark.parametrize("ref", [SKILL_SHA, "main", "v1.2.0", ""])
@pytest.mark.parametrize("spx_commit", [SPX_SHA, "main", ""])
def test_call_at_main_takes_both_tools_from_main(
    ref: str, spx_commit: str, tmp_path: Path
) -> None:
    """Whatever versions the caller passes, both tools come from main."""
    _assert_outputs(
        _resolve(tmp_path, ref=ref, spx_commit=spx_commit),
        skill=("main", "true"),
        spx=("main", "true"),
    )


@pytest.mark.parametrize("ref", [SKILL_SHA, "main", ""])
@pytest.mark.parametrize(
    "skill_repository",
    ["acme/plugins", "outcomeeng/plugins-src", "my-outcomeeng/plugins"],
)
def test_call_at_main_keeps_the_ref_of_another_skill_repository(
    skill_repository: str, ref: str, tmp_path: Path
) -> None:
    """Only `outcomeeng/plugins` is taken from main; `spx` is in any case."""
    _assert_outputs(
        _resolve(tmp_path, ref=ref, skill_repository=skill_repository),
        skill=(ref, "false"),
        spx=("main", "true"),
    )


@pytest.mark.parametrize(
    ("host", "called_at"),
    [
        (HOST, "c" * 40),
        (HOST, "refs/tags/v1.2.0"),
        (HOST, "refs/tags/main"),
        (HOST, "refs/pull/149/merge"),
        (HOST, "refs/heads/release"),
        (HOST, "refs/heads/main-next"),
        (HOST, "refs/heads/next-main"),
        (HOST, "refs/heads/next/main"),
        (HOST, "refs/heads/work@refs/heads/main"),
        (HOST, "refs/heads/Main"),
        (HOST, "refs/heads/MAIN"),
        ("acme/gh-actions", MAIN),
        ("outcomeeng/gh-actions-fork", MAIN),
        ("my-outcomeeng/gh-actions", MAIN),
    ],
    ids=[
        "commit",
        "tag",
        "tag-named-main",
        "pull-request-merge",
        "another-branch",
        "branch-begins-with-main",
        "branch-ends-with-main",
        "branch-path-ends-with-main",
        "branch-holds-the-ref-of-main",
        "branch-with-a-capital",
        "branch-in-capitals",
        "another-owner",
        "longer-repository-name",
        "longer-owner-name",
    ],
)
@pytest.mark.parametrize(
    ("ref", "spx_commit"),
    [(SKILL_SHA, SPX_SHA), ("main", "main"), ("", ""), ("v1.2.0", "v2")],
    ids=["commits", "main", "empty", "tags"],
)
def test_call_at_any_other_ref_keeps_what_the_caller_passes(
    host: str, called_at: str, ref: str, spx_commit: str, tmp_path: Path
) -> None:
    """Both inputs pass unchanged, and nothing is reported as replaced."""
    sources = _resolve(
        tmp_path, host=host, called_at=called_at, ref=ref, spx_commit=spx_commit
    )

    _assert_outputs(sources, skill=(ref, "false"), spx=(spx_commit, "false"))
    assert sources.summary_text == ""


@pytest.mark.parametrize(
    ("host", "skill_repository"),
    [
        ("OutcomeEng/GH-Actions", PLUGINS),
        (HOST, "OutcomeEng/Plugins"),
        ("OUTCOMEENG/GH-ACTIONS", "OUTCOMEENG/PLUGINS"),
    ],
)
def test_letter_case_of_a_repository_name_makes_no_difference(
    host: str, skill_repository: str, tmp_path: Path
) -> None:
    """GitHub resolves a repository name in any letter case, and so does the step."""
    _assert_outputs(
        _resolve(tmp_path, host=host, skill_repository=skill_repository),
        skill=("main", "true"),
        spx=("main", "true"),
    )


@pytest.mark.parametrize("called_at", [MAIN, "refs/heads/release"])
def test_value_with_lines_of_its_own_adds_no_output(
    called_at: str, tmp_path: Path
) -> None:
    """A caller's value is data: it cannot write another output of the step."""
    forged = "x\nskill_from_main=true\nspx_from_main=true"
    sources = _resolve(
        tmp_path,
        called_at=called_at,
        ref=forged,
        spx_commit=forged,
        skill_repository="acme/plugins",
    )

    at_main = called_at == MAIN
    _assert_outputs(
        sources,
        skill=(forged, "false"),
        spx=("main", "true") if at_main else (forged, "false"),
    )


@pytest.mark.parametrize(
    ("ref", "spx_commit", "skill_repository", "named"),
    [
        (SKILL_SHA, SPX_SHA, PLUGINS, [("ref", SKILL_SHA), ("spx_commit", SPX_SHA)]),
        ("v1.2.0", "main", PLUGINS, [("ref", "v1.2.0")]),
        ("main", SPX_SHA, PLUGINS, [("spx_commit", SPX_SHA)]),
        ("", SPX_SHA, PLUGINS, [("spx_commit", SPX_SHA)]),
        (SKILL_SHA, "", PLUGINS, [("ref", SKILL_SHA)]),
        (SKILL_SHA, SPX_SHA, "acme/plugins", [("spx_commit", SPX_SHA)]),
        ("main", "main", PLUGINS, []),
        ("", "", PLUGINS, []),
        (SKILL_SHA, "main", "acme/plugins", []),
    ],
    ids=[
        "both",
        "ref-alone",
        "spx-beside-main",
        "spx-beside-empty",
        "ref-beside-empty",
        "kept-ref-of-another-repository",
        "both-main",
        "both-empty",
        "nothing-replaced",
    ],
)
def test_summary_names_each_replaced_value(
    ref: str,
    spx_commit: str,
    skill_repository: str,
    named: list[tuple[str, str]],
    tmp_path: Path,
) -> None:
    """One line for each replaced value, with the input's name, and no other line."""
    sources = _resolve(
        tmp_path, ref=ref, spx_commit=spx_commit, skill_repository=skill_repository
    )

    assert sources.process.returncode == 0, sources.process.stderr
    lines = sources.summary_text.splitlines()
    assert len(lines) == len(named)
    for line, (name, value) in zip(lines, named, strict=True):
        assert f"`{name}`" in line
        assert value in line


@pytest.mark.parametrize(
    "value",
    [
        "one\ntwo",
        "one\r\n# two",
        "one`two",
        "`one` two",
        "one\u2028two",
        "one\\two",
        'one"two',
    ],
    ids=[
        "line-feed",
        "windows-line",
        "backtick",
        "backtick-pair",
        "unicode-line",
        "backslash",
        "quote",
    ],
)
def test_replaced_value_stays_on_its_one_line(value: str, tmp_path: Path) -> None:
    """A value cannot leave its line or close the code span it stands in."""
    plain = _resolve(tmp_path, ref="one-two", spx_commit="main")
    [plain_line] = plain.summary_text.splitlines()

    odd_dir = tmp_path / "odd"
    odd_dir.mkdir()
    odd = _resolve(odd_dir, ref=value, spx_commit="main")

    assert odd.process.returncode == 0, odd.process.stderr
    [odd_line] = odd.summary_text.splitlines()
    assert odd_line.count("`") == plain_line.count("`")
    assert "one" in odd_line
    assert "two" in odd_line


@pytest.mark.parametrize(
    "context",
    [
        "",
        "null",
        "{}",
        '{"status": "success"}',
        '{"workflow_ref": null}',
        '{"workflow_ref": ""}',
        '{"workflow_ref": "outcomeeng/gh-actions/.github/workflows/host.yml"}',
        '{"workflow_ref": "outcomeeng/gh-actions/.github/workflows/host.yml@"}',
    ],
    ids=[
        "no-context",
        "null-context",
        "empty-context",
        "field-missing",
        "field-null",
        "field-empty",
        "no-ref-part",
        "empty-ref-part",
    ],
)
def test_context_without_a_ref_fails_and_writes_no_output(
    context: str, tmp_path: Path
) -> None:
    """Without the ref nobody knows the caller's lane, so no version is chosen."""
    sources = resolve_tool_sources(
        tmp_path,
        context,
        ref=SKILL_SHA,
        spx_commit=SPX_SHA,
        skill_repository=PLUGINS,
    )

    assert sources.process.returncode != 0
    assert "::error::" in sources.process.stdout
    assert sources.output_text == ""
