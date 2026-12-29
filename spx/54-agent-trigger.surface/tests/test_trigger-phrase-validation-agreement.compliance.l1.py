"""Compliance evidence: `Validate trigger phrase` agrees across all workflows.

Three reusable workflows validate `TRIGGER_PHRASE` before evaluating trigger
events. Extracted-shell execution proves all three copies reject an empty
phrase or one made only of the six ASCII whitespace characters (space, tab,
line feed, vertical tab, form feed, and carriage return) with a `::error::`
annotation and exit `1`, while accepting every phrase holding a character
that Unicode does not count as white space with exit `0` and no `::error::`
annotation.
"""

from __future__ import annotations

import re

import pytest

from gh_actions_testing.harnesses.github_commands import has_workflow_command
from gh_actions_testing.harnesses.workflow_steps import (
    read_step_shell,
    run_step_shell,
    step_carriers,
)

STEP_NAME = "Validate trigger phrase"
WORKFLOWS = step_carriers(
    STEP_NAME,
    "claude-code-review.yml",
    "claude.yml",
    "outcomeeng.yml",
)


@pytest.mark.parametrize(
    "trigger_phrase",
    [
        "",
        " ",
        "\t",
        "\n",
        "\v",
        "\f",
        "\r",
        "   ",
        "\t  \t",
        "\n  \t\n",
        " \r\n\t\v\f ",
        " \t" * 20,
    ],
    ids=[
        "empty",
        "space",
        "tab",
        "lf",
        "vt",
        "ff",
        "cr",
        "spaces",
        "tabs-and-spaces",
        "lf-and-tabs",
        "all-six-whitespace",
        "forty-spaces-and-tabs",
    ],
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_rejects_empty_and_whitespace_only_trigger_phrases(
    workflow: str, trigger_phrase: str
) -> None:
    """Empty and six-character ASCII whitespace-only trigger phrases exit `1` with `::error::`."""
    step = read_step_shell(workflow, STEP_NAME)

    result = run_step_shell(step, {"TRIGGER_PHRASE": trigger_phrase})

    assert result.returncode == 1, (
        f"{workflow}: accepted blank trigger_phrase {trigger_phrase!r}"
    )
    assert has_workflow_command(result.stdout, "error")


@pytest.mark.parametrize(
    "trigger_phrase",
    [
        "@claude",
        "@outcomeeng",
        "  @claude  ",
        "\t/review\n",
        "\n@claude",
        "x",
        "@",
        "/",
        "7",
        "*",
        "\\",
        "\U0001f680",
        "\u65e5\u672c\u8a9e",
        "\u200b",
        "multi\nline",
        "mention $USER `cmd`",
    ],
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_accepts_any_phrase_with_non_whitespace_character(
    workflow: str, trigger_phrase: str
) -> None:
    """Any trigger phrase with at least one non-whitespace character exits `0` without any error annotation."""
    step = read_step_shell(workflow, STEP_NAME)

    result = run_step_shell(step, {"TRIGGER_PHRASE": trigger_phrase})

    assert result.returncode == 0, (
        f"{workflow}: rejected valid trigger_phrase {trigger_phrase!r}\n{result.stderr}"
    )
    for stream in (result.stdout, result.stderr):
        assert not has_workflow_command(stream, "error")
        assert re.search(r"::error(?:\s+[^\n]*?)?::", stream) is None
