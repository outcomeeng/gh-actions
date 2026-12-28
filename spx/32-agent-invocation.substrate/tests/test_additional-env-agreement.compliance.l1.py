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
import string

import pytest

from gh_actions_testing.harnesses.additional_env import (
    STEP_NAME,
    WORKFLOWS,
    apply_additional_env,
)
from gh_actions_testing.harnesses.github_commands import (
    parse_heredoc_records,
    record_delimiters,
)
from gh_actions_testing.harnesses.workflow_steps import (
    drifted_copies,
)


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
    result, env_text = apply_additional_env(workflow, payload, tmp_path)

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
        " ",
        "{} {}",
        '{"A": "1"} {"B": "2"}',
        '{"A": "1"}\n{"B": "2"}\n',
        '{"A": "1"} []',
        '[] {"A": "1"}',
        '{"A": "1"} trailing',
        '{"A": "1"',
    ],
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_rejects_malformed_or_non_object_json_without_writing_github_env(
    workflow: str, payload: str, tmp_path
) -> None:
    """Malformed or non-object JSON exits non-zero with no `GITHUB_ENV` writes."""
    result, env_text = apply_additional_env(workflow, payload, tmp_path)

    assert result.returncode != 0, f"{workflow}: accepted invalid payload {payload!r}"
    assert "::error::" in result.stdout
    assert env_text == ""


