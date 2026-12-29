"""Compliance evidence: `Validate trigger phrase` agrees across all workflows.

Three reusable workflows validate `TRIGGER_PHRASE` before evaluating trigger
events. Extracted-shell execution proves all three copies reject empty and
whitespace-only values with a `::error::` annotation and exit `1`, while
accepting any phrase containing non-whitespace with exit `0` and no `::error::`.
"""

from __future__ import annotations

import pytest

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


def _has_error_annotation(text: str) -> bool:
    return any(line.lstrip().startswith("::error::") for line in text.split("\n"))


@pytest.mark.parametrize(
    "trigger_phrase",
    ["", " ", "   ", "\t", "\t  \t", "\n", "\n  \t\n", " \r\n\t "],
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_rejects_empty_and_whitespace_only_trigger_phrases(
    workflow: str, trigger_phrase: str
) -> None:
    """Empty and whitespace-only trigger phrases exit `1` with `::error::`."""
    step = read_step_shell(workflow, STEP_NAME)

    result = run_step_shell(step, {"TRIGGER_PHRASE": trigger_phrase})

    assert result.returncode == 1, (
        f"{workflow}: accepted blank trigger_phrase {trigger_phrase!r}"
    )
    assert _has_error_annotation(result.stdout)


@pytest.mark.parametrize(
    "trigger_phrase",
    [
        "@claude",
        "@outcomeeng",
        "  @claude  ",
        "\t/review\n",
        "x",
        "multi\nline",
        "mention $USER `cmd`",
    ],
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_accepts_any_phrase_with_non_whitespace_character(
    workflow: str, trigger_phrase: str
) -> None:
    """Any trigger phrase with at least one non-whitespace character exits `0` without error."""
    step = read_step_shell(workflow, STEP_NAME)

    result = run_step_shell(step, {"TRIGGER_PHRASE": trigger_phrase})

    assert result.returncode == 0, (
        f"{workflow}: rejected valid trigger_phrase {trigger_phrase!r}\n{result.stderr}"
    )
    assert "::error::" not in result.stdout
    assert "::error::" not in result.stderr
