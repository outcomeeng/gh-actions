"""Compliance evidence: verification host resolves sealed runs to a file and gates on them."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from gh_actions_testing.generators.near_values import near_values
from gh_actions_testing.generators.review_journals import (
    APPROVED,
    BASE_SHA,
    HEAD_SHA,
    OTHER_TOKEN,
    RUN_TOKEN,
    STALE_SHA,
    UNSEALED,
    journal_of_size,
    make_finding,
    make_verdict,
)
from gh_actions_testing.harnesses.review_run import (
    gate_on_verdict,
    resolve_run,
)


def test_approved_matching_head_passes(tmp_path: Path) -> None:
    verdict = json.dumps(
        {
            "runToken": RUN_TOKEN,
            "terminalStatus": "approved",
            "sealed": True,
        }
    )
    result = gate_on_verdict(tmp_path, verdict=verdict, reviewed_head=HEAD_SHA)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    ("head_ref", "reviewed_head"),
    [(HEAD_SHA, ""), ("", HEAD_SHA), ("", "")],
    ids=["no-reviewed-head", "no-pull-request-head", "neither"],
)
def test_missing_head_fails_closed_even_when_scope_matches_head(
    head_ref: str, reviewed_head: str, tmp_path: Path
) -> None:
    """Two missing heads are equal and still show nothing about what was reviewed."""
    verdict = json.dumps(
        {
            "runToken": RUN_TOKEN,
            "terminalStatus": "approved",
            "sealed": True,
        }
    )
    result = gate_on_verdict(
        tmp_path,
        verdict=verdict,
        head_ref=head_ref,
        reviewed_head=reviewed_head,
        scope=f"{BASE_SHA}..{HEAD_SHA}",
    )
    assert result.returncode != 0
    assert "::error::Cannot verify sealed review head" in result.stderr


@pytest.mark.parametrize("status", ["rejected", "failed", "pending", ""])
def test_non_approved_verdict_fails_with_actionable_error(
    status: str, tmp_path: Path
) -> None:
    verdict = json.dumps(
        {
            "runToken": RUN_TOKEN,
            "terminalStatus": status,
            "sealed": True,
        }
    )
    result = gate_on_verdict(tmp_path, verdict=verdict, reviewed_head=HEAD_SHA)
    assert result.returncode != 0
    assert "::error::" in result.stderr
    assert "expected approved" in result.stderr
    assert f"terminalStatus={status}" in result.stderr


def test_stale_reviewed_head_fails_with_actionable_error(tmp_path: Path) -> None:
    verdict = json.dumps(
        {
            "runToken": RUN_TOKEN,
            "terminalStatus": "approved",
            "sealed": True,
        }
    )
    result = gate_on_verdict(tmp_path, verdict=verdict, reviewed_head=STALE_SHA)
    assert result.returncode != 0
    assert "::error::" in result.stderr
    assert STALE_SHA in result.stderr
    assert HEAD_SHA in result.stderr


@pytest.mark.parametrize(
    "status",
    [
        *near_values("approved").values(),
        "approved\u0000",
        "\u0000approved",
        None,
        False,
        True,
        1,
        ["approved"],
        {"approved": True},
    ],
    ids=repr,
)
def test_status_that_only_resembles_approved_fails(
    status: object, tmp_path: Path
) -> None:
    """Only the word itself approves, whatever type or NUL byte the value has."""
    verdict = json.dumps(
        {"runToken": RUN_TOKEN, "terminalStatus": status, "sealed": True}
    )
    result = gate_on_verdict(tmp_path, verdict=verdict)
    assert result.returncode != 0
    assert "expected approved" in result.stderr


@pytest.mark.parametrize("side", ["reviewed_head", "head_ref", "verdict"])
@pytest.mark.parametrize("near", near_values(HEAD_SHA).values(), ids=repr)
def test_head_that_only_resembles_the_other_fails(
    near: str, side: str, tmp_path: Path
) -> None:
    """The two heads are compared whole, wherever the reviewed one is read from."""
    approved: dict[str, object] = {"runToken": RUN_TOKEN, **APPROVED}
    if side == "verdict":
        verdict = json.dumps(approved | {"headCommit": near})
        result = gate_on_verdict(tmp_path, verdict=verdict, reviewed_head="")
    elif side == "reviewed_head":
        result = gate_on_verdict(
            tmp_path, verdict=json.dumps(approved), reviewed_head=near
        )
    else:
        result = gate_on_verdict(
            tmp_path, verdict=json.dumps(approved), head_ref=near
        )
    assert result.returncode != 0
    assert "does not match pull-request head" in result.stderr


@pytest.mark.parametrize(
    "head_commit",
    [f"{HEAD_SHA}\u0000", f"\u0000{HEAD_SHA}"],
    ids=["trailing-nul", "leading-nul"],
)
def test_verdict_head_with_nul_fails(head_commit: str, tmp_path: Path) -> None:
    """A NUL byte in the verdict's headCommit is not dropped before comparison."""
    verdict = json.dumps(
        {"runToken": RUN_TOKEN, "headCommit": head_commit, **APPROVED}
    )
    result = gate_on_verdict(tmp_path, verdict=verdict, reviewed_head="")
    assert result.returncode != 0
    assert "does not match pull-request head" in result.stderr


