"""Compliance evidence: a job fails unless the agent run's record shows it completed.

The rule is a boundary, so the cases are the records that must be rejected: a
record that is absent, unreadable as the array of messages the step iterates,
carrying no result entry, or carrying a result that reports an error. The
passing side is a differential pair — a completed run reporting nothing and a
completed run reporting many findings — so the rejection cannot be produced by
a step that rejects everything, and a step that started reading findings could
not treat the two alike. The two error records isolate one disjunct each:
`execution_error_flag.json` raises only the error flag and
`execution_error_subtype.json` only the non-success subtype.

`execution_completed.json` and `execution_error_flag.json` are real records
captured from live runs — the second is the one that produced a passing check
for a run that never reviewed anything, which is the condition this step exists
to reject.

`execution_truncated.json` and `execution_truncated_at_the_end.json` are the
completed record cut off inside its result entry and right before its last
character, as a run killed while writing leaves it.

The shell under test is read from the workflow file it ships in, so the evidence
follows an edit to the shipped step. The workflows that invoke the agent action
are named in the harness, so one that loses the step fails the evidence.
"""

from __future__ import annotations

import json

import pytest

from gh_actions_testing.generators.near_values import near_values
from gh_actions_testing.harnesses.agent_outcome import (
    WORKFLOWS,
    verify_agent_run,
)
from gh_actions_testing.harnesses.workflow_steps import fixture_path

PASSING_RECORDS = [
    ("execution_completed.json", "a completed run reporting no findings"),
    ("execution_completed_findings.json", "a completed run reporting findings"),
]

# What each message says, and no other one.
NO_RECORD = "The agent wrote no execution record"
REPORTED_ERROR = "The agent run reported an error"
NO_RESULT = "carries no result entry"
NO_ARRAY = "is not a JSON array of messages"
ALL_CONDITIONS = (NO_RECORD, REPORTED_ERROR, NO_RESULT, NO_ARRAY)

REJECTED_RECORDS = [
    (
        "execution_error_flag.json",
        "a result raising only the error flag",
        REPORTED_ERROR,
    ),
    (
        "execution_error_subtype.json",
        "a result with only a non-success subtype",
        REPORTED_ERROR,
    ),
    ("execution_no_result.json", "no result entry", NO_RESULT),
    ("execution_no_messages.json", "no messages at all", NO_RESULT),
    ("execution_truncated.json", "a record cut off inside its result entry", NO_ARRAY),
    (
        "execution_truncated_at_the_end.json",
        "a record that lacks its last character",
        NO_ARRAY,
    ),
    ("execution_log_line.json", "a log line in place of the record", NO_ARRAY),
    ("execution_null.json", "a null record", NO_ARRAY),
    ("execution_object.json", "an object where the array is expected", NO_ARRAY),
    ("execution_number.json", "a number where the array is expected", NO_ARRAY),
    ("execution_string.json", "a string where the array is expected", NO_ARRAY),
    ("execution_scalar_element.json", "a scalar among the message objects", NO_ARRAY),
]


@pytest.mark.parametrize("workflow", WORKFLOWS)
@pytest.mark.parametrize("fixture,condition", PASSING_RECORDS)
def test_completed_run_passes(workflow: str, fixture: str, condition: str) -> None:
    """A record showing the run completed leaves the job passing.

    The two records agree on completion and differ only in the findings they
    carry, so a step that passes one and not the other has started reading
    findings — the boundary the check must never cross.
    """
    result = verify_agent_run(workflow, str(fixture_path(fixture)))

    assert result.returncode == 0, (
        f"{workflow}: rejected {condition} ({fixture})\n{result.stderr}"
    )


@pytest.mark.parametrize("workflow", WORKFLOWS)
@pytest.mark.parametrize(
    "fixture,condition",
    [(fixture, condition) for fixture, condition, _ in REJECTED_RECORDS],
)
def test_incomplete_run_fails(workflow: str, fixture: str, condition: str) -> None:
    """Every record that does not show a completed run fails the job."""
    result = verify_agent_run(workflow, str(fixture_path(fixture)))

    assert result.returncode != 0, (
        f"{workflow}: accepted {condition} ({fixture}), so the check would report "
        f"a completed agent run that did not happen\n{result.stdout}"
    )


GOOD = '{"type": "result", "subtype": "success", "is_error": false}'