@pytest.mark.parametrize(
    "bad_key",
    [
        "1ABC",
        "",
        "FOO-BAR",
        "FOO BAR",
        "FOO=BAR",
        "FOO$BAR",
        "FOO\nBAR",
        "FOO\n",
        "FOO\n\n",
        "\nFOO",
        "FOO\r",
        "FOO ",
        "FOO\u0000",
        "FO\u0000O",
        "F\u00d6O",
    ],
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_rejects_invalid_posix_env_var_keys_with_error_and_exit_one(
    workflow: str, bad_key: str, tmp_path
) -> None:
    """Keys failing `^[A-Za-z_][A-Za-z0-9_]*$` fail with `::error::` and exit `1`."""
    payload = json.dumps({bad_key: "value"})

    result, env_text = apply_additional_env(workflow, payload, tmp_path)

    assert result.returncode == 1, f"{workflow}: accepted invalid key {bad_key!r}"
    [error] = [line for line in result.stdout.splitlines() if line.strip()]
    assert error.startswith("::error::")
    assert env_text == ""


WORD = string.ascii_letters + string.digits + "_"
OTHER_SIGNS = [chr(code) for code in range(128) if chr(code) not in WORD]


@pytest.mark.parametrize("place", ["first", "inside", "last"])
@pytest.mark.parametrize("sign", OTHER_SIGNS, ids=repr)
def test_no_other_ascii_sign_stands_in_a_key(sign: str, place: str, tmp_path) -> None:
    """One copy of the step; the others are shown to be the same."""
    key = {"first": f"{sign}AB", "inside": f"A{sign}B", "last": f"AB{sign}"}[place]

    result, env_text = apply_additional_env(
        WORKFLOWS[0], json.dumps({key: "value"}), tmp_path
    )

    assert result.returncode == 1, f"accepted the key {key!r}"
    assert result.stdout.startswith("::error::")
    assert env_text == ""


@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_every_letter_digit_and_underscore_stands_in_a_key(
    workflow: str, tmp_path
) -> None:
    """Letters and underscores begin a key; behind them any order is a key."""
    keys = [
        *(f"{sign}X" for sign in string.ascii_letters + "_"),
        *(f"K{sign}" for sign in WORD),
        "X509_CERT",
        "a1b2C3_4d",
        "A9a",
        "__9__a",
        "k" * 200,
    ]

    result, env_text = apply_additional_env(
        workflow, json.dumps(dict.fromkeys(keys, "v")), tmp_path
    )

    assert result.returncode == 0, result.stdout
    assert parse_heredoc_records(env_text) == dict.fromkeys(keys, "v")


@pytest.mark.parametrize("digit", string.digits)
def test_no_digit_begins_a_key(digit: str, tmp_path) -> None:
    result, env_text = apply_additional_env(
        WORKFLOWS[0], json.dumps({f"{digit}A": "value"}), tmp_path
    )

    assert result.returncode == 1
    assert env_text == ""


@pytest.mark.parametrize("bad", [{"A-B": "x"}, {"B": "one\u0000"}])
@pytest.mark.parametrize("place", [0, 1, 2], ids=["first", "middle", "last"])
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_one_bad_entry_at_any_place_keeps_all_from_the_file(
    workflow: str, place: int, bad: dict[str, str], tmp_path
) -> None:
    entries = [{"FIRST": "1"}, {"SECOND": "2"}]
    entries.insert(place, bad)
    payload = {key: value for entry in entries for key, value in entry.items()}

    result, env_text = apply_additional_env(workflow, json.dumps(payload), tmp_path)

    assert result.returncode != 0
    assert "::error::" in result.stdout
    assert env_text == ""


@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_invalid_key_beside_valid_ones_writes_nothing(workflow: str, tmp_path) -> None:
    """The valid keys before and after an invalid one are not exported either."""
    payload = json.dumps({"FIRST": "1", "SECOND\n": "2", "THIRD": "3"})

    result, env_text = apply_additional_env(workflow, payload, tmp_path)

    assert result.returncode == 1
    assert "::error::" in result.stdout
    assert env_text == ""


@pytest.mark.parametrize("value", ["\u0000", "one\u0000", "one\u0000two"])
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_value_with_a_nul_is_refused_and_writes_nothing(
    workflow: str, value: str, tmp_path
) -> None:
    """No environment variable can hold a NUL, so the value is not shortened."""
    payload = json.dumps({"BEFORE": "x", "VALUE": value})

    result, env_text = apply_additional_env(workflow, payload, tmp_path)

    assert result.returncode != 0
    assert "::error::" in result.stdout
    assert env_text == ""


@pytest.mark.parametrize(
    "value",
    [
        "one\n",
        "one\n\n\n",
        "\n",
        "\n\none",
        "one\r\ntwo\r\n",
        "one\u2028two\n",
        "  one  ",
        "one\\ntwo",
        ".",
        "one..",
        "one\u0001two\u007f",
        "OTHER=1\nOTHER<<END\nx\nEND",
        "$(echo ran) `echo ran` $HOME",
        "-n",
        "\\",
    ],
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_value_is_exported_with_all_its_line_feeds(
    workflow: str, value: str, tmp_path
) -> None:
    """A value arrives as it was passed, line feeds and blanks at its ends included."""
    payload = json.dumps({"BEFORE": "x", "VALUE": value, "AFTER": "y"})

    result, env_text = apply_additional_env(workflow, payload, tmp_path)

    assert result.returncode == 0, f"{workflow}: failed\n{result.stderr}"
    assert parse_heredoc_records(env_text) == {
        "BEFORE": "x",
        "VALUE": value,
        "AFTER": "y",
    }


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
            "OBJECT": {"k": [1, {"n": None}], "t": "a b"},
            "EMPTY_OBJECT": {},
            "ARRAY": ["x", 1, True],
            "EMPTY_ARRAY": [],
            "ZERO": 0,
            "NEGATIVE": -5,
            "lower_case": "ok",
            "a": "ok",
            "_": "ok",
            "Z9": "ok",
        }
    )

    result, env_text = apply_additional_env(workflow, payload, tmp_path)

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
        "OBJECT": '{"k":[1,{"n":null}],"t":"a b"}',
        "EMPTY_OBJECT": "{}",
        "ARRAY": '["x",1,true]',
        "EMPTY_ARRAY": "[]",
        "ZERO": "0",
        "NEGATIVE": "-5",
        "lower_case": "ok",
        "a": "ok",
        "_": "ok",
        "Z9": "ok",
    }


@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_two_runs_close_a_record_with_different_delimiters(
    workflow: str, tmp_path
) -> None:
    """A value cannot hold the closing line, because no run uses it twice."""
    delimiters = []
    for name in ("first", "second"):
        run_dir = tmp_path / name
        run_dir.mkdir()
        _, env_text = apply_additional_env(workflow, '{"NAME": "value"}', run_dir)
        delimiters.append(record_delimiters(env_text)["NAME"])

    assert delimiters[0] != delimiters[1]
