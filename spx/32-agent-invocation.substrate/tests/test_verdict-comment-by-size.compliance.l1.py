"""Compliance evidence: `Post review verdict to the pull request` sizes comments openly."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from gh_actions_testing.generators.review_journals import (
    BASE_SHA,
    HEAD_SHA,
    PR_152_VERDICT,
    RUN_TOKEN,
    make_finding,
    make_verdict,
)
from gh_actions_testing.harnesses.review_run import post_verdict_comment

COMMENT_LIMIT = 65_536
FENCE_RE = re.compile(r"```json\n(.*?)\n```", re.DOTALL)


def _extract_json_block(body: str) -> tuple[str, dict[str, object]]:
    match = FENCE_RE.search(body)
    assert match is not None, f"missing json block in comment:\n{body[:400]}"
    return match.group(1), json.loads(match.group(1))


def _total_findings(verdict: dict[str, object]) -> int:
    findings = verdict.get("findings")
    assert isinstance(findings, dict)
    return sum(len(items) for items in findings.values())


def test_real_pr_152_verdict_posts_once_with_exact_gh_args_and_token(
    tmp_path: Path,
) -> None:
    """A real `spx` verdict posts once, verbatim as formatted JSON, with exact args and token."""
    posted = post_verdict_comment(
        tmp_path,
        verdict=PR_152_VERDICT,
        run_attempt="2",
        repository="outcomeeng/gh-actions",
        pr_number="152",
        token="sink-secret-token",
    )

    assert posted.process.returncode == 0, posted.process.stderr
    assert len(posted.calls) == 1
    call = posted.calls[0]
    assert call.args[:6] == [
        "pr",
        "comment",
        "152",
        "--repo",
        "outcomeeng/gh-actions",
        "--body-file",
    ]
    assert len(call.args) == 7
    assert call.token == "sink-secret-token"
    assert call.body is not None
    assert len(call.body) <= COMMENT_LIMIT
    assert "Findings shown:" not in call.body
    assert "omitted" not in call.body.lower()
    assert (
        "https://github.com/outcomeeng/gh-actions/actions/runs/987654321/attempts/2"
        in call.body
    )
    raw_block, parsed = _extract_json_block(call.body)
    assert parsed == PR_152_VERDICT
    assert "\n  " in raw_block


def test_verdict_without_findings_field_posts_whole(tmp_path: Path) -> None:
    """Missing `findings` stays allowed."""
    verdict = {
        "runToken": RUN_TOKEN,
        "sealed": True,
        "terminalStatus": "approved",
        "findingCount": 0,
    }
    posted = post_verdict_comment(tmp_path, verdict=verdict)
    assert posted.process.returncode == 0, posted.process.stderr
    assert len(posted.calls) == 1
    assert posted.body is not None
    assert "Findings shown:" not in posted.body
    _, parsed = _extract_json_block(posted.body)
    assert parsed == verdict


@pytest.mark.parametrize(
    "char", ["x", "\u00e9", "\u2603", "\U0001f680"], ids=["1b", "2b", "3b", "4b"]
)
def test_exact_65536_char_comment_posts_whole_and_65537_cuts_openly(
    char: str, tmp_path: Path
) -> None:
    """The cut happens strictly above 65,536 characters, measured in UTF-8 characters."""
    base = make_verdict(
        blocking=[make_finding(1, body="")],
        debt=[make_finding(2, disposition="DEBT", body="tail")],
    )
    probe = post_verdict_comment(tmp_path / "probe", verdict=base)
    assert probe.process.returncode == 0, probe.process.stderr
    assert probe.body is not None
    pad = COMMENT_LIMIT - len(probe.body)
    assert pad > 0

    exact = make_verdict(
        blocking=[make_finding(1, body=char * pad)],
        debt=[make_finding(2, disposition="DEBT", body="tail")],
    )
    at_limit = post_verdict_comment(tmp_path / "exact", verdict=exact)
    assert at_limit.process.returncode == 0, at_limit.process.stderr
    assert len(at_limit.calls) == 1
    assert at_limit.body is not None
    assert len(at_limit.body) == COMMENT_LIMIT
    assert "Findings shown:" not in at_limit.body
    _, parsed_exact = _extract_json_block(at_limit.body)
    assert parsed_exact == exact

    over = make_verdict(
        blocking=[make_finding(1, body=char * (pad + 1))],
        debt=[make_finding(2, disposition="DEBT", body="tail")],
    )
    over_limit = post_verdict_comment(tmp_path / "over", verdict=over)
    assert over_limit.process.returncode == 0, over_limit.process.stderr
    assert len(over_limit.calls) == 1
    assert over_limit.body is not None
    assert len(over_limit.body) <= COMMENT_LIMIT
    assert "Findings shown: 0 of 2" in over_limit.body or "Findings shown: 1 of 2" in over_limit.body
    assert over_limit.body.index("Findings shown:") < over_limit.body.index("```json")
    _, parsed_over = _extract_json_block(over_limit.body)
    assert parsed_over["runToken"] == RUN_TOKEN
    assert parsed_over["terminalStatus"] == "rejected"
    assert _total_findings(parsed_over) < 2


def test_long_verdict_cuts_near_65536_with_minimum_omitted_and_keeps_other_fields(
    tmp_path: Path,
) -> None:
    """Omitting findings keeps the longest prefix fitting <= 65,536 chars (> 64,000)."""
    debt = [
        make_finding(index + 1, disposition="DEBT", body=f"debt-{index:02d}-" + "d" * 800)
        for index in range(70)
    ]
    verdict = make_verdict(
        debt=debt,
        extra_fields={
            "scope": f"{BASE_SHA}..{HEAD_SHA}",
            "metadata": {"keep": "verbatim", "nested": [1, 2, 3]},
        },
    )
    posted = post_verdict_comment(tmp_path / "cut", verdict=verdict, run_attempt="1")

    assert posted.process.returncode == 0, posted.process.stderr
    assert len(posted.calls) == 1
    assert posted.body is not None
    assert 64_000 < len(posted.body) <= COMMENT_LIMIT
    _, parsed = _extract_json_block(posted.body)
    shown = _total_findings(parsed)
    assert 0 < shown < len(debt)
    assert parsed["findings"]["debt"] == debt[:shown]
    for key in (
        "runToken",
        "findingCount",
        "findingCounts",
        "sealed",
        "terminalStatus",
        "scope",
        "metadata",
    ):
        assert parsed[key] == verdict[key]
    notice = f"Findings shown: {shown} of {len(debt)}"
    assert notice in posted.body
    assert posted.body.index(notice) < posted.body.index("```json")

    # Adding one more finding must exceed 65,536 characters (proving minimal cut).
    next_verdict = dict(verdict)
    next_verdict["findings"] = dict(verdict["findings"]) | {"debt": debt[: shown + 1]}
    next_prefix = json.dumps(next_verdict, indent=2)
    header_len = posted.body.index("```json") + len("```json\n") + len("\n```\n")
    assert header_len + len(next_prefix) > COMMENT_LIMIT


def test_findings_are_dropped_from_end_against_verdict_order_with_blocking_last(
    tmp_path: Path,
) -> None:
    """Findings drop from list ends in reverse of the verdict's key order, with `blocking` last."""

    def make_group(prefix: str, disposition: str, count: int, seq_start: int):
        return [
            make_finding(
                seq_start + i,
                disposition=disposition,
                body=f"{prefix}-{i}-" + "k" * 5000,
            )
            for i in range(count)
        ]

    blocking = make_group("blk", "BLOCKING", 3, 1)
    debt = make_group("dbt", "DEBT", 3, 10)
    filed = make_group("fld", "FILED", 3, 20)
    stale = make_group("stl", "STALE", 3, 30)
    custom = make_group("oth", "OTHER", 3, 40)

    # Case A: standard order blocking, debt, filed, stale, other -> drops other, then stale.
    verdict_a = make_verdict(
        blocking=blocking,
        debt=debt,
        filed=filed,
        stale=stale,
        extra_groups={"other": custom},
    )
    posted_a = post_verdict_comment(tmp_path / "case-a", verdict=verdict_a)
    assert posted_a.process.returncode == 0, posted_a.process.stderr
    assert posted_a.body is not None
    assert len(posted_a.body) <= COMMENT_LIMIT
    _, parsed_a = _extract_json_block(posted_a.body)
    fa = parsed_a["findings"]
    assert fa["other"] == []
    assert fa["blocking"] == blocking
    assert fa["debt"] == debt
    assert fa["filed"] == filed
    assert 0 < len(fa["stale"]) < len(stale)
    assert fa["stale"] == stale[: len(fa["stale"])]
    assert f"Findings shown: {_total_findings(parsed_a)} of 15" in posted_a.body

    # Case B: custom key order alpha, blocking, beta, gamma -> drops gamma first, then beta,
    # keeping alpha and blocking intact.
    alpha = make_group("alp", "ALPHA", 4, 1)
    blk_mid = make_group("blk", "BLOCKING", 4, 10)
    beta = make_group("bet", "BETA", 4, 20)
    gamma = make_group("gam", "GAMMA", 3, 30)
    verdict_b = {
        "runToken": RUN_TOKEN,
        "sealed": True,
        "terminalStatus": "rejected",
        "findingCount": 15,
        "findings": {
            "alpha": alpha,
            "blocking": blk_mid,
            "beta": beta,
            "gamma": gamma,
        },
    }
    posted_b = post_verdict_comment(tmp_path / "case-b", verdict=verdict_b)
    assert posted_b.process.returncode == 0, posted_b.process.stderr
    assert posted_b.body is not None
    assert len(posted_b.body) <= COMMENT_LIMIT
    _, parsed_b = _extract_json_block(posted_b.body)
    fb = parsed_b["findings"]
    assert fb["gamma"] == []
    assert fb["alpha"] == alpha
    assert fb["blocking"] == blk_mid
    assert 0 < len(fb["beta"]) < len(beta)
    assert fb["beta"] == beta[: len(fb["beta"])]
    assert f"Findings shown: {_total_findings(parsed_b)} of 15" in posted_b.body

    # Case C: blocking alone exceeds the limit while non-blocking lists exist ->
    # every non-blocking list is emptied first and blocking keeps a non-empty prefix.
    many_blocking = make_group("blk", "BLOCKING", 15, 1)
    verdict_c = make_verdict(
        blocking=many_blocking,
        debt=make_group("dbt", "DEBT", 1, 20),
        filed=make_group("fld", "FILED", 1, 30),
        stale=make_group("stl", "STALE", 1, 40),
        extra_groups={"other": make_group("oth", "OTHER", 1, 50)},
    )
    posted_c = post_verdict_comment(tmp_path / "case-c", verdict=verdict_c)
    assert posted_c.process.returncode == 0, posted_c.process.stderr
    assert posted_c.body is not None
    assert len(posted_c.body) <= COMMENT_LIMIT
    _, parsed_c = _extract_json_block(posted_c.body)
    fc = parsed_c["findings"]
    for key in ("debt", "filed", "stale", "other"):
        assert fc[key] == []
    assert 0 < len(fc["blocking"]) < len(many_blocking)
    assert fc["blocking"] == many_blocking[: len(fc["blocking"])]
    assert f"Findings shown: {_total_findings(parsed_c)} of 19" in posted_c.body

    # Case D: an unknown-name list exceeds the limit while part of it still fits.
    many_custom = make_group("oth", "OTHER", 15, 1)
    verdict_d = make_verdict(
        blocking=make_group("blk", "BLOCKING", 1, 20),
        extra_groups={"notes": many_custom},
    )
    posted_d = post_verdict_comment(tmp_path / "case-d", verdict=verdict_d)
    assert posted_d.process.returncode == 0, posted_d.process.stderr
    assert posted_d.body is not None
    assert len(posted_d.body) <= COMMENT_LIMIT
    _, parsed_d = _extract_json_block(posted_d.body)
    fd = parsed_d["findings"]
    assert fd["blocking"] == verdict_d["findings"]["blocking"]
    assert 0 < len(fd["notes"]) < len(many_custom)
    assert fd["notes"] == many_custom[: len(fd["notes"])]
    assert f"Findings shown: {_total_findings(parsed_d)} of 16" in posted_d.body


