"""Compliance evidence: `Compose claude_args` agrees across all workflows.

Both mention workflows (`claude.yml`, `outcomeeng.yml`) carry byte-identical
copies of `Compose claude_args`, while `claude-code-review.yml` agrees on
whitespace-trimmed `MODEL`/`EXTRA_ARGS` composition and heredoc `GITHUB_OUTPUT`
formatting while prepending `--allowed-tools "<allowlist>"` and warning on
conflicting tool-allowlist inputs.
"""

from __future__ import annotations

import pytest

from gh_actions_testing.harnesses.github_commands import (
    parse_heredoc_records,
    read_file_commands,
    record_delimiters,
)
from gh_actions_testing.harnesses.workflow_steps import (
    drifted_copies,
    read_step_shell,
    run_step_shell,
    workflows_carrying_step,
)

STEP_NAME = "Compose claude_args"
WORKFLOWS = workflows_carrying_step(STEP_NAME)
MENTION_WORKFLOWS = ["claude.yml", "outcomeeng.yml"]
REVIEW_WORKFLOW = "claude-code-review.yml"


def _run_compose(
    workflow: str,
    tmp_path,
    *,
    model: str = "",
    extra_args: str = "",
    append_allow_list: str = "",
    override_allow_list: str = "",
):
    output_file = tmp_path / "github_output"
    output_file.touch()
    step = read_step_shell(workflow, STEP_NAME)

    env = {
        "MODEL": model,
        "EXTRA_ARGS": extra_args,
        "GITHUB_OUTPUT": str(output_file),
    }
    if workflow == REVIEW_WORKFLOW:
        env.update(
            {
                "BASELINE_ALLOW_LIST": step.env["BASELINE_ALLOW_LIST"],
                "APPEND_ALLOW_LIST": append_allow_list,
                "OVERRIDE_ALLOW_LIST": override_allow_list,
            }
        )

    result = run_step_shell(step, env, working_directory=tmp_path)
    outputs = parse_heredoc_records(read_file_commands(output_file))
    return result, outputs, step


def test_step_is_carried_by_expected_workflows() -> None:
    """All three action-invoking workflows carry `Compose claude_args`."""
    assert WORKFLOWS == ["claude-code-review.yml", "claude.yml", "outcomeeng.yml"]


def test_mention_workflows_are_byte_identical() -> None:
    """Mention workflows carry byte-identical copies of `Compose claude_args`."""
    drifted = drifted_copies(STEP_NAME, MENTION_WORKFLOWS)

    assert not drifted, f"Compose claude_args drifted in {drifted}"


