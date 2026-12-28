"""Compliance evidence: verification host resolves explicit per-agent model defaults and caller overrides."""

from __future__ import annotations

from pathlib import Path

import pytest

from gh_actions_testing.harnesses.github_commands import (
    parse_github_file_commands,
    read_file_commands,
    record_delimiters,
)
from gh_actions_testing.harnesses.near_values import near_values
from gh_actions_testing.harnesses.workflow_steps import (
    read_step_shell,
    run_step_shell,
)

WORKFLOW = "outcomeeng-verification.yml"
STEP_NAME = "Resolve verification model"


def _run(tmp_path: Path, *, agent: str, model: str):
    github_output = tmp_path / "github_output.txt"
    github_output.write_text("", encoding="utf-8")
    step = read_step_shell(WORKFLOW, STEP_NAME)
    result = run_step_shell(
        step,
        {
            "AGENT": agent,
            "MODEL": model,
            "GITHUB_OUTPUT": str(github_output),
        },
    )
    return result, parse_github_file_commands(read_file_commands(github_output))


@pytest.mark.parametrize(
    "agent,model,expected",
    [
        ("claude-code", "", "sonnet"),
        ("claude-code", "   \t  ", "sonnet"),
        ("codex", "", "gpt-6.2-sol"),
        ("codex", "  \t ", "gpt-6.2-sol"),
        ("claude-code", "  claude-sonnet-5-5  ", "claude-sonnet-5-5"),
        ("codex", "\tgpt-6.3-astra  ", "gpt-6.3-astra"),
        ("claude-code", "opus\n", "opus"),
        ("claude-code", "a\nother=1", "a\nother=1"),
        ("claude-code", "a\r\nb", "a\r\nb"),
        ("claude-code", "a  b", "a  b"),
        ("codex", "\r\n\v\f o4 \v\f\r\n", "o4"),
        ("unknown-agent", "some-model", "some-model"),
    ],
)
def test_verification_model_resolution(
    tmp_path: Path, agent: str, model: str, expected: str
) -> None:
    result, output = _run(tmp_path, agent=agent, model=model)
    assert result.returncode == 0, result.stderr
    assert output == {"model": expected}


@pytest.mark.parametrize(
    "agent",
    [
        "unknown-agent",
        "",
        *near_values("claude-code").values(),
        *near_values("codex").values(),
    ],
    ids=repr,
)
def test_unsupported_agent_with_empty_model_fails_closed(
    agent: str, tmp_path: Path
) -> None:
    result, output = _run(tmp_path, agent=agent, model="")
    assert result.returncode != 0
    assert output == {}
    assert "::error::" in result.stderr


def test_two_runs_close_the_record_with_different_delimiters(tmp_path: Path) -> None:
    """A value cannot hold the closing line, because no run uses it twice."""
    delimiters = []
    for name in ("first", "second"):
        run_dir = tmp_path / name
        run_dir.mkdir()
        _run(run_dir, agent="codex", model="")
        written = read_file_commands(run_dir / "github_output.txt")
        delimiters.append(record_delimiters(written)["model"])

    assert delimiters[0] != delimiters[1]
