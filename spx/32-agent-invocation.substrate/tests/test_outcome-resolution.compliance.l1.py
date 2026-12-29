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

The shell under test is read from the workflow file it ships in, so the evidence
follows an edit to the shipped step. The workflows that invoke the agent action
are named in the harness, so one that loses the step fails the evidence.
"""

from __future__ import annotations

import json

import pytest

from gh_actions_testing.generators.near_values import near_values
from gh_actions_testing.harnesses.agent_outcome import (
    WORKFLOW_COMMAND_PAYLOADS,
    WORKFLOWS,
    canonical_outcome_errors,
    verify_agent_run,
)
from gh_actions_testing.harnesses.github_commands import (
    has_workflow_command,
    workflow_command_lines,
)
from gh_actions_testing.harnesses.workflow_steps import fixture_path

PASSING_RECORDS = [
    ("execution_completed.json", "a completed run reporting no findings"),
    ("execution_completed_findings.json", "a completed run reporting findings"),
]

REJECTED_RECORDS = [
    (
        "execution_error_flag.json",
        "a result raising only the error flag",
        "reported_error",
    ),
    (
        "execution_error_subtype.json",
        "a result with only a non-success subtype",
        "reported_error",
    ),
    ("execution_no_result.json", "no result entry", "no_result"),
    ("execution_no_messages.json", "no messages at all", "no_result"),
    ("execution_truncated.json", "a record cut off inside its result entry", "not_array"),
    (
        "execution_truncated_at_the_end.json",
        "a record that lacks its last character",
        "not_array",
    ),
    ("execution_log_line.json", "a log line in place of the record", "not_array"),
    ("execution_null.json", "a null record", "not_array"),
    ("execution_object.json", "an object where the array is expected", "not_array"),
    ("execution_number.json", "a number where the array is expected", "not_array"),
    ("execution_string.json", "a string where the array is expected", "not_array"),
    ("execution_scalar_element.json", "a scalar among the message objects", "not_array"),
]

GOOD = '{"type": "result", "subtype": "success", "is_error": false}'

RUNS = {
    "completed": '{"type": "result", "subtype": "success", "is_error": false}',
    "flag": '{"type": "result", "subtype": "success", "is_error": true}',
    "subtype": '{"type": "result", "subtype": "error_max_turns", "is_error": false}',
    "both": '{"type": "result", "subtype": "error_max_turns", "is_error": true}',
}


@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_four_rejection_cases_emit_four_distinct_error_messages(
    workflow: str, tmp_path
) -> None:
    """Absent record, non-array record, no result entry, and reported error produce distinct errors."""
    canonical = canonical_outcome_errors(workflow, tmp_path)
    primary = [
        canonical["no_record"],
        canonical["not_array"],
        canonical["no_result"],
        canonical["reported_error"],
    ]
    assert all(len(lines) == 1 for lines in primary)
    assert len({lines[0] for lines in primary}) == 4
    assert "record" in canonical["no_record"][0].lower()
    assert "array" in canonical["not_array"][0].lower()
    assert "result" in canonical["no_result"][0].lower()
    reported_body = canonical["reported_error"][0].partition("::error::")[2].lower()
    assert "error" in reported_body
    early_extra = [
        line
        for line in canonical["early_rejection"]
        if line not in canonical["reported_error"]
    ]
    assert len(early_extra) >= 1
    early_body = early_extra[0].partition("::error::")[2].lower()
    assert "rejected" in early_body and "before" in early_body and "began" in early_body


@pytest.mark.parametrize("workflow", WORKFLOWS)
@pytest.mark.parametrize("fixture,condition", PASSING_RECORDS)
def test_completed_run_passes(workflow: str, fixture: str, condition: str) -> None:
    """A record showing the run completed leaves the job passing."""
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
        f"{workflow}: accepted {condition} ({fixture})\n{result.stdout}"
    )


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
    canonical = canonical_outcome_errors(workflow, tmp_path / "canonical")
    path = tmp_path / "claude-execution-output.json"
    path.write_text(record, encoding="utf-8")

    result = verify_agent_run(workflow, str(path))

    assert result.returncode != 0, f"{workflow}: accepted {record!r}"
    assert workflow_command_lines(result.stderr, "error") == canonical["not_array"]


@pytest.mark.parametrize(
    "flag", ["true", "1", "0", "null", '"false"', '""', "[]", "{}"]
)
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_error_flag_other_than_false_fails(workflow: str, flag: str, tmp_path) -> None:
    """Only `false` says that the run reported no error."""
    canonical = canonical_outcome_errors(workflow, tmp_path / "canonical")
    path = tmp_path / "claude-execution-output.json"
    path.write_text(
        f'[{{"type": "result", "subtype": "success", "is_error": {flag}}}]',
        encoding="utf-8",
    )

    result = verify_agent_run(workflow, str(path))

    assert result.returncode != 0, f"{workflow}: accepted is_error {flag}"
    errors = workflow_command_lines(result.stderr, "error")
    assert canonical["reported_error"][0] in errors
    assert canonical["no_result"][0] not in errors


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
    canonical = canonical_outcome_errors(workflow, tmp_path / "canonical")
    path = tmp_path / "claude-execution-output.json"
    entry = {"type": "result", "subtype": subtype, "is_error": False}
    path.write_text(json.dumps([entry]), encoding="utf-8")

    result = verify_agent_run(workflow, str(path))

    assert result.returncode != 0, f"{workflow}: accepted the subtype {subtype!r}"
    errors = workflow_command_lines(result.stderr, "error")
    assert canonical["reported_error"][0] in errors
    assert canonical["no_result"][0] not in errors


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
    canonical = canonical_outcome_errors(workflow, tmp_path / "canonical")
    path = tmp_path / "claude-execution-output.json"
    path.write_text(json.dumps([entry]), encoding="utf-8")

    result = verify_agent_run(workflow, str(path))

    assert result.returncode != 0, f"{workflow}: accepted missing subtype {entry!r}"
    errors = workflow_command_lines(result.stderr, "error")
    assert canonical["reported_error"][0] in errors
    assert canonical["no_result"][0] not in errors
    assert canonical["not_array"][0] not in errors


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
    canonical = canonical_outcome_errors(workflow, tmp_path / "canonical")
    path = tmp_path / "claude-execution-output.json"
    entry = {"type": kind, "subtype": "success", "is_error": False}
    path.write_text(json.dumps([entry]), encoding="utf-8")

    result = verify_agent_run(workflow, str(path))

    assert result.returncode != 0, f"{workflow}: took the type {kind!r} for a result"
    assert workflow_command_lines(result.stderr, "error") == canonical["no_result"]


@pytest.mark.parametrize("element", ["1", '"text"', "null", "true", "[]"])
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_element_that_is_no_message_fails(
    workflow: str, element: str, tmp_path
) -> None:
    """A good result does not vouch for an element that is no object."""
    canonical = canonical_outcome_errors(workflow, tmp_path / "canonical")
    path = tmp_path / "claude-execution-output.json"
    path.write_text(f"[{element}, {GOOD}]", encoding="utf-8")

    result = verify_agent_run(workflow, str(path))

    assert result.returncode != 0, f"{workflow}: accepted the element {element}"
    assert workflow_command_lines(result.stderr, "error") == canonical["not_array"]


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
    """One turn at most and zero cost add the early-rejection message; other cases do not."""
    canonical = canonical_outcome_errors(workflow, tmp_path / "canonical")
    early_extra = [
        line
        for line in canonical["early_rejection"]
        if line not in canonical["reported_error"]
    ]
    assert len(early_extra) >= 1

    path = tmp_path / "claude-execution-output.json"
    entry = {"type": "result", **failure, **fields}
    path.write_text(json.dumps([entry]), encoding="utf-8")

    result = verify_agent_run(workflow, str(path))

    assert result.returncode != 0
    errors = workflow_command_lines(result.stderr, "error")
    assert canonical["reported_error"][0] in errors
    assert (early_extra[0] in errors) is hinted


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
    """Only a record that reports an error can emit the early-rejection message."""
    canonical = canonical_outcome_errors(workflow, tmp_path / "canonical")
    early_extra = [
        line
        for line in canonical["early_rejection"]
        if line not in canonical["reported_error"]
    ]
    assert len(early_extra) >= 1

    path = tmp_path / "claude-execution-output.json"
    if record is not None:
        path.write_text(record, encoding="utf-8")

    result = verify_agent_run(workflow, str(path))

    assert early_extra[0] not in result.stdout + result.stderr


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
    command = f"PATH[$(touch {trace})0]"
    entry |= {"num_turns": 1, "total_cost_usd": 0, field: command}
    path = tmp_path / "claude-execution-output.json"
    path.write_text(json.dumps([entry]), encoding="utf-8")

    result = verify_agent_run(workflow, str(path))

    assert not trace.exists(), f"{workflow}: ran the command in {field}"
    assert result.returncode != 0
    assert has_workflow_command(result.stderr, "error")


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
    canonical = canonical_outcome_errors(workflow, tmp_path / "canonical")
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
    assert workflow_command_lines(result.stdout) == []
    assert workflow_command_lines(result.stderr) == canonical["reported_error"]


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
    assert workflow_command_lines(combined) == []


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
    assert has_workflow_command(result.stderr, "error") is not completed


@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_absent_record_fails(workflow: str, tmp_path) -> None:
    """A record the agent never wrote fails the job with the no-record error."""
    canonical = canonical_outcome_errors(workflow, tmp_path / "canonical")
    result = verify_agent_run(workflow, str(tmp_path / "claude-execution-output.json"))

    assert result.returncode != 0, f"{workflow}: accepted an absent record"
    assert workflow_command_lines(result.stderr, "error") == canonical["no_record"]


@pytest.mark.parametrize("execution_file", ["", None], ids=["empty", "unset"])
@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_unset_record_path_fails(
    workflow: str, execution_file: str | None, tmp_path
) -> None:
    """An empty or unset record path fails the job with the no-record error."""
    canonical = canonical_outcome_errors(workflow, tmp_path / "canonical")
    result = verify_agent_run(workflow, execution_file)

    assert result.returncode != 0, f"{workflow}: accepted an empty record path"
    assert workflow_command_lines(result.stderr, "error") == canonical["no_record"]


@pytest.mark.parametrize("workflow", WORKFLOWS)
@pytest.mark.parametrize(
    "fixture", ["execution_no_result.json", "execution_no_messages.json"]
)
def test_record_without_a_result_is_named_as_such(
    workflow: str, fixture: str, tmp_path
) -> None:
    """A run that ended before its result gets the no-result error."""
    canonical = canonical_outcome_errors(workflow, tmp_path / "canonical")
    result = verify_agent_run(workflow, str(fixture_path(fixture)))

    assert result.returncode != 0
    assert workflow_command_lines(result.stderr, "error") == canonical["no_result"]


@pytest.mark.parametrize("workflow", WORKFLOWS)
@pytest.mark.parametrize("fixture,condition,category", REJECTED_RECORDS)
def test_rejection_names_the_condition(
    workflow: str, fixture: str, condition: str, category: str, tmp_path
) -> None:
    """Each rejected fixture emits the error of its category and none of the other three."""
    canonical = canonical_outcome_errors(workflow, tmp_path / "canonical")
    result = verify_agent_run(workflow, str(fixture_path(fixture)))

    errors = workflow_command_lines(result.stderr, "error")
    assert len(errors) >= 1, f"{workflow}: rejected {condition} ({fixture}) without error"
    assert canonical[category][0] in errors
    for other in ("no_record", "not_array", "no_result", "reported_error"):
        if other != category:
            assert canonical[other][0] not in errors