@pytest.mark.parametrize("status", ["rejected", "approved"])
def test_very_large_verdict_over_150k_and_1000_findings_posts_within_limit(
    status: str, tmp_path: Path
) -> None:
    """Verdicts far past 131,072 bytes and 1,000 findings cut cleanly to <= 65,536 chars."""
    blocking = [make_finding(i + 1, body="b" * 100) for i in range(50)]
    debt = [make_finding(100 + i, disposition="DEBT", body="d" * 100) for i in range(500)]
    stale = [make_finding(700 + i, disposition="STALE", body="s" * 100) for i in range(500)]
    verdict = make_verdict(
        terminal_status=status,
        blocking=blocking,
        debt=debt,
        stale=stale,
    )
    assert len(json.dumps(verdict).encode("utf-8")) > 150_000

    posted = post_verdict_comment(tmp_path, verdict=verdict)

    assert posted.process.returncode == 0, posted.process.stderr
    assert len(posted.calls) == 1
    assert posted.body is not None
    assert len(posted.body) <= COMMENT_LIMIT
    _, parsed = _extract_json_block(posted.body)
    shown = _total_findings(parsed)
    assert 50 < shown < 1050
    assert parsed["findings"]["blocking"] == blocking
    assert parsed["findings"]["debt"] == debt[: len(parsed["findings"]["debt"])]
    assert parsed["findings"]["stale"] == stale[: len(parsed["findings"]["stale"])]
    assert f"Findings shown: {shown} of 1050" in posted.body