@pytest.mark.parametrize(
    "record",
    [
        "",
        "\n",
        f"null [{GOOD}]",
        f"[] [{GOOD}]",
        f"[{GOOD}] []",
        f"[{GOOD}]\n[{GOOD}]\n",
        f"[{GOOD}] {GOOD}",
        f"[{GOOD}] trailing text",
        f'{{"a": {GOOD}}}',
    ],
    ids=[
        "empty-file",
        "blank-file",
        "null-before",
        "empty-array-before",
        "empty-array-after",
        "two-records",
        "message-after",
        "text-after",
        "object-around-a-good-result",
    ],
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_file_that_is_not_one_record_fails(
    workflow: str, record: str, tmp_path
) -> None:
    """One good record does not vouch for whatever else stands in the file."""
    path = tmp_path / "claude-execution-output.json"
    path.write_text(record, encoding="utf-8")

    result = verify_agent_run(workflow, str(path))

    assert result.returncode != 0, f"{workflow}: accepted {record!r}"
    assert "::error::" in result.stderr
    assert "is not a JSON array of messages" in result.stderr


@pytest.mark.parametrize(
    "flag", ["true", "1", "0", "null", '"false"', '""', "[]", "{}"]
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_error_flag_other_than_false_fails(workflow: str, flag: str, tmp_path) -> None:
    """Only `false` says that the run reported no error."""
    path = tmp_path / "claude-execution-output.json"
    path.write_text(
        f'[{{"type": "result", "subtype": "success", "is_error": {flag}}}]',
        encoding="utf-8",
    )

    result = verify_agent_run(workflow, str(path))

    assert result.returncode != 0, f"{workflow}: accepted is_error {flag}"
    assert f"::error::{REPORTED_ERROR}" in result.stderr
    assert NO_RESULT not in result.stderr


@pytest.mark.parametrize(
    "subtype",
    [
        *near_values("success").values(),
        "success\u0000",
        "\u0000success",
        "",
        None,
        False,
        True,
        1,
        ["success"],
        {},
    ],
    ids=repr,
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_subtype_other_than_success_fails(
    workflow: str, subtype: object, tmp_path
) -> None:
    """Only the word `success` itself says that the run completed."""
    path = tmp_path / "claude-execution-output.json"
    entry = {"type": "result", "subtype": subtype, "is_error": False}
    path.write_text(json.dumps([entry]), encoding="utf-8")

    result = verify_agent_run(workflow, str(path))

    assert result.returncode != 0, f"{workflow}: accepted the subtype {subtype!r}"
    assert f"::error::{REPORTED_ERROR}" in result.stderr
    assert NO_RESULT not in result.stderr


@pytest.mark.parametrize(
    "entry",
    [
        {"type": "result", "is_error": False},
        {"type": "result"},
    ],
    ids=["is-error-false", "no-is-error"],
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_missing_subtype_fails(
    workflow: str, entry: dict[str, object], tmp_path
) -> None:
    """A result entry without a subtype reports an error."""
    path = tmp_path / "claude-execution-output.json"
    path.write_text(json.dumps([entry]), encoding="utf-8")

    result = verify_agent_run(workflow, str(path))

    assert result.returncode != 0, f"{workflow}: accepted missing subtype {entry!r}"
    assert f"::error::{REPORTED_ERROR}" in result.stderr
    assert NO_RESULT not in result.stderr
    assert NO_ARRAY not in result.stderr


@pytest.mark.parametrize(
    "kind",
    [*near_values("result").values(), None, True, 1, ["result"], {"result": True}],
    ids=repr,
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_entry_of_another_type_is_no_result(
    workflow: str, kind: object, tmp_path
) -> None:
    """A message that only resembles a result entry reports no outcome."""
    path = tmp_path / "claude-execution-output.json"
    entry = {"type": kind, "subtype": "success", "is_error": False}
    path.write_text(json.dumps([entry]), encoding="utf-8")

    result = verify_agent_run(workflow, str(path))

    assert result.returncode != 0, f"{workflow}: took the type {kind!r} for a result"
    assert "carries no result entry" in result.stderr


@pytest.mark.parametrize("element", ["1", '"text"', "null", "true", "[]"])
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_element_that_is_no_message_fails(
    workflow: str, element: str, tmp_path
) -> None:
    """A good result does not vouch for an element that is no object."""
    path = tmp_path / "claude-execution-output.json"
    path.write_text(f"[{element}, {GOOD}]", encoding="utf-8")

    result = verify_agent_run(workflow, str(path))

    assert result.returncode != 0, f"{workflow}: accepted the element {element}"
    assert "is not a JSON array of messages" in result.stderr


@pytest.mark.parametrize(
    ("fields", "hinted"),
    [
        ({"num_turns": 1, "total_cost_usd": 0}, True),
        ({"num_turns": 0, "total_cost_usd": 0}, True),
        ({"num_turns": 1, "total_cost_usd": 0.0}, True),
        ({"num_turns": 1}, True),
        ({"total_cost_usd": 0}, True),
        ({}, True),
        ({"num_turns": None, "total_cost_usd": 0}, True),
        ({"num_turns": False, "total_cost_usd": 0}, True),
        ({"num_turns": 1, "total_cost_usd": None}, True),
        ({"num_turns": 1, "total_cost_usd": False}, True),
        ({"num_turns": None, "total_cost_usd": 0.01}, False),
        ({"num_turns": 2, "total_cost_usd": False}, False),
        ({"num_turns": 2, "total_cost_usd": 0}, False),
        ({"num_turns": 1.5, "total_cost_usd": 0}, False),
        ({"num_turns": 1, "total_cost_usd": 0.01}, False),
        ({"num_turns": 1, "total_cost_usd": 1}, False),
        ({"num_turns": "1", "total_cost_usd": 0}, False),
        ({"num_turns": True, "total_cost_usd": 0}, False),
        ({"num_turns": [], "total_cost_usd": 0}, False),
        ({"num_turns": {}, "total_cost_usd": 0}, False),
        ({"num_turns": 1, "total_cost_usd": "0"}, False),
        ({"num_turns": 1, "total_cost_usd": True}, False),
        ({"num_turns": 1, "total_cost_usd": []}, False),
        ({"num_turns": 1, "total_cost_usd": {}}, False),
    ],
    ids=repr,
)
@pytest.mark.parametrize(
    "failure",
    [
        {"subtype": "success", "is_error": True},
        {"subtype": "success", "is_error": None},
        {"subtype": "error_during_execution", "is_error": False},
        {"subtype": "error_during_execution"},
        {"subtype": "error_during_execution", "is_error": True},
        {"is_error": False},
        {},
    ],
    ids=[
        "flag",
        "flag-null",
        "subtype",
        "subtype-without-a-flag",
        "both",
        "missing-subtype",
        "missing-both",
    ],
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_failed_run_without_work_is_named_as_rejected_before_it_began(
    workflow: str,
    failure: dict[str, object],
    fields: dict[str, object],
    hinted: bool,
    tmp_path,
) -> None:
    """One turn at most and no cost point to the credential.

    A field that is missing, null or false counts as zero, and any reported
    error counts.
    """
    path = tmp_path / "claude-execution-output.json"
    entry = {"type": "result", **failure, **fields}
    path.write_text(json.dumps([entry]), encoding="utf-8")

    result = verify_agent_run(workflow, str(path))

    assert result.returncode != 0
    assert "::error::The agent run reported an error" in result.stderr
    assert ("rejected before it began" in result.stderr) is hinted


@pytest.mark.parametrize(
    "record",
    [
        None,
        "",
        "null",
        "[]",
        '[{"type": "system", "num_turns": 1, "total_cost_usd": 0}]',
        '{"type": "result", "is_error": true, "num_turns": 1, "total_cost_usd": 0}',
        '[{"type": "result", "subtype": "success", "num_turns": 1, "total_cost_usd": 0}]',
    ],
    ids=["absent", "empty", "null", "no-message", "no-result", "no-array", "completed"],
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_no_other_message_says_that_the_run_was_rejected_before_it_began(
    workflow: str, record: str | None, tmp_path
) -> None:
    """Only a record that reports an error can show that."""
    path = tmp_path / "claude-execution-output.json"
    if record is not None:
        path.write_text(record, encoding="utf-8")

    result = verify_agent_run(workflow, str(path))

    assert "rejected before it began" not in result.stdout + result.stderr


@pytest.mark.parametrize(
    "field", ["num_turns", "total_cost_usd", "duration_ms", "is_error", "subtype"]
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_command_in_a_field_of_the_record_does_not_run(
    workflow: str, field: str, tmp_path
) -> None:
    """The record is data, also where the step compares a number of it."""
    trace = tmp_path / "trace"
    entry = {"type": "result", "subtype": "success", "is_error": True}
    # An index of a variable that is set: for an unset one `set -u` ends the
    # shell before it reads the index.
    command = f"PATH[$(touch {trace})0]"
    entry |= {"num_turns": 1, "total_cost_usd": 0, field: command}
    path = tmp_path / "claude-execution-output.json"
    path.write_text(json.dumps([entry]), encoding="utf-8")

    result = verify_agent_run(workflow, str(path))

    assert not trace.exists(), f"{workflow}: ran the command in {field}"
    assert result.returncode != 0
    assert "::error::" in result.stderr


@pytest.mark.parametrize("field", ["num_turns", "total_cost_usd", "duration_ms"])
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_command_in_a_field_of_a_completed_run_does_not_run(
    workflow: str, field: str, tmp_path
) -> None:
    """The step prints numbers of a completed run too, and runs none of them."""
    trace = tmp_path / "trace"
    entry = {"type": "result", "subtype": "success", "is_error": False}
    entry |= {"num_turns": 1, field: f"PATH[$(touch {trace})0]"}
    path = tmp_path / "claude-execution-output.json"
    path.write_text(json.dumps([entry]), encoding="utf-8")

    result = verify_agent_run(workflow, str(path))

    assert not trace.exists(), f"{workflow}: ran the command in {field}"
    assert result.returncode == 0, result.stderr


WORKFLOW_COMMAND_PAYLOADS = [
    "x\n::notice::injected",
    "x\n  ::warning::injected",
    "x\r::error::injected",
    "x\r  ::warning::injected",
    "##[error]injected",
    "###[error]injected",
    "prefix ##[add-mask]secret",
    "prefix ###[add-mask]secret",
    "x\n##[warning]injected",
]


@pytest.mark.parametrize("payload", WORKFLOW_COMMAND_PAYLOADS, ids=repr)
@pytest.mark.parametrize(
    "field",
    [
        "subtype",
        "is_error",
        "num_turns",
        "total_cost_usd",
        "duration_ms",
        "result",
        "session_id",
        "errors",
    ],
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_no_field_of_a_failed_record_starts_a_workflow_command(
    workflow: str, field: str, payload: str, tmp_path
) -> None:
    """No printed field of a failed record emits `::command::` or `##[command]`."""
    entry: dict[str, object] = {
        "type": "result",
        "subtype": "error_during_execution",
        "is_error": True,
        "num_turns": 2,
        "total_cost_usd": 0.1,
        "duration_ms": 100,
    }
    entry[field] = payload
    path = tmp_path / "claude-execution-output.json"
    path.write_text(json.dumps([entry]), encoding="utf-8")

    result = verify_agent_run(workflow, str(path))

    assert result.returncode != 0
    combined = result.stdout + result.stderr
    assert "##[" not in combined, f"{workflow}: leaked ##[ from {field}: {combined!r}"
    for line in result.stdout.splitlines():
        assert not line.lstrip().startswith("::"), (
            f"{workflow}: stdout command from {field}: {line!r}"
        )
    stderr_lines = [line for line in result.stderr.splitlines() if line.strip()]
    command_lines = [line for line in stderr_lines if line.lstrip().startswith("::")]
    assert command_lines == [
        "::error::The agent run reported an error, so this check does not stand for a completed agent run."
    ]


@pytest.mark.parametrize("payload", WORKFLOW_COMMAND_PAYLOADS, ids=repr)
@pytest.mark.parametrize(
    "field",
    ["num_turns", "total_cost_usd", "duration_ms", "result", "session_id", "errors"],
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_no_field_of_a_completed_record_starts_a_workflow_command(
    workflow: str, field: str, payload: str, tmp_path
) -> None:
    """No printed field of a completed record emits `::command::` or `##[command]`."""
    entry: dict[str, object] = {
        "type": "result",
        "subtype": "success",
        "is_error": False,
        "num_turns": 1,
        "total_cost_usd": 0.1,
    }
    entry[field] = payload
    path = tmp_path / "claude-execution-output.json"
    path.write_text(json.dumps([entry]), encoding="utf-8")

    result = verify_agent_run(workflow, str(path))

    assert result.returncode == 0, result.stderr
    combined = result.stdout + result.stderr
    assert "##[" not in combined, f"{workflow}: leaked ##[ from {field}: {combined!r}"
    for line in combined.splitlines():
        assert not line.lstrip().startswith("::"), (
            f"{workflow}: command line from {field}: {line!r}"
        )


@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_missing_error_flag_is_no_error(workflow: str, tmp_path) -> None:
    """A result that carries no flag is judged by its subtype alone."""
    path = tmp_path / "claude-execution-output.json"
    path.write_text('[{"type": "result", "subtype": "success"}]', encoding="utf-8")

    result = verify_agent_run(workflow, str(path))

    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    ("last", "accepted"),
    [("success", True), ("error_during_execution", False)],
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_the_last_result_entry_decides(
    workflow: str, last: str, accepted: bool, tmp_path
) -> None:
    """A record with two result entries stands for its last one."""
    first = "error_during_execution" if accepted else "success"
    path = tmp_path / "claude-execution-output.json"
    path.write_text(
        f'[{{"type": "result", "subtype": "{first}"}},'
        f' {{"type": "result", "subtype": "{last}"}}]',
        encoding="utf-8",
    )

    assert (verify_agent_run(workflow, str(path)).returncode == 0) is accepted


RUNS = {
    "completed": '{"type": "result", "subtype": "success", "is_error": false}',
    "flag": '{"type": "result", "subtype": "success", "is_error": true}',
    "subtype": '{"type": "result", "subtype": "error_max_turns", "is_error": false}',
    "both": '{"type": "result", "subtype": "error_max_turns", "is_error": true}',
}


@pytest.mark.parametrize("behind", ["", ', {"type": "system"}'], ids=["end", "inside"])
@pytest.mark.parametrize("last", RUNS)
@pytest.mark.parametrize("first", RUNS)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_every_pair_of_result_entries(
    workflow: str, first: str, last: str, behind: str, tmp_path
) -> None:
    """The last result alone decides, also with another message behind it."""
    path = tmp_path / "claude-execution-output.json"
    path.write_text(
        f'[{{"type": "system"}}, {RUNS[first]}, {RUNS[last]}{behind}]',
        encoding="utf-8",
    )

    result = verify_agent_run(workflow, str(path))

    completed = last == "completed"
    assert (result.returncode == 0) is completed, result.stderr
    assert ("::error::" in result.stderr) is not completed


@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_absent_record_fails(workflow: str, tmp_path) -> None:
    """A record the agent never wrote fails the job with an actionable message."""
    result = verify_agent_run(workflow, str(tmp_path / "claude-execution-output.json"))

    assert result.returncode != 0, f"{workflow}: accepted an absent record"
    assert f"::error::{NO_RECORD}" in result.stderr, (
        f"{workflow}: rejected an absent record without an actionable message\n"
        f"stderr: {result.stderr}"
    )
    assert [m for m in ALL_CONDITIONS if m in result.stderr] == [NO_RECORD]


@pytest.mark.parametrize("execution_file", ["", None], ids=["empty", "unset"])
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_unset_record_path_fails(workflow: str, execution_file: str | None) -> None:
    """An empty record path fails the job rather than reading an unrelated file.

    The rejection carries an actionable message like every other: an operator
    facing an unset output should be pointed at the preceding step's log, not
    left with a bare non-zero exit.
    """
    result = verify_agent_run(workflow, execution_file)

    assert result.returncode != 0, f"{workflow}: accepted an empty record path"
    assert f"::error::{NO_RECORD}" in result.stderr, (
        f"{workflow}: rejected an empty record path without an actionable "
        f"message\nstderr: {result.stderr}"
    )
    assert [m for m in ALL_CONDITIONS if m in result.stderr] == [NO_RECORD]


@pytest.mark.parametrize("workflow", WORKFLOWS)
@pytest.mark.parametrize(
    "fixture", ["execution_no_result.json", "execution_no_messages.json"]
)
def test_record_without_a_result_is_named_as_such(workflow: str, fixture: str) -> None:
    """A run that ended before its result is not reported as a run that failed."""
    result = verify_agent_run(workflow, str(fixture_path(fixture)))

    assert result.returncode != 0
    [error] = [line for line in result.stderr.splitlines() if line.strip()]
    assert error.startswith("::error::")
    assert "carries no result entry" in error


@pytest.mark.parametrize("workflow", WORKFLOWS)
@pytest.mark.parametrize("fixture,condition,message", REJECTED_RECORDS)
def test_rejection_names_the_condition(
    workflow: str, fixture: str, condition: str, message: str
) -> None:
    """A rejection reports why, rather than surfacing a raw parser failure.

    The step's own reason for existing is that a check must not stand for
    something it did not establish; a rejection an operator cannot act on
    repeats that fault in a smaller way.
    """
    result = verify_agent_run(workflow, str(fixture_path(fixture)))

    assert "::error::" in result.stderr, (
        f"{workflow}: rejected {condition} ({fixture}) without an actionable "
        f"message\nstderr: {result.stderr}"
    )
    named = [m for m in ALL_CONDITIONS if m in result.stderr]
    assert named == [message]
