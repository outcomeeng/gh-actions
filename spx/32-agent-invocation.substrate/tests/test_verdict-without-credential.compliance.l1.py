"""Compliance evidence: `Check verdict for credentials` blocks any leaked agent credential."""

from __future__ import annotations

from pathlib import Path

import pytest

from gh_actions_testing.generators.credentials import (
    ANTHROPIC_KEY,
    CLAUDE_OAUTH,
    CODEX_ACCESS,
    CODEX_IDENTITY_NESTED,
    CODEX_IDENTITY_STR,
    CODEX_PAT,
    CODEX_REFRESH,
    EXACT_20,
    EXCLUDED_EMAIL,
    EXCLUDED_REFRESH,
    LONG_FIELD_NAME,
    ONLY_19,
    identity_obj_codex_auth,
    identity_str_codex_auth,
    pat_codex_auth,
)
from gh_actions_testing.generators.review_journals import (
    APPROVED,
    PR_152_VERDICT,
    RUN_TOKEN,
    make_finding,
    make_verdict,
)
from gh_actions_testing.harnesses.github_commands import has_workflow_command
from gh_actions_testing.harnesses.review_run import (
    check_verdict_credentials,
    non_empty_lines,
    publish_job_summary,
    publish_verdict_summary,
)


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
        ("pat", pat_codex_auth()),
        ("identity-str", identity_str_codex_auth()),
        ("identity-obj", identity_obj_codex_auth()),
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
    auth = identity_obj_codex_auth() | {
        LONG_FIELD_NAME: f"   {ONLY_19}   ",
        "last_refresh": EXCLUDED_REFRESH,
        "email": EXCLUDED_EMAIL,
        "entries": [
            {
                "email": "array-long-email@example.com",
                "last_refresh": "2026-01-01T00:00:00.000Z",
            }
        ],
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
        (CODEX_PAT, "codex", {"codex_auth": pat_codex_auth()}),
        (CODEX_IDENTITY_STR, "codex", {"codex_auth": identity_str_codex_auth()}),
        (CODEX_IDENTITY_NESTED, "codex", {"codex_auth": identity_obj_codex_auth()}),
        (CODEX_ACCESS, "codex", {"codex_auth": identity_obj_codex_auth()}),
        (CODEX_REFRESH, "codex", {"codex_auth": identity_obj_codex_auth()}),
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
def test_verdict_or_journal_holding_any_credential_is_rejected_without_echoing_it(
    secret: str, agent: str, kwargs: dict[str, object], place: str, tmp_path: Path
) -> None:
    """Any active credential in verdict or review journal (values or keys) fails without leaking."""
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
            "events": [
                {"type": "sh.spx.verify.note", "data": {"msg": f"saw {secret}"}}
            ],
        }
    else:
        journal = APPROVED | {
            "runToken": RUN_TOKEN,
            "events": [{"type": "sh.spx.verify.note", "data": {f"k_{secret}": 1}}],
        }

    result = check_verdict_credentials(
        tmp_path, agent=agent, verdict=verdict, journal=journal, **kwargs
    )

    combined = result.stdout + result.stderr
    assert result.returncode != 0
    assert len(non_empty_lines(combined)) == 1
    assert has_workflow_command(combined, "error")
    assert secret not in combined
    assert secret[:12] not in combined
    assert secret[-12:] not in combined