def test_head_the_verdict_itself_names_counts_when_no_other_is_given(
    tmp_path: Path,
) -> None:
    verdict = json.dumps({"runToken": RUN_TOKEN, "headCommit": HEAD_SHA, **APPROVED})
    result = gate_on_verdict(tmp_path, verdict=verdict, reviewed_head="")
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    "verdict",
    [
        None,
        "not-json",
        "",
        "null",
        "true",
        "1",
        '"approved"',
        "[]",
        "[{}]",
        '{"terminalStatus":"approved"}{"terminalStatus":"approved"}',
    ],
)
def test_malformed_or_missing_verdict_fails_with_actionable_error(
    verdict: str | None, tmp_path: Path
) -> None:
    result = gate_on_verdict(tmp_path, verdict=verdict)
    assert result.returncode != 0
    assert "::error::The sealed review verdict is not a JSON object" in result.stderr


@pytest.mark.parametrize("status", ["approved", "rejected"])
def test_gate_handles_large_verdict_file_above_env_limit(
    status: str, tmp_path: Path
) -> None:
    """Reading the verdict from disk handles verdicts well past 131,072 bytes."""
    verdict = {
        "runToken": RUN_TOKEN,
        "sealed": True,
        "terminalStatus": status,
        "findings": [{"id": f"F-{i}", "detail": "d" * 200} for i in range(1000)],
    }
    raw = json.dumps(verdict)
    assert len(raw.encode("utf-8")) > 150_000
    result = gate_on_verdict(tmp_path, verdict=raw, reviewed_head=HEAD_SHA)
    assert (result.returncode == 0) is (status == "approved"), result.stderr


def test_resolve_sealed_review_run_writes_verdict_file_and_outputs(
    tmp_path: Path,
) -> None:
    journal = make_verdict(
        terminal_status="rejected",
        blocking=[make_finding(1, body="defect")],
        extra_fields={
            "headCommit": HEAD_SHA,
            "scope": f"{BASE_SHA}..{HEAD_SHA}",
            "extraMetadata": {"preserved": True},
        },
    ) | {
        "events": [
            {
                "type": "sh.spx.verify.run-context",
                "data": {"headCommit": HEAD_SHA, "scope": f"{BASE_SHA}..{HEAD_SHA}"},
            }
        ],
    }
    resolved = resolve_run(tmp_path, journal, run_attempt="3")
    assert resolved.process.returncode == 0, resolved.process.stderr
    assert resolved.outputs.keys() == {
        "scope",
        "run_attempt",
        "verdict_artifact",
        "reviewed_head",
    }
    assert resolved.outputs["scope"] == f"{BASE_SHA}..{HEAD_SHA}"
    assert resolved.outputs["run_attempt"] == "3"
    assert resolved.outputs["reviewed_head"] == HEAD_SHA
    assert resolved.outputs["verdict_artifact"]
    assert resolved.verdict_file.exists()
    expected_verdict = {k: v for k, v in journal.items() if k != "events"}
    assert json.loads(resolved.verdict_file.read_text(encoding="utf-8")) == expected_verdict