def test_single_oversized_finding_keeps_verdict_object_with_zero_findings(
    tmp_path: Path,
) -> None:
    """When one finding alone exceeds the limit, the rest of the verdict still posts as JSON."""
    verdict = make_verdict(
        blocking=[make_finding(1, body="x" * 70_000)],
        extra_fields={"summary": "kept verbatim"},
    )
    posted = post_verdict_comment(tmp_path, verdict=verdict)

    assert posted.process.returncode == 0, posted.process.stderr
    assert posted.body is not None
    assert len(posted.body) <= COMMENT_LIMIT
    assert "Findings shown: 0 of 1" in posted.body
    _, parsed = _extract_json_block(posted.body)
    expected = dict(verdict)
    expected["findings"] = {"blocking": [], "debt": [], "filed": [], "stale": []}
    assert parsed == expected


@pytest.mark.parametrize("finding_count", [0, 5], ids=["no-findings", "five-findings"])
def test_verdict_too_large_even_without_findings_posts_smallest_comment(
    finding_count: int, tmp_path: Path
) -> None:
    """When even a findings-free verdict cannot fit, status, run token, and 0 of N still post."""
    blocking = [make_finding(i + 1) for i in range(finding_count)]
    verdict = make_verdict(
        blocking=blocking,
        extra_fields={"oversizedField": "y" * 70_000},
    )

    posted = post_verdict_comment(tmp_path, verdict=verdict, run_attempt="4")

    assert posted.process.returncode == 0, posted.process.stderr
    assert len(posted.calls) == 1
    assert posted.body is not None
    assert len(posted.body) <= COMMENT_LIMIT
    assert "```json" not in posted.body
    assert "**rejected**" in posted.body
    assert f"`{RUN_TOKEN}`" in posted.body
    assert f"Findings shown: 0 of {finding_count}" in posted.body
    assert (
        "https://github.com/outcomeeng/example/actions/runs/987654321/attempts/4"
        in posted.body
    )


