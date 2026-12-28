"""Compliance evidence: runner dependency checks agree across all workflows.

All four reusable workflows declare a `Validate runner dependencies` step
verifying `gh` and `jq` are available on `PATH`. Because each reusable ships as
a self-contained file, extracted-shell execution proves all four copies stay
byte-identical, pass when both tools are present, and exit non-zero naming
every missing tool on stderr when one or both are absent.
"""

from __future__ import annotations

import pytest

from gh_actions_testing.harnesses.gh_stub import stage_command_stubs
from gh_actions_testing.harnesses.workflow_steps import (
    drifted_copies,
    read_step_shell,
    run_step_shell,
    workflows_carrying_step,
)

STEP_NAME = "Validate runner dependencies"

EXPECTED_WORKFLOWS = [
    "claude-code-review.yml",
    "claude.yml",
    "outcomeeng-verification.yml",
    "outcomeeng.yml",
]

WORKFLOWS = workflows_carrying_step(STEP_NAME)


def test_step_is_carried_by_all_reusables() -> None:
    """Every reusable workflow carries the dependency validation step."""
    assert WORKFLOWS == EXPECTED_WORKFLOWS


def test_every_copy_of_the_step_is_identical() -> None:
    """All four copies of the dependency validation step are byte-identical."""
    drifted = drifted_copies(STEP_NAME, WORKFLOWS)

    assert not drifted, (
        f"the step's shell differs in {drifted} from {WORKFLOWS[0]}, so a change "
        "reached some workflows and not others"
    )


@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_exits_zero_when_gh_and_jq_are_present(workflow: str, tmp_path) -> None:
    """The step succeeds silently when both `gh` and `jq` are on PATH."""
    bin_dir = stage_command_stubs(tmp_path / "bin", ("gh", "jq"))
    step = read_step_shell(workflow, STEP_NAME)

    result = run_step_shell(step, {"PATH": str(bin_dir)})

    assert result.returncode == 0, f"{workflow}: unexpected failure\n{result.stderr}"
    assert result.stderr == ""


@pytest.mark.parametrize(
    ("present", "missing"),
    [
        (("jq",), "gh"),
        (("gh",), "jq"),
    ],
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_fails_naming_missing_dependency_when_one_is_absent(
    workflow: str, present: tuple[str, ...], missing: str, tmp_path
) -> None:
    """When either `gh` or `jq` is absent from PATH, exit non-zero naming it on stderr."""
    bin_dir = stage_command_stubs(tmp_path / "bin", present)
    step = read_step_shell(workflow, STEP_NAME)

    result = run_step_shell(step, {"PATH": str(bin_dir)})

    assert result.returncode != 0, f"{workflow}: accepted PATH missing {missing}"
    first_line = result.stderr.splitlines()[0] if result.stderr else ""
    assert missing in first_line, (
        f"{workflow}: stderr did not name missing dependency {missing!r}: {result.stderr!r}"
    )
    for present_cmd in present:
        assert present_cmd not in first_line, (
            f"{workflow}: stderr falsely flagged present dependency {present_cmd!r}: "
            f"{result.stderr!r}"
        )


@pytest.mark.parametrize(
    "present", [(), ("gh-old", "xgh", "g", "jq2", "gojq", "j")], ids=["none", "similar"]
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_fails_naming_both_dependencies_when_both_are_absent(
    workflow: str, present: tuple[str, ...], tmp_path
) -> None:
    """Without `gh` and `jq` the step names both; a similar name stands for neither."""
    bin_dir = stage_command_stubs(tmp_path / "bin", present)
    step = read_step_shell(workflow, STEP_NAME)

    result = run_step_shell(step, {"PATH": str(bin_dir)})

    assert result.returncode != 0, f"{workflow}: accepted empty PATH"
    first_line = result.stderr.splitlines()[0] if result.stderr else ""
    assert "gh" in first_line and "jq" in first_line, (
        f"{workflow}: stderr did not name both missing commands: {result.stderr!r}"
    )