def test_resolve_gives_different_artifact_names_across_two_runs(
    tmp_path: Path,
) -> None:
    """Two runs over the same input assign different artifact names."""
    journal = make_verdict(terminal_status="approved")
    first = resolve_run(tmp_path / "first", journal)
    second = resolve_run(tmp_path / "second", journal)
    assert first.process.returncode == 0, first.process.stderr
    assert second.process.returncode == 0, second.process.stderr
    assert first.outputs["verdict_artifact"]
    assert second.outputs["verdict_artifact"]
    assert first.outputs["verdict_artifact"] != second.outputs["verdict_artifact"]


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
    resolved = resolve_run(tmp_path, journal)
    assert resolved.process.returncode == 0, resolved.process.stderr
    assert resolved.outputs["reviewed_head"] == STALE_SHA
    assert (
        json.loads(resolved.verdict_file.read_text(encoding="utf-8"))["terminalStatus"]
        == "approved"
    )


def test_resolve_sealed_review_run_emits_empty_reviewed_head_when_absent(
    tmp_path: Path,
) -> None:
    journal = {
        "runToken": RUN_TOKEN,
        "sealed": True,
        "terminalStatus": "approved",
        "events": [{"type": "sh.spx.verify.run-started", "data": {}}],
    }
    resolved = resolve_run(tmp_path, journal)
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
    resolved = resolve_run(tmp_path, journal)
    assert resolved.process.returncode == 0, resolved.process.stderr
    assert resolved.outputs["reviewed_head"] == HEAD_SHA


@pytest.mark.parametrize("place", ["event", "journal"])
@pytest.mark.parametrize("head", [HEAD_SHA, f"{HEAD_SHA}\n", f" {HEAD_SHA} "])
def test_head_is_handed_on_whole(head: str, place: str, tmp_path: Path) -> None:
    """What stands at the ends of the head stays, so the gate can refuse it."""
    event = {"type": "sh.spx.verify.run-context", "data": {"headCommit": head}}
    named = {"events": [event]} if place == "event" else {"headCommit": head}
    resolved = resolve_run(tmp_path, APPROVED | named)
    assert resolved.process.returncode == 0, resolved.process.stderr
    assert resolved.outputs["reviewed_head"] == head


@pytest.mark.parametrize("place", ["event", "journal"])
@pytest.mark.parametrize(
    "head",
    ["a\u0000b", f"{HEAD_SHA}\u0000", f"\u0000{HEAD_SHA}"],
    ids=["middle-nul", "trailing-nul", "leading-nul"],
)
def test_resolve_rejects_reviewed_head_holding_nul(
    head: str, place: str, tmp_path: Path
) -> None:
    """A reviewed head holding a NUL byte fails and writes no output or verdict file."""
    event = {"type": "sh.spx.verify.run-context", "data": {"headCommit": head}}
    named = {"events": [event]} if place == "event" else {"headCommit": head}
    resolved = resolve_run(tmp_path, APPROVED | named)
    assert resolved.process.returncode != 0
    [error] = [line for line in resolved.process.stdout.splitlines() if line.strip()]
    assert error.startswith("::error::")
    assert "NUL" in error
    assert resolved.outputs == {}
    assert not resolved.verdict_file.exists()


def test_head_of_the_run_context_goes_before_that_of_the_journal(
    tmp_path: Path,
) -> None:
    """The commit the run was started on counts."""
    event = {"type": "sh.spx.verify.run-context", "data": {"headCommit": STALE_SHA}}
    journal = APPROVED | {"headCommit": HEAD_SHA, "events": [event]}
    resolved = resolve_run(tmp_path, journal)
    assert resolved.process.returncode == 0, resolved.process.stderr
    assert resolved.outputs["reviewed_head"] == STALE_SHA


