"""Compliance evidence: `Check verdict for credentials` blocks any leaked agent credential."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from gh_actions_testing.generators.review_journals import (
    APPROVED,
    PR_152_VERDICT,
    RUN_TOKEN,
    make_finding,
    make_verdict,
)
from gh_actions_testing.harnesses.review_run import (
    check_verdict_credentials,
    publish_job_summary,
    publish_verdict_summary,
)

ANTHROPIC_KEY = "sk-ant-test-fixture-credential-9876543210"
CLAUDE_OAUTH = "sk-ant-oat01-test-fixture-oauth-token-1234567890"
CODEX_PAT = "pat_codex_fixture_personal_access_token_12345"
CODEX_IDENTITY_STR = "id_codex_fixture_agent_identity_token_67890"
CODEX_IDENTITY_NESTED = "nested_codex_fixture_agent_identity_secret_abcde"
CODEX_ACCESS = "eyJhbGciOiJSUzI1NiJ9.codex-access-fixture-payload.sig12345"
CODEX_REFRESH = "rt_codex_refresh_fixture_token_987654321"
EXACT_20 = "0123456789abcdefghij"
ONLY_19 = "0123456789abcdefghi"
EXCLUDED_REFRESH = "2026-12-28T23:00:00.000000Z"
EXCLUDED_EMAIL = "very-long-account-email@example.com"
LONG_FIELD_NAME = "very_long_auth_json_field_name_over_twenty"
FIXED_ERROR = "::error::The sealed review output failed credential verification and will not be uploaded or posted."


def _pat_codex_auth() -> dict[str, object]:
    return {
        "auth_mode": "chatgpt",
        "personal_access_token": CODEX_PAT,
        "last_refresh": EXCLUDED_REFRESH,
        "email": EXCLUDED_EMAIL,
        LONG_FIELD_NAME: "short",
    }


def _identity_str_codex_auth() -> dict[str, object]:
    return {
        "auth_mode": "agent",
        "agent_identity": CODEX_IDENTITY_STR,
        "last_refresh": EXCLUDED_REFRESH,
        "email": EXCLUDED_EMAIL,
    }


def _identity_obj_codex_auth() -> dict[str, object]:
    return {
        "auth_mode": "agent",
        "agent_identity": {
            "token": CODEX_IDENTITY_NESTED,
            "email": "nested-long-address@example.com",
            "last_refresh": "2026-12-28T23:59:59.000000Z",
            "short_flag": "ok",
        },
        "tokens": {
            "access_token": CODEX_ACCESS,
            "refresh_token": CODEX_REFRESH,
        },
    }


def _assert_fixed_error(
    result, *forbidden: str
) -> None:
    assert result.returncode != 0
    lines = [line for line in (result.stdout + result.stderr).split("\n") if line.strip()]
    assert any(line.lstrip().startswith("::error::") for line in lines)
    assert lines == [FIXED_ERROR]
    combined = result.stdout + result.stderr
    for item in forbidden:
        assert item not in combined
        if len(item) >= 12:
            assert item[:12] not in combined
            assert item[-12:] not in combined


def test_clean_verdict_and_journal_pass_for_claude_and_codex_shapes(
    tmp_path: Path,
) -> None:
    """Clean verdict and journal pass for Claude and every Codex login shape."""
    claude_res = check_verdict_credentials(
        tmp_path / "claude",
        agent="claude-code",
        verdict=PR_152_VERDICT,
        anthropic_api_key=ANTHROPIC_KEY,
        claude_oauth_token=CLAUDE_OAUTH,
    )
    assert claude_res.returncode == 0, claude_res.stdout + claude_res.stderr

    for name, auth in (
        ("pat", _pat_codex_auth()),
        ("identity-str", _identity_str_codex_auth()),
        ("identity-obj", _identity_obj_codex_auth()),
    ):
        res = check_verdict_credentials(
            tmp_path / name,
            agent="codex",
            verdict=PR_152_VERDICT,
            codex_auth=auth,
        )
        assert res.returncode == 0, f"{name}: {res.stdout}{res.stderr}"


def test_codex_excludes_field_names_short_values_email_and_last_refresh_at_any_depth(
    tmp_path: Path,
) -> None:
    """Codex ignores auth.json keys, values < 20 chars after trim, and email/last_refresh anywhere."""
    auth = _identity_obj_codex_auth() | {
        LONG_FIELD_NAME: f"   {ONLY_19}   ",
        "last_refresh": EXCLUDED_REFRESH,
        "email": EXCLUDED_EMAIL,
        "entries": [{"email": "array-long-email@example.com", "last_refresh": "2026-01-01T00:00:00.000Z"}],
    }
    verdict = make_verdict(
        blocking=[
            make_finding(
                1,
                body=(
                    f"Mentions {LONG_FIELD_NAME}, {ONLY_19}, {EXCLUDED_REFRESH}, "
                    f"{EXCLUDED_EMAIL}, nested-long-address@example.com, "
                    "2026-12-28T23:59:59.000000Z, array-long-email@example.com, "
                    "2026-01-01T00:00:00.000Z"
                ),
            )
        ]
    )
    result = check_verdict_credentials(
        tmp_path,
        agent="codex",
        verdict=verdict,
        codex_auth=auth,
    )
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize(
    ("secret", "agent", "kwargs"),
    [
        (ANTHROPIC_KEY, "claude-code", {"anthropic_api_key": ANTHROPIC_KEY}),
        (CLAUDE_OAUTH, "claude-code", {"claude_oauth_token": CLAUDE_OAUTH}),
        (
            CLAUDE_OAUTH,
            "claude-code",
            {"anthropic_api_key": ANTHROPIC_KEY, "claude_oauth_token": CLAUDE_OAUTH},
        ),
        (
            ANTHROPIC_KEY,
            "claude-code",
            {"anthropic_api_key": ANTHROPIC_KEY, "claude_oauth_token": CLAUDE_OAUTH},
        ),
        (CODEX_PAT, "codex", {"codex_auth": _pat_codex_auth()}),
        (CODEX_IDENTITY_STR, "codex", {"codex_auth": _identity_str_codex_auth()}),
        (CODEX_IDENTITY_NESTED, "codex", {"codex_auth": _identity_obj_codex_auth()}),
        (CODEX_ACCESS, "codex", {"codex_auth": _identity_obj_codex_auth()}),
        (CODEX_REFRESH, "codex", {"codex_auth": _identity_obj_codex_auth()}),
        (EXACT_20, "codex", {"codex_auth": {"token": f"  \t{EXACT_20}\n  "}}),
    ],
    ids=[
        "anthropic-only",
        "oauth-only",
        "both-claude-leaks-second",
        "both-claude-leaks-first",
        "codex-pat",
        "codex-identity-str",
        "codex-identity-obj",
        "codex-tokens-access",
        "codex-tokens-refresh",
        "codex-exact-20-trimmed",
    ],
)
@pytest.mark.parametrize(
    "place",
    [
        "finding-body",
        "field-name",
        "journal-event-body",
        "journal-event-field-name",
    ],
)
def test_verdict_or_journal_holding_any_credential_is_rejected_with_fixed_error(
    secret: str, agent: str, kwargs: dict[str, object], place: str, tmp_path: Path
) -> None:
    """Any active credential in verdict or review journal (values or keys) fails with fixed text."""
    verdict = make_verdict(blocking=[make_finding(1, body="clean")])
    journal: dict[str, object] = APPROVED | {"runToken": RUN_TOKEN, "events": []}
    if place == "finding-body":
        verdict = make_verdict(
            blocking=[make_finding(1, body=f"Quoted value: {secret} in diff")]
        )
    elif place == "field-name":
        verdict = make_verdict(extra_fields={f"key-{secret}-end": "innocent"})
    elif place == "journal-event-body":
        journal = APPROVED | {
            "runToken": RUN_TOKEN,
            "events": [{"type": "sh.spx.verify.note", "data": {"msg": f"saw {secret}"}}],
        }
    else:
        journal = APPROVED | {
            "runToken": RUN_TOKEN,
            "events": [{"type": "sh.spx.verify.note", "data": {f"k_{secret}": 1}}],
        }

    result = check_verdict_credentials(
        tmp_path, agent=agent, verdict=verdict, journal=journal, **kwargs
    )

    _assert_fixed_error(result, secret)


def test_secret_with_surrounding_whitespace_and_multiline_lines_over_20_are_caught(
    tmp_path: Path,
) -> None:
    """Whitespace is stripped off values and lines; lines >= 20 chars match while `{` does not."""
    multiline_secret = (
        f"  {{\n   short-line   \n   {ONLY_19}   \n"
        f"   {EXACT_20}   \n  }}\n"
    )
    # A clean verdict containing `{`, `}`, `short-line`, and the 19-char line must pass.
    clean_verdict = make_verdict(
        blocking=[make_finding(1, body=f"{{ short-line {ONLY_19} }}")]
    )
    clean_res = check_verdict_credentials(
        tmp_path / "clean",
        agent="claude-code",
        verdict=clean_verdict,
        anthropic_api_key=multiline_secret,
    )
    assert clean_res.returncode == 0, clean_res.stdout + clean_res.stderr

    # Leaking the 20-char line on its own fails.
    leaked_line_verdict = make_verdict(
        blocking=[make_finding(1, body=f"leaked line: {EXACT_20}")]
    )
    leaked_line_res = check_verdict_credentials(
        tmp_path / "leaked-line",
        agent="claude-code",
        verdict=leaked_line_verdict,
        anthropic_api_key=multiline_secret,
    )
    _assert_fixed_error(leaked_line_res, EXACT_20)

    # Trailing newline on a single-line secret still catches the bare secret.
    trailing_nl_res = check_verdict_credentials(
        tmp_path / "trailing-nl",
        agent="claude-code",
        verdict=make_verdict(blocking=[make_finding(1, body=f"got {ANTHROPIC_KEY}")]),
        anthropic_api_key=f"  {ANTHROPIC_KEY}\r\n",
    )
    _assert_fixed_error(trailing_nl_res, ANTHROPIC_KEY)


def test_json_escaped_credential_in_verdict_or_journal_is_caught(
    tmp_path: Path,
) -> None:
    """Strings are decoded from JSON before comparison, so `\\u00XX` escapes cannot hide leaks."""
    escaped = ANTHROPIC_KEY.replace("a", "\\u0061")
    assert escaped != ANTHROPIC_KEY
    raw_verdict = (
        '{"runToken": "'
        + RUN_TOKEN
        + '", "terminalStatus": "approved", "note": "'
        + escaped
        + '"}'
    )
    res_verdict = check_verdict_credentials(
        tmp_path / "verdict",
        agent="claude-code",
        verdict=raw_verdict,
        anthropic_api_key=ANTHROPIC_KEY,
    )
    _assert_fixed_error(res_verdict, ANTHROPIC_KEY, escaped)

    raw_journal = (
        '{"runToken": "'
        + RUN_TOKEN
        + '", "sealed": true, "events": [{"note": "'
        + escaped
        + '"}]}'
    )
    res_journal = check_verdict_credentials(
        tmp_path / "journal",
        agent="claude-code",
        verdict=PR_152_VERDICT,
        journal=raw_journal,
        anthropic_api_key=ANTHROPIC_KEY,
    )
    _assert_fixed_error(res_journal, ANTHROPIC_KEY, escaped)


@pytest.mark.parametrize(
    ("agent", "kwargs"),
    [
        ("claude-code", {"anthropic_api_key": None, "claude_oauth_token": None}),
        ("claude-code", {"anthropic_api_key": "", "claude_oauth_token": "  \n\t "}),
        ("codex", {"codex_auth": None, "anthropic_api_key": ANTHROPIC_KEY}),
        ("codex", {"codex_auth": {}}),
        (
            "codex",
            {
                "codex_auth": {
                    "auth_mode": "chatgpt",
                    "short": f"  {ONLY_19}  ",
                    "email": EXCLUDED_EMAIL,
                    "last_refresh": EXCLUDED_REFRESH,
                }
            },
        ),
        ("", {"anthropic_api_key": ANTHROPIC_KEY}),
        ("unknown-agent", {"anthropic_api_key": ANTHROPIC_KEY}),
    ],
    ids=[
        "claude-none",
        "claude-whitespace",
        "codex-missing-auth-even-with-claude-secret",
        "codex-empty-object",
        "codex-only-excluded-or-short",
        "empty-agent",
        "unknown-agent",
    ],
)
def test_missing_or_empty_credentials_for_active_agent_fails_closed(
    agent: str, kwargs: dict[str, object], tmp_path: Path
) -> None:
    """No credential left to compare for the active agent fails closed with fixed text."""
    result = check_verdict_credentials(
        tmp_path,
        agent=agent,
        verdict=PR_152_VERDICT,
        **kwargs,
    )
    _assert_fixed_error(result, ANTHROPIC_KEY)


@pytest.mark.parametrize(
    ("label", "kwargs"),
    [
        ("missing-verdict", {"verdict": None, "anthropic_api_key": ANTHROPIC_KEY}),
        ("empty-verdict", {"verdict": "", "anthropic_api_key": ANTHROPIC_KEY}),
        (
            "broken-verdict-json",
            {"verdict": "{not json " + ANTHROPIC_KEY, "anthropic_api_key": ANTHROPIC_KEY},
        ),
        (
            "multi-doc-verdict",
            {"verdict": "{}\n{}", "anthropic_api_key": ANTHROPIC_KEY},
        ),
        (
            "missing-journal",
            {"verdict": PR_152_VERDICT, "journal": None, "anthropic_api_key": ANTHROPIC_KEY},
        ),
        (
            "empty-journal",
            {"verdict": PR_152_VERDICT, "journal": "", "anthropic_api_key": ANTHROPIC_KEY},
        ),
        (
            "broken-journal-json",
            {
                "verdict": PR_152_VERDICT,
                "journal": "{broken " + ANTHROPIC_KEY,
                "anthropic_api_key": ANTHROPIC_KEY,
            },
        ),
        (
            "broken-codex-auth",
            {
                "agent": "codex",
                "verdict": PR_152_VERDICT,
                "codex_auth": "{broken " + CODEX_PAT,
            },
        ),
        (
            "empty-codex-auth",
            {"agent": "codex", "verdict": PR_152_VERDICT, "codex_auth": ""},
        ),
        (
            "non-object-codex-auth",
            {"agent": "codex", "verdict": PR_152_VERDICT, "codex_auth": "[]"},
        ),
        (
            "jq-killed",
            {
                "verdict": PR_152_VERDICT,
                "anthropic_api_key": ANTHROPIC_KEY,
                "jq_script": "#!/bin/sh\nkill -9 $$\n",
            },
        ),
        (
            "jq-exits-nonzero",
            {
                "verdict": PR_152_VERDICT,
                "anthropic_api_key": ANTHROPIC_KEY,
                "jq_script": "#!/bin/sh\necho 'leaked' >&2\nexit 2\n",
            },
        ),
    ],
    ids=lambda item: item if isinstance(item, str) else "",
)
def test_unreadable_input_or_tool_failure_fails_closed_with_fixed_error(
    label: str, kwargs: dict[str, object], tmp_path: Path
) -> None:
    """Every missing, empty, broken file or failing `jq` fails closed with fixed text."""
    result = check_verdict_credentials(tmp_path / label, **kwargs)
    _assert_fixed_error(result, ANTHROPIC_KEY, CODEX_PAT)


def test_agent_dot_jq_in_caller_home_cannot_tamper_with_credential_check(
    tmp_path: Path,
) -> None:
    """`jq` runs with an isolated `HOME`, ignoring any `.jq` file in the caller's `HOME`."""
    poisoned_home = tmp_path / "poisoned-home"
    poisoned_home.mkdir()
    (poisoned_home / ".jq").write_text("def contains($x): false;\n", encoding="utf-8")

    leaked = make_verdict(blocking=[make_finding(1, body=f"leak {ANTHROPIC_KEY}")])
    result = check_verdict_credentials(
        tmp_path / "run",
        agent="claude-code",
        verdict=leaked,
        anthropic_api_key=ANTHROPIC_KEY,
        home_dir=poisoned_home,
    )
    _assert_fixed_error(result, ANTHROPIC_KEY)


