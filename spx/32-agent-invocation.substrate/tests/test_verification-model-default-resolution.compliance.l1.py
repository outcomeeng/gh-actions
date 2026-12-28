"""Compliance evidence: verification host resolves explicit per-agent model defaults and caller overrides."""

from __future__ import annotations

from pathlib import Path

import pytest

from gh_actions_testing.generators.near_values import near_values
from gh_actions_testing.harnesses.verification_model import (
    resolve_model,
)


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
    result, output = resolve_model(tmp_path, agent=agent, model=model)
    assert result.returncode == 0, result.stderr
    assert output == {"model": expected}


@pytest.mark.parametrize(
    "model",
    ["", " ", "\t", "\n", "  \t\r\n  "],
    ids=["empty", "space", "tab", "newline", "mixed-blanks"],
)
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
    agent: str, model: str, tmp_path: Path
) -> None:
    result, output = resolve_model(tmp_path, agent=agent, model=model)
    assert result.returncode != 0
    assert output == {}
    assert "::error::" in result.stderr