@pytest.mark.parametrize(
    ("model", "extra_args", "expected_tail"),
    [
        ("", "", ""),
        ("   \t\n ", "\n   \t", ""),
        ("  claude-opus-4-7 \n", "", "--model claude-opus-4-7"),
        ("  \t ", "  --max-turns 20  ", "--max-turns 20"),
        (
            "\r\n\v\f sonnet \v\f\r\n",
            "\r\n\v\f --debug  --x\r\n--y \v\f\r\n",
            "--model sonnet --debug  --x\r\n--y",
        ),
        (
            "  claude-opus-4-7\n",
            "\t --max-turns 20 --debug  ",
            "--model claude-opus-4-7 --max-turns 20 --debug",
        ),
    ],
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_model_and_extra_args_trimming_and_heredoc_output(
    workflow: str,
    model: str,
    extra_args: str,
    expected_tail: str,
    tmp_path,
) -> None:
    """All workflows trim `MODEL`/`EXTRA_ARGS` and emit heredoc-delimited `args`."""
    result, outputs, step = _run_compose(
        workflow, tmp_path, model=model, extra_args=extra_args
    )

    assert result.returncode == 0, f"{workflow}: failed\n{result.stderr}"
    if workflow in MENTION_WORKFLOWS:
        assert outputs["args"] == expected_tail
    else:
        baseline = step.env["BASELINE_ALLOW_LIST"]
        expected = f'--allowed-tools "{baseline}"'
        if expected_tail:
            expected = f"{expected} {expected_tail}"
        assert outputs["args"] == expected
    assert "::warning::" not in result.stdout


@pytest.mark.parametrize(
    ("append_allow_list", "override_allow_list", "expected_mode", "expect_warning"),
    [
        ("", "", "baseline", False),
        ("  \t ", "\n  ", "baseline", False),
        ("  Bash(pytest:*)  ", "", "append", False),
        ("", "  Bash(gh pr view:*)  ", "override", False),
        ("  Bash(pytest:*)  ", "  Bash(gh pr view:*)  ", "override", True),
    ],
)
def test_review_workflow_allowlist_composition_and_conflict_warning(
    append_allow_list: str,
    override_allow_list: str,
    expected_mode: str,
    expect_warning: bool,
    tmp_path,
) -> None:
    """Review workflow selects override > append > baseline and warns when both are set."""
    result, outputs, step = _run_compose(
        REVIEW_WORKFLOW,
        tmp_path,
        model="  claude-opus-4-7  ",
        extra_args="  --max-turns 12  ",
        append_allow_list=append_allow_list,
        override_allow_list=override_allow_list,
    )

    assert result.returncode == 0, result.stderr
    baseline = step.env["BASELINE_ALLOW_LIST"]
    if expected_mode == "baseline":
        allowlist = baseline
    elif expected_mode == "append":
        allowlist = f"{baseline},Bash(pytest:*)"
    else:
        allowlist = "Bash(gh pr view:*)"

    assert (
        outputs["args"]
        == f'--allowed-tools "{allowlist}" --model claude-opus-4-7 --max-turns 12'
    )
    if expect_warning:
        assert "::warning::" in result.stdout
    else:
        assert "::warning::" not in result.stdout


@pytest.mark.parametrize(
    "extra_args",
    [
        "--max-turns 10 --allowed-tools Bash(ls:*)",
        "--allowedTools Read",
    ],
)
def test_review_workflow_warns_when_extra_args_passes_allowed_tools(
    extra_args: str, tmp_path
) -> None:
    """Review workflow warns when `EXTRA_ARGS` passes `--allowed-tools` or `--allowedTools`."""
    result, outputs, step = _run_compose(
        REVIEW_WORKFLOW, tmp_path, extra_args=extra_args
    )

    assert result.returncode == 0, result.stderr
    baseline = step.env["BASELINE_ALLOW_LIST"]
    assert outputs["args"] == f'--allowed-tools "{baseline}" {extra_args}'
    assert "::warning::" in result.stdout


@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_two_runs_close_the_record_with_different_delimiters(
    workflow: str, tmp_path
) -> None:
    """A value cannot hold the closing line, because no run uses it twice."""
    delimiters = []
    for name in ("first", "second"):
        run_dir = tmp_path / name
        run_dir.mkdir()
        _run_compose(workflow, run_dir, model="sonnet")
        written = read_file_commands(run_dir / "github_output")
        delimiters.append(record_delimiters(written)["args"])

    assert delimiters[0] != delimiters[1]


@pytest.mark.parametrize(
    "extra_args",
    [
        "--disallowed-tools Bash",
        "--disallowedTools Bash",
        "--allowed tools",
        "--ALLOWED-TOOLS Read",
        "-allowed-tools Read",
        "allowedTools",
    ],
)
def test_review_workflow_does_not_warn_about_similar_arguments(
    extra_args: str, tmp_path
) -> None:
    """Only the two spellings of the flag itself touch the composed allowlist."""
    result, outputs, _ = _run_compose(REVIEW_WORKFLOW, tmp_path, extra_args=extra_args)

    assert result.returncode == 0, result.stderr
    assert outputs["args"].endswith(f" {extra_args}")
    assert "::warning::" not in result.stdout
