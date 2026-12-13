"""Compliance evidence: `Validate trigger phrase` agrees across all workflows.

Three reusable workflows validate `TRIGGER_PHRASE` before evaluating trigger
events. Extracted-shell comparison and execution prove all three copies enforce
identical validation logic (differing only in comments and suggested repository
variable or default wording), rejecting empty and whitespace-only values with
`::error::` and exit `1`, while accepting any phrase containing non-whitespace.
"""

from __future__ import annotations

import re

import pytest

from gh_actions_testing.harnesses.workflow_steps import (
    read_step_shell,
    run_step_shell,
    workflows_carrying_step,
)

STEP_NAME = "Validate trigger phrase"
WORKFLOWS = workflows_carrying_step(STEP_NAME)


def _normalize_trigger_validation_shell(body: str) -> str:
    """Strip comment lines and surface-specific variable/default wording."""
    code_lines = [
        line
        for line in body.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    normalized = "\n".join(code_lines)
    normalized = re.sub(
        r"OUTCOMEENG_(?:CLAUDE_REVIEW_|CLAUDE_)?TRIGGER_PHRASE",
        "OUTCOMEENG_<SURFACE>_TRIGGER_PHRASE",
        normalized,
    )
    return re.sub(r"'@(?:claude|outcomeeng)'", "'@<default>'", normalized)


def test_step_is_carried_by_expected_workflows() -> None:
    """All three trigger-accepting reusables carry `Validate trigger phrase`."""
    assert WORKFLOWS == ["claude-code-review.yml", "claude.yml", "outcomeeng.yml"]


def test_all_copies_enforce_identical_validation_logic() -> None:
    """All three copies differ only in comments and suggested variable/default wording."""
    normalized_bodies = {
        workflow: _normalize_trigger_validation_shell(
            read_step_shell(workflow, STEP_NAME).body
        )
        for workflow in WORKFLOWS
    }
    reference = normalized_bodies[WORKFLOWS[0]]
    mismatched = [
        workflow
        for workflow, body in normalized_bodies.items()
        if body != reference
    ]

    assert not mismatched, (
        f"trigger validation logic diverged in {mismatched} from {WORKFLOWS[0]}"
    )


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
    assert "::error::" in result.stdout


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
