"""Compliance evidence: `Post review verdict to the pull request` sizes comments openly."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from gh_actions_testing.generators.review_journals import (
    BASE_SHA,
    HEAD_SHA,
    RUN_TOKEN,
)
from gh_actions_testing.harnesses.review_run import post_verdict_comment

COMMENT_LIMIT = 65_536
FENCE_RE = re.compile(r"```json\n(.*?)\n```", re.DOTALL)


def _extract_json_block(body: str) -> tuple[str, dict[str, object]]:
    match = FENCE_RE.search(body)
    assert match is not None, f"missing json block in comment:\n{body[:400]}"
    return match.group(1), json.loads(match.group(1))


def test_whole_verdict_is_posted_as_formatted_json_without_omission_notice(
    tmp_path: Path,
) -> None:
    verdict = {
        "runToken": RUN_TOKEN,
        "sealed": True,
        "terminalStatus": "rejected",
        "extra": {"note": "kept"},
        "findings": [{"id": "F-1", "detail": "one"}, {"id": "F-2", "detail": "two"}],
    }
    posted = post_verdict_comment(tmp_path, verdict=verdict, run_attempt="2")

    assert posted.process.returncode == 0, posted.process.stderr
    assert posted.body is not None
    assert len(posted.body) <= COMMENT_LIMIT
    assert "Findings shown:" not in posted.body
    assert "omitted" not in posted.body.lower()
    assert "https://github.com/outcomeeng/example/actions/runs/987654321/attempts/2" in posted.body
    raw_block, parsed = _extract_json_block(posted.body)
    assert parsed == verdict
    # Formatted JSON has indentation and multiple lines.
    assert "\n  " in raw_block


@pytest.mark.parametrize("char", ["x", "\u00e9"], ids=["ascii", "two-byte-utf8"])
def test_exact_65536_char_comment_posts_whole_and_65537_cuts_openly(
    char: str, tmp_path: Path
) -> None:
    """The cut happens strictly above 65,536 characters, measured in characters."""
    base = {
        "runToken": RUN_TOKEN,
        "sealed": True,
        "terminalStatus": "rejected",
        "findings": [{"id": "F-1", "detail": ""}, {"id": "F-2", "detail": "tail"}],
    }
    probe = post_verdict_comment(tmp_path / "probe", verdict=base)
    assert probe.process.returncode == 0, probe.process.stderr
    assert probe.body is not None
    pad = COMMENT_LIMIT - len(probe.body)
    assert pad > 0

    exact = {
        **base,
        "findings": [
            {"id": "F-1", "detail": char * pad},
            {"id": "F-2", "detail": "tail"},
        ],
    }
    at_limit = post_verdict_comment(tmp_path / "exact", verdict=exact)
    assert at_limit.process.returncode == 0, at_limit.process.stderr
    assert at_limit.body is not None
    assert len(at_limit.body) == COMMENT_LIMIT
    assert "Findings shown:" not in at_limit.body
    _, parsed_exact = _extract_json_block(at_limit.body)
    assert parsed_exact == exact

    over = {
        **base,
        "findings": [
            {"id": "F-1", "detail": char * (pad + 1)},
            {"id": "F-2", "detail": "tail"},
        ],
    }
    over_limit = post_verdict_comment(tmp_path / "over", verdict=over)
    assert over_limit.process.returncode == 0, over_limit.process.stderr
    assert over_limit.body is not None
    assert len(over_limit.body) <= COMMENT_LIMIT
    assert "Findings shown: 0 of 2" in over_limit.body or "Findings shown: 1 of 2" in over_limit.body
    assert over_limit.body.index("Findings shown:") < over_limit.body.index("```json")
    _, parsed_over = _extract_json_block(over_limit.body)
    assert parsed_over["runToken"] == RUN_TOKEN
    assert parsed_over["terminalStatus"] == "rejected"
    assert len(parsed_over["findings"]) < 2


def test_long_verdict_drops_minimum_whole_findings_from_the_end_and_keeps_other_fields(
    tmp_path: Path,
) -> None:
    """Omitting findings keeps the longest prefix that fits and preserves all other fields."""
    findings = [
        {"id": f"F-{index:02d}", "detail": f"entry-{index}-" + "d" * 6000}
        for index in range(15)
    ]
    verdict = {
        "runToken": RUN_TOKEN,
        "sealed": True,
        "terminalStatus": "rejected",
        "scope": f"{BASE_SHA}..{HEAD_SHA}",
        "metadata": {"keep": "verbatim", "nested": [1, 2, 3]},
        "findings": findings,
    }
    posted = post_verdict_comment(tmp_path / "cut", verdict=verdict, run_attempt="1")

    assert posted.process.returncode == 0, posted.process.stderr
    assert posted.body is not None
    assert len(posted.body) <= COMMENT_LIMIT
    _, parsed = _extract_json_block(posted.body)
    shown = len(parsed["findings"])
    assert 0 < shown < len(findings)
    assert parsed["findings"] == findings[:shown]
    for key in ("runToken", "sealed", "terminalStatus", "scope", "metadata"):
        assert parsed[key] == verdict[key]
    notice = f"Findings shown: {shown} of {len(findings)}"
    assert notice in posted.body
    assert posted.body.index(notice) < posted.body.index("```json")

    # Proving the cut is minimal: adding the very next finding would exceed 65,536 chars.
    next_prefix = json.dumps(verdict | {"findings": findings[: shown + 1]}, indent=2)
    header_len = posted.body.index("```json") + len("```json\n") + len("\n```\n")
    assert header_len + len(next_prefix) > COMMENT_LIMIT


@pytest.mark.parametrize("status", ["rejected", "approved"])
def test_very_large_verdict_over_150k_and_1000_findings_posts_within_limit(
    status: str, tmp_path: Path
) -> None:
    """Verdicts far past 131,072 bytes and 1,000 findings cut cleanly to <= 65,536 chars."""
    findings = [
        {"id": f"F-{index:04d}", "severity": "BLOCKING", "detail": "d" * 160}
        for index in range(1050)
    ]
    verdict = {
        "runToken": RUN_TOKEN,
        "sealed": True,
        "terminalStatus": status,
        "findings": findings,
    }
    assert len(json.dumps(verdict).encode("utf-8")) > 150_000

    posted = post_verdict_comment(tmp_path, verdict=verdict)

    assert posted.process.returncode == 0, posted.process.stderr
    assert posted.body is not None
    assert len(posted.body) <= COMMENT_LIMIT
    _, parsed = _extract_json_block(posted.body)
    shown = len(parsed["findings"])
    assert 0 < shown < 1050
    assert parsed["findings"] == findings[:shown]
    assert f"Findings shown: {shown} of 1050" in posted.body


def test_single_oversized_finding_keeps_verdict_object_with_zero_findings(
    tmp_path: Path,
) -> None:
    """When one finding alone exceeds the limit, the rest of the verdict still posts as JSON."""
    verdict = {
        "runToken": RUN_TOKEN,
        "sealed": True,
        "terminalStatus": "rejected",
        "summary": "kept verbatim",
        "findings": [{"id": "F-1", "detail": "x" * 70_000}],
    }
    posted = post_verdict_comment(tmp_path, verdict=verdict)

    assert posted.process.returncode == 0, posted.process.stderr
    assert posted.body is not None
    assert len(posted.body) <= COMMENT_LIMIT
    assert "Findings shown: 0 of 1" in posted.body
    _, parsed = _extract_json_block(posted.body)
    assert parsed == verdict | {"findings": []}


@pytest.mark.parametrize("finding_count", [0, 5], ids=["no-findings", "five-findings"])
def test_verdict_too_large_even_without_findings_posts_smallest_comment(
    finding_count: int, tmp_path: Path
) -> None:
    """When even a findings-free verdict cannot fit, status, run token, and 0 of N still post."""
    verdict: dict[str, object] = {
        "runToken": RUN_TOKEN,
        "sealed": True,
        "terminalStatus": "rejected",
        "oversizedField": "y" * 70_000,
    }
    if finding_count:
        verdict["findings"] = [{"id": f"F-{i}"} for i in range(finding_count)]

    posted = post_verdict_comment(tmp_path, verdict=verdict, run_attempt="4")

    assert posted.process.returncode == 0, posted.process.stderr
    assert posted.body is not None
    assert len(posted.body) <= COMMENT_LIMIT
    assert "```json" not in posted.body
    assert "**rejected**" in posted.body
    assert f"`{RUN_TOKEN}`" in posted.body
    assert f"Findings shown: 0 of {finding_count}" in posted.body
    assert "https://github.com/outcomeeng/example/actions/runs/987654321/attempts/4" in posted.body


@pytest.mark.parametrize("mode", ["whole", "cut", "smallest"])
def test_comment_links_to_the_review_attempt_not_the_posting_attempt(
    mode: str, tmp_path: Path
) -> None:
    """On a re-run of post-verdict (attempt 3), every comment links to review attempt 1."""
    if mode == "whole":
        verdict: dict[str, object] = {
            "runToken": RUN_TOKEN,
            "sealed": True,
            "terminalStatus": "approved",
            "findings": [],
        }
    elif mode == "cut":
        verdict = {
            "runToken": RUN_TOKEN,
            "sealed": True,
            "terminalStatus": "rejected",
            "findings": [{"id": f"F-{i}", "detail": "d" * 10_000} for i in range(10)],
        }
    else:
        verdict = {
            "runToken": RUN_TOKEN,
            "sealed": True,
            "terminalStatus": "rejected",
            "oversized": "z" * 70_000,
            "findings": [{"id": "F-1"}],
        }

    posted = post_verdict_comment(
        tmp_path,
        verdict=verdict,
        run_attempt="1",
        github_run_attempt="3",
    )

    assert posted.process.returncode == 0, posted.process.stderr
    assert posted.body is not None
    assert "/actions/runs/987654321/attempts/1" in posted.body
    assert "/attempts/3" not in posted.body


@pytest.mark.parametrize(
    "verdict",
    [
        None,
        "not-json",
        f'{{"runToken": "{RUN_TOKEN}", "terminalStatus": "approved\\u0000"}}',
        f'{{"runToken": "{RUN_TOKEN}\\n", "terminalStatus": "approved"}}',
        '{"runToken": "bad token!", "terminalStatus": "approved"}',
        '{"runToken": "2026-01-02_deadbeeg", "terminalStatus": "approved"}',
        '{"runToken": "2026-01-02_DEADBEEF", "terminalStatus": "approved"}',
        '{"runToken": "", "terminalStatus": "approved"}',
        f'{{"runToken": "{RUN_TOKEN}", "terminalStatus": "BAD"}}',
        f'{{"runToken": "{RUN_TOKEN}", "terminalStatus": "approved_1"}}',
        f'{{"runToken": "{RUN_TOKEN}", "terminalStatus": ""}}',
    ],
    ids=[
        "missing",
        "not-json",
        "nul-status",
        "newline-token",
        "bad-token",
        "non-hex-token",
        "uppercase-token",
        "empty-token",
        "uppercase-status",
        "underscore-digit-status",
        "empty-status",
    ],
)
def test_invalid_or_missing_verdict_file_fails_without_posting(
    verdict: str | None, tmp_path: Path
) -> None:
    posted = post_verdict_comment(tmp_path, verdict=verdict)
    assert posted.process.returncode != 0
    assert "::error::" in posted.process.stdout
    assert posted.body is None


def test_gh_pr_comment_failure_fails_the_step(tmp_path: Path) -> None:
    verdict = {
        "runToken": RUN_TOKEN,
        "sealed": True,
        "terminalStatus": "approved",
        "findings": [],
    }
    posted = post_verdict_comment(tmp_path, verdict=verdict, gh_exit_code=1)
    assert posted.process.returncode != 0