def test_secret_with_surrounding_whitespace_and_multiline_lines_over_20_are_caught(
    tmp_path: Path,
) -> None:
    """Whitespace is stripped off values and lines; lines >= 20 chars match while `{` does not."""
    multiline_secret = (
        f"  {{\n   short-line   \n   {ONLY_19}   \n"
        f"   {EXACT_20}   \n  }}\n"
    )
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

    leaked_line_verdict = make_verdict(
        blocking=[make_finding(1, body=f"leaked line: {EXACT_20}")]
    )
    leaked_line_res = check_verdict_credentials(
        tmp_path / "leaked-line",
        agent="claude-code",
        verdict=leaked_line_verdict,
        anthropic_api_key=multiline_secret,
    )
    leaked_combined = leaked_line_res.stdout + leaked_line_res.stderr
    assert leaked_line_res.returncode != 0
    assert len(non_empty_lines(leaked_combined)) == 1
    assert has_workflow_command(leaked_combined, "error")
    assert EXACT_20 not in leaked_combined

    trailing_nl_res = check_verdict_credentials(
        tmp_path / "trailing-nl",
        agent="claude-code",
        verdict=make_verdict(blocking=[make_finding(1, body=f"got {ANTHROPIC_KEY}")]),
        anthropic_api_key=f"  {ANTHROPIC_KEY}\r\n",
    )
    trailing_combined = trailing_nl_res.stdout + trailing_nl_res.stderr
    assert trailing_nl_res.returncode != 0
    assert len(non_empty_lines(trailing_combined)) == 1
    assert has_workflow_command(trailing_combined, "error")
    assert ANTHROPIC_KEY not in trailing_combined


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
    verdict_out = res_verdict.stdout + res_verdict.stderr
    assert res_verdict.returncode != 0
    assert len(non_empty_lines(verdict_out)) == 1
    assert has_workflow_command(verdict_out, "error")
    assert ANTHROPIC_KEY not in verdict_out
    assert escaped not in verdict_out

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
    journal_out = res_journal.stdout + res_journal.stderr
    assert res_journal.returncode != 0
    assert len(non_empty_lines(journal_out)) == 1
    assert has_workflow_command(journal_out, "error")
    assert ANTHROPIC_KEY not in journal_out
    assert escaped not in journal_out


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
    """No credential left to compare for the active agent fails closed."""
    result = check_verdict_credentials(
        tmp_path,
        agent=agent,
        verdict=PR_152_VERDICT,
        **kwargs,
    )
    combined = result.stdout + result.stderr
    assert result.returncode != 0
    assert len(non_empty_lines(combined)) == 1
    assert has_workflow_command(combined, "error")
    assert ANTHROPIC_KEY not in combined