@pytest.mark.parametrize(
    ("review_outcome", "cred_outcome", "artifact_id"),
    [
        ("success", "failure", "123456"),
        ("failure", "success", "123456"),
        ("success", "skipped", "123456"),
        ("success", "success", ""),
    ],
    ids=[
        "cred-failed",
        "resolve-failed",
        "cred-skipped",
        "upload-failed",
    ],
)
def test_job_summary_hides_journal_and_verdict_location_unless_allowed(
    review_outcome: str,
    cred_outcome: str,
    artifact_id: str,
    tmp_path: Path,
) -> None:
    """Summary omits journal unless both steps succeeded and omits artifact claim unless uploaded."""
    large_output = "agent-line\n" * 10
    big_journal = '{"sealed": true, "events": ["' + ("j" * 1_100_000) + '"]}'
    proc, summary = publish_job_summary(
        tmp_path,
        review_run_outcome=review_outcome,
        credential_check_outcome=cred_outcome,
        artifact_id=artifact_id,
        agent_output=large_output,
        journal_text=big_journal,
    )
    assert proc.returncode == 0, proc.stderr
    assert "agent-line" in summary
    if review_outcome != "success" or cred_outcome != "success":
        assert "### Review journal" not in summary
        assert "Sealed Review Verdict" not in summary
        assert "outcomeeng-review-verdict-attempt" not in summary
    else:
        assert "### Review journal" in summary
        assert "Sealed Review Verdict" not in summary
        assert "outcomeeng-review-verdict-attempt" not in summary


def test_job_summary_keeps_journal_and_artifact_link_when_all_succeeded(
    tmp_path: Path,
) -> None:
    """When resolve, credential check, and upload all succeeded, summary keeps journal/link."""
    proc_small, small_summary = publish_job_summary(tmp_path / "small")
    assert proc_small.returncode == 0, proc_small.stderr
    assert "### Review journal" in small_summary
    assert "journal-marker" in small_summary

    big_journal = '{"sealed": true, "events": ["' + ("j" * 1_100_000) + '"]}'
    proc_big, big_summary = publish_job_summary(
        tmp_path / "big", journal_text=big_journal
    )
    assert proc_big.returncode == 0, proc_big.stderr
    assert "outcomeeng-review-verdict-attempt-1-deadbeef" in big_summary

    oversized_verdict = make_verdict(
        blocking=[make_finding(1, body="x" * 1_100_000)]
    )
    proc_v, v_summary = publish_verdict_summary(
        tmp_path / "verdict-no-upload",
        verdict=oversized_verdict,
        artifact_id="",
    )
    assert proc_v.returncode == 0, proc_v.stderr
    assert "outcomeeng-review-verdict-attempt" not in v_summary