@pytest.mark.parametrize(
    ("contexts", "expected"),
    [
        ([{"headCommit": STALE_SHA}, {"headCommit": HEAD_SHA}], STALE_SHA),
        ([{"scope": "base..head"}, {"headCommit": STALE_SHA}], STALE_SHA),
        (
            [{"headCommit": None}, {"headCommit": STALE_SHA}, {"headCommit": HEAD_SHA}],
            STALE_SHA,
        ),
        ([{"headCommit": ""}, {"headCommit": STALE_SHA}], STALE_SHA),
        ([{"headCommit": False}, {"headCommit": STALE_SHA}], STALE_SHA),
        ([{"headCommit": True}, {"headCommit": STALE_SHA}], STALE_SHA),
        ([{"headCommit": 123}, {"headCommit": STALE_SHA}], STALE_SHA),
        ([{"headCommit": []}, {"headCommit": STALE_SHA}], STALE_SHA),
        ([{"headCommit": {}}, {"headCommit": STALE_SHA}], STALE_SHA),
        ([{"headCommit": ""}], HEAD_SHA),
        ([{"headCommit": False}], HEAD_SHA),
        ([{"headCommit": 0}], HEAD_SHA),
    ],
    ids=[
        "two-heads",
        "first-names-none",
        "first-is-null",
        "first-is-empty",
        "first-is-false",
        "first-is-true",
        "first-is-number",
        "first-is-array",
        "first-is-object",
        "only-empty-falls-back-to-journal",
        "only-false-falls-back-to-journal",
        "only-zero-falls-back-to-journal",
    ],
)
def test_first_run_context_that_names_a_head_counts(
    contexts: list[dict[str, object]], expected: str, tmp_path: Path
) -> None:
    """An empty or non-string head names none; the first string context head counts, else the journal."""
    events = [{"type": "sh.spx.verify.run-context", "data": data} for data in contexts]
    journal = APPROVED | {"headCommit": HEAD_SHA, "events": events}
    resolved = resolve_run(tmp_path, journal)
    assert resolved.process.returncode == 0, resolved.process.stderr
    assert resolved.outputs["reviewed_head"] == expected


@pytest.mark.parametrize("bad_head", ["", None, False, True, 0, 123, [], {}], ids=repr)
def test_non_string_or_empty_journal_head_names_none(
    bad_head: object, tmp_path: Path
) -> None:
    """A top-level `headCommit` that is empty or not a string emits an empty reviewed head."""
    journal = APPROVED | {"headCommit": bad_head, "events": []}
    resolved = resolve_run(tmp_path, journal)
    assert resolved.process.returncode == 0, resolved.process.stderr
    assert resolved.outputs["reviewed_head"] == ""


def test_head_of_the_journal_writes_no_other_output(tmp_path: Path) -> None:
    """The head is data of the run and cannot overwrite another output."""
    forged = f"{HEAD_SHA}\nrun_attempt=99"
    journal = {
        "runToken": RUN_TOKEN,
        "sealed": True,
        "terminalStatus": "rejected",
        "events": [
            {"type": "sh.spx.verify.run-context", "data": {"headCommit": forged}}
        ],
    }
    resolved = resolve_run(tmp_path, journal, run_attempt="2")
    assert resolved.process.returncode == 0, resolved.process.stderr
    assert resolved.outputs["run_attempt"] == "2"
    assert resolved.outputs["reviewed_head"] == forged


