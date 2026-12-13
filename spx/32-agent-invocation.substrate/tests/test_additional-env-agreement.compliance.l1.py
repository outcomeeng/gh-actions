"""Compliance evidence: `Apply additional env` behavior agrees across all workflows.

Three reusable workflows carry `Apply additional env` to validate and export
caller-supplied JSON environment variables into `GITHUB_ENV`. Extracted-shell
execution verifies all three copies are byte-identical, leave `GITHUB_ENV`
untouched on empty/empty-object inputs, fail closed on malformed or non-object
JSON and invalid POSIX env var names, and emit heredoc-delimited records that
preserve stringified and multiline values.
"""

from __future__ import annotations

import json

import pytest

from gh_actions_testing.harnesses.github_commands import parse_heredoc_records
from gh_actions_testing.harnesses.workflow_steps import (
    drifted_copies,
    read_step_shell,
    run_step_shell,
    workflows_carrying_step,
)

STEP_NAME = "Apply additional env"
WORKFLOWS = workflows_carrying_step(STEP_NAME)


def _run_apply_env(workflow: str, additional_env: str, tmp_path):
    env_file = tmp_path / "github_env"
    env_file.touch()
    step = read_step_shell(workflow, STEP_NAME)
    result = run_step_shell(
        step,
        {
            "ADDITIONAL_ENV": additional_env,
            "GITHUB_ENV": str(env_file),
        },
        working_directory=tmp_path,
    )
    return result, env_file.read_text(encoding="utf-8")


def test_step_is_carried_by_expected_workflows() -> None:
    """All three action-invoking reusables carry `Apply additional env`."""
    assert WORKFLOWS == ["claude-code-review.yml", "claude.yml", "outcomeeng.yml"]


def test_every_copy_of_the_step_is_identical() -> None:
    """All three copies of `Apply additional env` are byte-identical."""
    drifted = drifted_copies(STEP_NAME, WORKFLOWS)

    assert not drifted, f"Apply additional env drifted in {drifted}"


@pytest.mark.parametrize("payload", ["", "{}", "{ }", "\n{\n}\n"])
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_accepts_empty_or_empty_object_without_writing_github_env(
    workflow: str, payload: str, tmp_path
) -> None:
    """Empty `ADDITIONAL_ENV` and valid empty JSON objects exit `0` with no `GITHUB_ENV` writes."""
    result, env_text = _run_apply_env(workflow, payload, tmp_path)

    assert result.returncode == 0, f"{workflow}: rejected {payload!r}\n{result.stderr}"
    assert env_text == ""


@pytest.mark.parametrize(
    "payload",
    [
        "{not-json",
        "{",
        "[]",
        "[1, 2]",
        '"scalar"',
        "123",
        "true",
        "false",
        "null",
    ],
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_rejects_malformed_or_non_object_json_without_writing_github_env(
    workflow: str, payload: str, tmp_path
) -> None:
    """Malformed or non-object JSON exits non-zero with no `GITHUB_ENV` writes."""
    result, env_text = _run_apply_env(workflow, payload, tmp_path)

    assert result.returncode != 0, f"{workflow}: accepted invalid payload {payload!r}"
    assert env_text == ""


@pytest.mark.parametrize(
    "bad_key",
    ["1ABC", "", "FOO-BAR", "FOO BAR", "FOO=BAR", "FOO$BAR", "FOO\nBAR"],
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_rejects_invalid_posix_env_var_keys_with_error_and_exit_one(
    workflow: str, bad_key: str, tmp_path
) -> None:
    """Keys failing `^[A-Za-z_][A-Za-z0-9_]*$` fail with `::error::` and exit `1`."""
    payload = json.dumps({bad_key: "value"})

    result, env_text = _run_apply_env(workflow, payload, tmp_path)

    assert result.returncode == 1, f"{workflow}: accepted invalid key {bad_key!r}"
    assert "::error::" in result.stdout
    assert env_text == ""


@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_exports_valid_keys_with_stringified_and_multiline_heredoc_records(
    workflow: str, tmp_path
) -> None:
    """Valid keys export stringified values (including multiline) via heredoc records."""
    payload = json.dumps(
        {
            "AWS_REGION": "us-east-1",
            "PORT": 8080,
            "RATIO": 1.25,
            "ENABLED": True,
            "DISABLED": False,
            "NULL_VAL": None,
            "EMPTY_STR": "",
            "_LEADING_1": "ok",
            "CERT_PEM": "-----BEGIN CERT-----\nline-one\nline-two\n-----END CERT-----",
            "NESTED_JSON": '{"k": [1, 2]}',
        }
    )

    result, env_text = _run_apply_env(workflow, payload, tmp_path)

    assert result.returncode == 0, f"{workflow}: failed\n{result.stderr}"
    exported = parse_heredoc_records(env_text)
    assert exported == {
        "AWS_REGION": "us-east-1",
        "PORT": "8080",
        "RATIO": "1.25",
        "ENABLED": "true",
        "DISABLED": "false",
        "NULL_VAL": "null",
        "EMPTY_STR": "",
        "_LEADING_1": "ok",
        "CERT_PEM": "-----BEGIN CERT-----\nline-one\nline-two\n-----END CERT-----",
        "NESTED_JSON": '{"k": [1, 2]}',
    }