@pytest.mark.parametrize("mode", ["whole", "cut", "smallest"])
def test_comment_links_to_the_review_attempt_not_the_posting_attempt(
    mode: str, tmp_path: Path
) -> None:
    """On a re-run of post-verdict (attempt 3), every comment links to review attempt 1."""
    if mode == "whole":
        verdict = make_verdict(terminal_status="approved")
    elif mode == "cut":
        verdict = make_verdict(
            blocking=[make_finding(i + 1, body="d" * 10_000) for i in range(10)]
        )
    else:
        verdict = make_verdict(
            blocking=[make_finding(1)],
            extra_fields={"oversized": "z" * 70_000},
        )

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


def test_200_char_status_and_token_are_accepted(tmp_path: Path) -> None:
    verdict = make_verdict(
        terminal_status="a" * 200,
        run_token="0" * 200,
    )
    posted = post_verdict_comment(tmp_path, verdict=verdict)
    assert posted.process.returncode == 0, posted.process.stderr
    assert len(posted.calls) == 1


@pytest.mark.parametrize(
    "verdict",
    [
        None,
        "not-json",
        f'{{"runToken": "{RUN_TOKEN}", "terminalStatus": "approved\\u0000"}}',
        f'{{"runToken": "{RUN_TOKEN}", "terminalStatus": "approved\\n"}}',
        f'{{"runToken": "{RUN_TOKEN}\\n", "terminalStatus": "approved"}}',
        '{"runToken": "bad token!", "terminalStatus": "approved"}',
        '{"runToken": "2026-01-02_deadbeeg", "terminalStatus": "approved"}',
        '{"runToken": "2026-01-02_DEADBEEF", "terminalStatus": "approved"}',
        '{"runToken": "", "terminalStatus": "approved"}',
        f'{{"runToken": "{"0" * 201}", "terminalStatus": "approved"}}',
        f'{{"runToken": "{RUN_TOKEN}", "terminalStatus": "BAD"}}',
        f'{{"runToken": "{RUN_TOKEN}", "terminalStatus": "approved1"}}',
        f'{{"runToken": "{RUN_TOKEN}", "terminalStatus": "approved_1"}}',
        f'{{"runToken": "{RUN_TOKEN}", "terminalStatus": ""}}',
        f'{{"runToken": "{RUN_TOKEN}", "terminalStatus": "{"a" * 201}"}}',
        f'{{"runToken": "{RUN_TOKEN}", "terminalStatus": "rejected", "findings": []}}',
        f'{{"runToken": "{RUN_TOKEN}", "terminalStatus": "rejected", "findings": null}}',
        f'{{"runToken": "{RUN_TOKEN}", "terminalStatus": "rejected", "findings": "bad"}}',
        f'{{"runToken": "{RUN_TOKEN}", "terminalStatus": "rejected", "findings": {{"blocking": "not-a-list"}}}}',
    ],
    ids=[
        "missing",
        "not-json",
        "nul-status",
        "newline-status",
        "newline-token",
        "bad-token",
        "non-hex-token",
        "uppercase-token",
        "empty-token",
        "201-char-token",
        "uppercase-status",
        "digit-status",
        "underscore-digit-status",
        "empty-status",
        "201-char-status",
        "findings-list",
        "findings-null",
        "findings-string",
        "findings-non-list-value",
    ],
)
def test_invalid_or_missing_verdict_file_fails_without_posting(
    verdict: str | None, tmp_path: Path
) -> None:
    posted = post_verdict_comment(tmp_path, verdict=verdict)
    assert posted.process.returncode != 0
    assert "::error::" in posted.process.stdout
    assert posted.calls == []


def test_gh_pr_comment_failure_fails_the_step(tmp_path: Path) -> None:
    verdict = make_verdict(terminal_status="approved")
    posted = post_verdict_comment(tmp_path, verdict=verdict, gh_exit_code=1)
    assert posted.process.returncode != 0
    assert len(posted.calls) == 1
