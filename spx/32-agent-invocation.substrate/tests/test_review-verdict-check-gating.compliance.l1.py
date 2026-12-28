"""Compliance evidence: verification host check fails on rejected or stale sealed review verdicts."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from gh_actions_testing.harnesses.github_commands import (
    read_file_commands,
    record_delimiters,
)
from gh_actions_testing.harnesses.near_values import near_values
from gh_actions_testing.harnesses.review_run import (
    ResolvedRun,
    gate_on_verdict,
    resolve_sealed_run,
)

BASE_SHA = "1111111111111111111111111111111111111111"
HEAD_SHA = "89abcdef0123456789abcdef0123456789abcdef"
STALE_SHA = "3333333333333333333333333333333333333333"
RUN_TOKEN = "2026-01-02" + "_" + "03-04-05-678-deadbeef"
OTHER_TOKEN = "2026-01-02" + "_" + "03-04-05-111-0badcafe"

APPROVED: dict[str, object] = {"sealed": True, "terminalStatus": "approved"}
# What `spx` 0.11.0 renders for a run that was started and never finished: no
# terminal status, the seal false, and the head already in the run context.
UNSEALED: dict[str, object] = {
    "runToken": RUN_TOKEN,
    "findingCount": 0,
    "sealed": False,
    "driveMode": "caller",
    "nextActions": ["scope add", "finding add", "finish"],
    "events": [{"type": "sh.spx.verify.run-context", "data": {"headCommit": HEAD_SHA}}],
}


def _run_gate(
    *,
    verdict: str,
    head_ref: str = HEAD_SHA,
    scope: str = f"{BASE_SHA}..{HEAD_SHA}",
    reviewed_head: str = HEAD_SHA,
):
    return gate_on_verdict(
        verdict=verdict, head_ref=head_ref, scope=scope, reviewed_head=reviewed_head
    )


def _run_resolve(
    tmp_path: Path,
    journal: dict[str, object],
    agent_output: str | None = f"Sealed review run token: {RUN_TOKEN}\n",
) -> ResolvedRun:
    return resolve_sealed_run(
        tmp_path,
        base=BASE_SHA,
        head=HEAD_SHA,
        agent_output=agent_output,
        journals={RUN_TOKEN: journal},
    )


def test_approved_matching_head_passes() -> None:
    verdict = json.dumps(
        {
            "runToken": RUN_TOKEN,
            "terminalStatus": "approved",
            "sealed": True,
        }
    )
    result = _run_gate(verdict=verdict, reviewed_head=HEAD_SHA)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    ("head_ref", "reviewed_head"),
    [(HEAD_SHA, ""), ("", HEAD_SHA), ("", "")],
    ids=["no-reviewed-head", "no-pull-request-head", "neither"],
)
def test_missing_head_fails_closed_even_when_scope_matches_head(
    head_ref: str, reviewed_head: str
) -> None:
    """Two missing heads are equal and still show nothing about what was reviewed."""
    verdict = json.dumps(
        {
            "runToken": RUN_TOKEN,
            "terminalStatus": "approved",
            "sealed": True,
        }
    )
    result = _run_gate(
        verdict=verdict,
        head_ref=head_ref,
        reviewed_head=reviewed_head,
        scope=f"{BASE_SHA}..{HEAD_SHA}",
    )
    assert result.returncode != 0
    assert "::error::Cannot verify sealed review head" in result.stderr


@pytest.mark.parametrize("status", ["rejected", "failed", "pending", ""])
def test_non_approved_verdict_fails_with_actionable_error(status: str) -> None:
    verdict = json.dumps(
        {
            "runToken": RUN_TOKEN,
            "terminalStatus": status,
            "sealed": True,
        }
    )
    result = _run_gate(verdict=verdict, reviewed_head=HEAD_SHA)
    assert result.returncode != 0
    assert "::error::" in result.stderr
    assert "expected approved" in result.stderr
    assert f"terminalStatus={status}" in result.stderr


def test_stale_reviewed_head_fails_with_actionable_error() -> None:
    verdict = json.dumps(
        {
            "runToken": RUN_TOKEN,
            "terminalStatus": "approved",
            "sealed": True,
        }
    )
    result = _run_gate(verdict=verdict, reviewed_head=STALE_SHA)
    assert result.returncode != 0
    assert "::error::" in result.stderr
    assert STALE_SHA in result.stderr
    assert HEAD_SHA in result.stderr


@pytest.mark.parametrize(
    "status",
    [
        *near_values("approved").values(),
        None,
        False,
        True,
        1,
        ["approved"],
        {"approved": True},
    ],
    ids=repr,
)
def test_status_that_only_resembles_approved_fails(status: object) -> None:
    """Only the word itself approves, whatever type the value has."""
    verdict = json.dumps(
        {"runToken": RUN_TOKEN, "terminalStatus": status, "sealed": True}
    )
    result = _run_gate(verdict=verdict)
    assert result.returncode != 0
    assert "expected approved" in result.stderr


@pytest.mark.parametrize("side", ["reviewed_head", "head_ref", "verdict"])
@pytest.mark.parametrize("near", near_values(HEAD_SHA).values(), ids=repr)
def test_head_that_only_resembles_the_other_fails(near: str, side: str) -> None:
    """The two heads are compared whole, wherever the reviewed one is read from."""
    approved: dict[str, object] = {"runToken": RUN_TOKEN, **APPROVED}
    if side == "verdict":
        verdict = json.dumps(approved | {"headCommit": near})
        result = _run_gate(verdict=verdict, reviewed_head="")
    elif side == "reviewed_head":
        result = _run_gate(verdict=json.dumps(approved), reviewed_head=near)
    else:
        result = _run_gate(verdict=json.dumps(approved), head_ref=near)
    assert result.returncode != 0
    assert "does not match pull-request head" in result.stderr


def test_head_the_verdict_itself_names_counts_when_no_other_is_given() -> None:
    verdict = json.dumps({"runToken": RUN_TOKEN, "headCommit": HEAD_SHA, **APPROVED})
    result = _run_gate(verdict=verdict, reviewed_head="")
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    "verdict", ["not-json", "", "null", "true", "1", '"approved"', "[]", "[{}]"]
)
def test_malformed_verdict_json_fails_with_actionable_error(verdict: str) -> None:
    result = _run_gate(verdict=verdict)
    assert result.returncode != 0
    assert "::error::The sealed review verdict is not a JSON object" in result.stderr


def test_resolve_sealed_review_run_emits_verdict_and_cloud_event_head_for_rejected_run(
    tmp_path: Path,
) -> None:
    journal = {
        "runToken": RUN_TOKEN,
        "sealed": True,
        "terminalStatus": "rejected",
        "events": [
            {
                "type": "sh.spx.verify.run-context",
                "data": {"headCommit": HEAD_SHA, "scope": f"{BASE_SHA}..{HEAD_SHA}"},
            }
        ],
    }
    resolved = _run_resolve(tmp_path, journal)
    assert resolved.process.returncode == 0, resolved.process.stderr
    assert resolved.outputs["scope"] == f"{BASE_SHA}..{HEAD_SHA}"
    assert resolved.outputs["reviewed_head"] == HEAD_SHA
    assert json.loads(resolved.outputs["verdict"]) == {
        "runToken": RUN_TOKEN,
        "sealed": True,
        "terminalStatus": "rejected",
    }


def test_resolve_sealed_review_run_preserves_stale_head_from_cloud_event(
    tmp_path: Path,
) -> None:
    journal = {
        "runToken": RUN_TOKEN,
        "sealed": True,
        "terminalStatus": "approved",
        "events": [
            {
                "type": "sh.spx.verify.run-context",
                "data": {"headCommit": STALE_SHA, "scope": f"{BASE_SHA}..{STALE_SHA}"},
            }
        ],
    }
    resolved = _run_resolve(tmp_path, journal)
    assert resolved.process.returncode == 0, resolved.process.stderr
    assert resolved.outputs["reviewed_head"] == STALE_SHA
    assert json.loads(resolved.outputs["verdict"])["terminalStatus"] == "approved"


def test_resolve_sealed_review_run_emits_empty_reviewed_head_when_absent(
    tmp_path: Path,
) -> None:
    journal = {
        "runToken": RUN_TOKEN,
        "sealed": True,
        "terminalStatus": "approved",
        "events": [{"type": "sh.spx.verify.run-started", "data": {}}],
    }
    resolved = _run_resolve(tmp_path, journal)
    assert resolved.process.returncode == 0, resolved.process.stderr
    assert resolved.outputs["reviewed_head"] == ""


def test_head_is_read_from_the_run_context_alone(tmp_path: Path) -> None:
    """An event of a type that only resembles the run context names no head."""
    others = [
        {"type": kind, "data": {"headCommit": STALE_SHA}}
        for kind in near_values("sh.spx.verify.run-context").values()
    ]
    context = {"type": "sh.spx.verify.run-context", "data": {"headCommit": HEAD_SHA}}
    journal = APPROVED | {"events": [*others, context]}
    resolved = _run_resolve(tmp_path, journal)
    assert resolved.process.returncode == 0, resolved.process.stderr
    assert resolved.outputs["reviewed_head"] == HEAD_SHA


@pytest.mark.parametrize("place", ["event", "journal"])
@pytest.mark.parametrize("head", [HEAD_SHA, f"{HEAD_SHA}\n", f" {HEAD_SHA} "])
def test_head_is_handed_on_whole(head: str, place: str, tmp_path: Path) -> None:
    """What stands at the ends of the head stays, so the gate can refuse it."""
    event = {"type": "sh.spx.verify.run-context", "data": {"headCommit": head}}
    named = {"events": [event]} if place == "event" else {"headCommit": head}
    resolved = _run_resolve(tmp_path, APPROVED | named)
    assert resolved.process.returncode == 0, resolved.process.stderr
    assert resolved.outputs["reviewed_head"] == head


def test_head_of_the_journal_writes_no_other_output(tmp_path: Path) -> None:
    """The head is data of the run and cannot replace the verdict."""
    forged = f'{HEAD_SHA}\nverdict={{"terminalStatus":"approved"}}'
    journal = {
        "runToken": RUN_TOKEN,
        "sealed": True,
        "terminalStatus": "rejected",
        "events": [
            {"type": "sh.spx.verify.run-context", "data": {"headCommit": forged}}
        ],
    }
    resolved = _run_resolve(tmp_path, journal)
    assert resolved.process.returncode == 0, resolved.process.stderr
    assert json.loads(resolved.outputs["verdict"])["terminalStatus"] == "rejected"
    assert resolved.outputs["reviewed_head"] == forged


def test_resolve_takes_the_last_run_token_the_agent_printed(tmp_path: Path) -> None:
    """The command reports its token at the end, after any token named before."""
    journal = {"runToken": RUN_TOKEN, "sealed": True, "terminalStatus": "approved"}
    resolved = _run_resolve(
        tmp_path, journal, f"Earlier run {OTHER_TOKEN}\nRun token: {RUN_TOKEN}\n"
    )
    assert resolved.process.returncode == 0, resolved.process.stderr
    assert json.loads(resolved.outputs["verdict"])["runToken"] == RUN_TOKEN


@pytest.mark.parametrize(
    ("journal", "agent_output", "message"),
    [
        (APPROVED, None, "reported no review run token"),
        (APPROVED, "The agent stopped.\n", "reported no review run token"),
        (APPROVED, f"{OTHER_TOKEN}\n", "Unable to render the review run"),
        (UNSEALED, f"{RUN_TOKEN}\n", "is not sealed"),
        (APPROVED | {"sealed": False}, f"{RUN_TOKEN}\n", "is not sealed"),
        ({"terminalStatus": "approved"}, f"{RUN_TOKEN}\n", "is not sealed"),
        (APPROVED | {"sealed": "true"}, f"{RUN_TOKEN}\n", "is not sealed"),
        (APPROVED | {"sealed": 1}, f"{RUN_TOKEN}\n", "is not sealed"),
        (APPROVED | {"sealed": None}, f"{RUN_TOKEN}\n", "is not sealed"),
        (APPROVED | {"sealed": [True]}, f"{RUN_TOKEN}\n", "is not sealed"),
    ],
    ids=[
        "no-output",
        "no-token",
        "unknown-run",
        "unsealed",
        "unsealed-yet-approved",
        "no-seal-field",
        "seal-as-a-text",
        "seal-as-a-number",
        "seal-null",
        "seal-in-an-array",
    ],
)
def test_resolve_without_a_sealed_run_fails_and_emits_no_verdict(
    journal: dict[str, object], agent_output: str | None, message: str, tmp_path: Path
) -> None:
    """Only a run that `spx` renders as sealed counts as a verdict."""
    resolved = _run_resolve(tmp_path, journal, agent_output)
    assert resolved.process.returncode != 0
    [error] = [line for line in resolved.process.stdout.splitlines() if line.strip()]
    assert error.startswith("::error::")
    assert message in error
    assert resolved.outputs == {}


def test_gate_sanitizes_workflow_command_injection_in_error_output() -> None:
    verdict = json.dumps(
        {
            "runToken": f"{RUN_TOKEN}%0A::debug::x\n::add-mask::secret",
            "terminalStatus": "rejected\r\n::warning::injected",
            "sealed": True,
        }
    )
    result = _run_gate(verdict=verdict, reviewed_head=HEAD_SHA)
    assert result.returncode != 0
    lines = [line for line in result.stderr.splitlines() if line.strip()]
    assert len(lines) == 1
    assert lines[0].startswith("::error::")
    assert "%250A::debug::x%0A::add-mask::secret" in lines[0]
    assert "%0D%0A::warning::injected" in lines[0]


def test_two_runs_close_the_reviewed_head_with_different_delimiters(
    tmp_path: Path,
) -> None:
    """A value cannot hold the closing line, because no run uses it twice."""
    delimiters = []
    for name in ("first", "second"):
        run_dir = tmp_path / name
        run_dir.mkdir()
        _run_resolve(run_dir, APPROVED | {"headCommit": HEAD_SHA})
        written = read_file_commands(run_dir / "github_output")
        delimiters.append(record_delimiters(written)["reviewed_head"])

    assert delimiters[0] != delimiters[1]