def test_resolve_takes_the_last_run_token_the_agent_printed(tmp_path: Path) -> None:
    """The command reports its token at the end, after any token named before."""
    journal = {"runToken": RUN_TOKEN, "sealed": True, "terminalStatus": "approved"}
    resolved = resolve_run(
        tmp_path, journal, f"Earlier run {OTHER_TOKEN}\nRun token: {RUN_TOKEN}\n"
    )
    assert resolved.process.returncode == 0, resolved.process.stderr
    assert (
        json.loads(resolved.verdict_file.read_text(encoding="utf-8"))["runToken"]
        == RUN_TOKEN
    )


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
    """Only a run that `spx` renders as sealed writes an output or verdict file."""
    resolved = resolve_run(tmp_path, journal, agent_output)
    assert resolved.process.returncode != 0
    [error] = [line for line in resolved.process.stdout.splitlines() if line.strip()]
    assert error.startswith("::error::")
    assert message in error
    assert resolved.outputs == {}
    assert not resolved.verdict_file.exists()


def test_gate_sanitizes_workflow_command_injection_in_error_output(
    tmp_path: Path,
) -> None:
    verdict = json.dumps(
        {
            "runToken": f"{RUN_TOKEN}%0A::debug::x\n::add-mask::secret",
            "terminalStatus": "rejected\r\n::warning::injected",
            "sealed": True,
        }
    )
    result = gate_on_verdict(tmp_path, verdict=verdict, reviewed_head=HEAD_SHA)
    assert result.returncode != 0
    lines = [line for line in result.stderr.splitlines() if line.strip()]
    assert len(lines) == 1
    assert lines[0].startswith("::error::")
    assert "%250A::debug::x%0A::add-mask::secret" in lines[0]
    assert "%0D%0A::warning::injected" in lines[0]


@pytest.mark.parametrize("status", ["approved", "rejected"])
@pytest.mark.parametrize("reviewed_head", [HEAD_SHA, STALE_SHA], ids=["head", "stale"])
@pytest.mark.parametrize("named", [HEAD_SHA, STALE_SHA, None], ids=["h", "s", "none"])
def test_every_combination_of_status_and_heads(
    status: str, reviewed_head: str, named: str | None, tmp_path: Path
) -> None:
    """The head of the run counts, whatever head the verdict itself names."""
    verdict: dict[str, object] = {"runToken": RUN_TOKEN, "terminalStatus": status}
    if named:
        verdict["headCommit"] = named

    result = gate_on_verdict(
        tmp_path, verdict=json.dumps(verdict), reviewed_head=reviewed_head
    )

    passes = status == "approved" and reviewed_head == HEAD_SHA
    assert (result.returncode == 0) is passes, result.stderr
    assert ("::error::" in result.stderr) is not passes


@pytest.mark.parametrize(
    "agent_output",
    [
        RUN_TOKEN,
        f"`{RUN_TOKEN}`\n",
        f"token={RUN_TOKEN}.\n",
        f"{OTHER_TOKEN} {RUN_TOKEN}\n",
        f"{OTHER_TOKEN}\n{RUN_TOKEN}\nDone.\n",
        f"\x1b[1m{RUN_TOKEN}\x1b[0m\r\n",
        f"binary\x00prefix\n{RUN_TOKEN}\n",
    ],
    ids=[
        "alone",
        "code-span",
        "in-a-sentence",
        "same-line",
        "not-last-line",
        "colored",
        "after-nul",
    ],
)
def test_token_is_found_wherever_the_agent_prints_it(
    agent_output: str, tmp_path: Path
) -> None:
    resolved = resolve_run(tmp_path, {"runToken": RUN_TOKEN} | APPROVED, agent_output)
    assert resolved.process.returncode == 0, resolved.process.stdout
    assert (
        json.loads(resolved.verdict_file.read_text(encoding="utf-8"))["runToken"]
        == RUN_TOKEN
    )


