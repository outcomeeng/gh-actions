"""Compliance evidence: runner dependency checks agree across all workflows.

All four reusable workflows declare a `Validate runner dependencies` step
verifying `gh` and `jq` are available on `PATH`. Extracted-shell execution proves
that all four copies pass when both tools are present, and exit non-zero naming
every missing tool on stderr when one or both are absent.
"""

from __future__ import annotations

import re

import pytest

from gh_actions_testing.harnesses.gh_stub import stage_command_stubs
from gh_actions_testing.harnesses.workflow_steps import (
    read_step_shell,
    run_step_shell,
    step_carriers,
)

STEP_NAME = "Validate runner dependencies"
WORKFLOWS = step_carriers(
    STEP_NAME,
    "claude-code-review.yml",
    "claude.yml",
    "outcomeeng-verification.yml",
    "outcomeeng.yml",
)


@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_exits_zero_when_gh_and_jq_are_present(workflow: str, tmp_path) -> None:
    """The step succeeds silently when both `gh` and `jq` are on PATH."""
    bin_dir = stage_command_stubs(tmp_path / "bin", ("gh", "jq"))
    step = read_step_shell(workflow, STEP_NAME)

    result = run_step_shell(step, {"PATH": str(bin_dir)})

    assert result.returncode == 0, f"{workflow}: unexpected failure\n{result.stderr}"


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
    named = re.findall(r"[\w-]+", result.stderr)
    assert missing in named, (
        f"{workflow}: stderr did not name missing dependency {missing!r}: {result.stderr!r}"
    )
    for cmd in present:
        assert cmd not in named, (
            f"{workflow}: stderr falsely named present dependency {cmd!r}: {result.stderr!r}"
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
    assert {"gh", "jq"} <= set(re.findall(r"[\w-]+", result.stderr)), (
        f"{workflow}: stderr did not name both missing commands: {result.stderr!r}"
    )