@pytest.mark.parametrize(
    ("label", "kwargs"),
    [
        ("missing-verdict", {"verdict": None, "anthropic_api_key": ANTHROPIC_KEY}),
        ("empty-verdict", {"verdict": "", "anthropic_api_key": ANTHROPIC_KEY}),
        (
            "broken-verdict-json",
            {
                "verdict": "{not json " + ANTHROPIC_KEY,
                "anthropic_api_key": ANTHROPIC_KEY,
            },
        ),
        (
            "multi-doc-verdict",
            {"verdict": "{}\n{}", "anthropic_api_key": ANTHROPIC_KEY},
        ),
        (
            "missing-journal",
            {
                "verdict": PR_152_VERDICT,
                "journal": None,
                "anthropic_api_key": ANTHROPIC_KEY,
            },
        ),
        (
            "empty-journal",
            {
                "verdict": PR_152_VERDICT,
                "journal": "",
                "anthropic_api_key": ANTHROPIC_KEY,
            },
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
def test_unreadable_input_or_tool_failure_fails_closed(
    label: str, kwargs: dict[str, object], tmp_path: Path
) -> None:
    """Every missing, empty, broken file or failing `jq` fails closed without leaking."""
    result = check_verdict_credentials(tmp_path / label, **kwargs)
    combined = result.stdout + result.stderr
    assert result.returncode != 0
    assert len(non_empty_lines(combined)) == 1
    assert has_workflow_command(combined, "error")
    assert ANTHROPIC_KEY not in combined
    assert CODEX_PAT not in combined


def test_every_failure_mode_emits_the_same_fixed_error_text(tmp_path: Path) -> None:
    """Different verdicts, credentials, agents, and causes produce the exact same single error line."""
    sentinels = (
        "SENTINEL_ALPHA_111",
        "SENTINEL_BETA_222",
        "SENTINEL_GAMMA_333",
        ANTHROPIC_KEY,
        CODEX_PAT,
    )
    cases = [
        check_verdict_credentials(
            tmp_path / "claude-leak",
            agent="claude-code",
            verdict=make_verdict(
                blocking=[make_finding(1, body=f"SENTINEL_ALPHA_111 {ANTHROPIC_KEY}")]
            ),
            anthropic_api_key=ANTHROPIC_KEY,
        ),
        check_verdict_credentials(
            tmp_path / "codex-journal-leak",
            agent="codex",
            verdict=PR_152_VERDICT,
            journal=APPROVED
            | {
                "runToken": RUN_TOKEN,
                "events": [{"note": f"SENTINEL_BETA_222 {CODEX_PAT}"}],
            },
            codex_auth=pat_codex_auth(),
        ),
        check_verdict_credentials(
            tmp_path / "missing-verdict",
            agent="claude-code",
            verdict=None,
            anthropic_api_key=ANTHROPIC_KEY,
        ),
        check_verdict_credentials(
            tmp_path / "broken-auth",
            agent="codex",
            verdict=PR_152_VERDICT,
            codex_auth="{broken SENTINEL_GAMMA_333 " + CODEX_PAT,
        ),
        check_verdict_credentials(
            tmp_path / "no-creds",
            agent="claude-code",
            verdict=PR_152_VERDICT,
        ),
        check_verdict_credentials(
            tmp_path / "killed-jq",
            agent="claude-code",
            verdict=PR_152_VERDICT,
            anthropic_api_key=ANTHROPIC_KEY,
            jq_script="#!/bin/sh\nkill -9 $$\n",
        ),
    ]
    observed_messages: list[str] = []
    for result in cases:
        combined = result.stdout + result.stderr
        lines = non_empty_lines(combined)
        assert result.returncode != 0
        assert len(lines) == 1
        assert has_workflow_command(combined, "error")
        observed_messages.append(lines[0])

    assert len(set(observed_messages)) == 1
    for sentinel in sentinels:
        assert sentinel not in observed_messages[0]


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
    combined = result.stdout + result.stderr
    assert result.returncode != 0
    assert len(non_empty_lines(combined)) == 1
    assert has_workflow_command(combined, "error")
    assert ANTHROPIC_KEY not in combined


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
    artifact_name = "unique-verdict-artifact-777"
    small_journal = '{"sealed": true, "events": [{"secret": "UNIQUE_JOURNAL_999"}]}'
    proc_small, small_summary = publish_job_summary(
        tmp_path / "small",
        review_run_outcome=review_outcome,
        credential_check_outcome=cred_outcome,
        artifact_name=artifact_name,
        artifact_id=artifact_id,
        agent_output="agent-output-marker\n",
        journal_text=small_journal,
    )
    assert proc_small.returncode == 0, proc_small.stderr
    assert "agent-output-marker" in small_summary
    if review_outcome != "success" or cred_outcome != "success":
        assert "UNIQUE_JOURNAL_999" not in small_summary
        assert artifact_name not in small_summary
    else:
        assert "UNIQUE_JOURNAL_999" in small_summary

    big_journal = '{"sealed": true, "events": ["' + ("j" * 1_100_000) + '"]}'
    proc_big, big_summary = publish_job_summary(
        tmp_path / "big",
        review_run_outcome=review_outcome,
        credential_check_outcome=cred_outcome,
        artifact_name=artifact_name,
        artifact_id=artifact_id,
        agent_output="agent-output-marker\n",
        journal_text=big_journal,
    )
    assert proc_big.returncode == 0, proc_big.stderr
    assert "agent-output-marker" in big_summary
    assert artifact_name not in big_summary
    assert "/attempts/1" not in big_summary


def test_job_summary_keeps_journal_and_artifact_link_when_all_succeeded(
    tmp_path: Path,
) -> None:
    """When resolve, credential check, and upload all succeeded, summary keeps journal/link."""
    artifact_name = "unique-verdict-artifact-777"
    proc_small, small_summary = publish_job_summary(
        tmp_path / "small",
        artifact_name=artifact_name,
        journal_text='{"sealed": true, "events": [{"secret": "UNIQUE_JOURNAL_999"}]}',
    )
    assert proc_small.returncode == 0, proc_small.stderr
    assert "UNIQUE_JOURNAL_999" in small_summary

    big_journal = '{"sealed": true, "events": ["' + ("j" * 1_100_000) + '"]}'
    proc_big, big_summary = publish_job_summary(
        tmp_path / "big",
        artifact_name=artifact_name,
        journal_text=big_journal,
    )
    assert proc_big.returncode == 0, proc_big.stderr
    assert artifact_name in big_summary
    assert "/attempts/1" in big_summary

    oversized_verdict = make_verdict(
        blocking=[make_finding(1, body="x" * 1_100_000)]
    )
    proc_v, v_summary = publish_verdict_summary(
        tmp_path / "verdict-no-upload",
        verdict=oversized_verdict,
        artifact_name=artifact_name,
        artifact_id="",
    )
    assert proc_v.returncode == 0, proc_v.stderr
    assert artifact_name not in v_summary
    assert "/attempts/1" not in v_summary