@pytest.mark.parametrize(
    "field", ["runToken", "terminalStatus", "headCommit", "scope", "head"]
)
def test_no_field_of_the_verdict_starts_a_line_of_the_error(
    field: str, tmp_path: Path
) -> None:
    """Line breaks, carriage returns and percent signs of each value are escaped."""
    forged = "x\n::warning::a\r::notice::b\n::debug::c%0A%0D"
    escaped = "x%0A::warning::a%0D::notice::b%0A::debug::c%250A%250D"
    verdict = {"runToken": RUN_TOKEN, "terminalStatus": "rejected"}
    if field in ("runToken", "terminalStatus", "headCommit"):
        verdict[field] = forged
    result = gate_on_verdict(
        tmp_path,
        verdict=json.dumps(verdict),
        scope=forged if field == "scope" else "base..head",
        reviewed_head={"head": forged, "headCommit": ""}.get(field, HEAD_SHA),
    )
    assert result.returncode != 0
    [error] = result.stderr.splitlines()
    assert error.startswith("::error::")
    assert escaped in error


@pytest.mark.parametrize("reviewed_head", ["", HEAD_SHA], ids=["missing", "other"])
def test_pull_request_head_starts_no_line_of_the_error(
    reviewed_head: str, tmp_path: Path
) -> None:
    """Both errors that show this head escape it."""
    result = gate_on_verdict(
        tmp_path,
        verdict=json.dumps(APPROVED),
        head_ref="x\n::warning::a\r::notice::b%0A",
        reviewed_head=reviewed_head,
    )
    assert result.returncode != 0
    [error] = result.stderr.splitlines()
    assert error.startswith("::error::")
    assert "x%0A::warning::a%0D::notice::b%250A" in error


@pytest.mark.parametrize("sign", ["x", "\u00e9"], ids=["one-byte", "two-bytes"])
@pytest.mark.parametrize("size", [60_000, 60_001, 100_000, 150_000])
def test_verdict_keeps_findings_regardless_of_size(
    size: int, sign: str, tmp_path: Path
) -> None:
    """Large verdicts keep every finding unchanged in the verdict file."""
    journal = journal_of_size(size, sign)
    log = [{"type": "sh.spx.verify.finding", "data": {"text": "x" * 70_000}}]
    resolved = resolve_run(tmp_path, journal | {"events": log})
    assert resolved.process.returncode == 0, resolved.process.stderr
    assert "verdict" not in resolved.outputs
    verdict = json.loads(resolved.verdict_file.read_text(encoding="utf-8"))
    assert "findingsOmitted" not in verdict
    assert verdict == journal


def test_gate_sanitizes_trailing_line_breaks_in_run_token(tmp_path: Path) -> None:
    """Trailing line breaks on runToken are preserved and escaped in the error line."""
    verdict = json.dumps(
        {
            "runToken": f"{RUN_TOKEN}\r\n",
            "terminalStatus": "rejected",
            "sealed": True,
        }
    )
    result = gate_on_verdict(tmp_path, verdict=verdict, reviewed_head=HEAD_SHA)
    assert result.returncode != 0
    [error] = result.stderr.splitlines()
    assert error.startswith("::error::")
    assert f"{RUN_TOKEN}%0D%0A" in error


@pytest.mark.parametrize("status", ["rejected", "approved", "inconclusive"])
def test_verdict_keeps_many_findings_whatever_its_terminal_status(
    status: str, tmp_path: Path
) -> None:
    """Every finding stays intact in the verdict file regardless of count or status."""
    journal = make_verdict(
        terminal_status=status,
        blocking=[make_finding(i + 1, body="b" * 160) for i in range(350)],
        debt=[make_finding(400 + i, disposition="DEBT", body="d" * 160) for i in range(350)],
        stale=[make_finding(800 + i, disposition="STALE", body="s" * 160) for i in range(350)],
    )
    log = [{"type": "sh.spx.verify.run-context", "data": {"headCommit": HEAD_SHA}}]
    resolved = resolve_run(tmp_path, journal | {"events": log})
    assert resolved.process.returncode == 0, resolved.process.stderr
    assert "verdict" not in resolved.outputs
    verdict = json.loads(resolved.verdict_file.read_text(encoding="utf-8"))
    assert "findingsOmitted" not in verdict
    assert verdict == journal
    assert resolved.outputs["reviewed_head"] == HEAD_SHA
