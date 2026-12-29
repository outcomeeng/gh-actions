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
    MULTIBYTE_19,
    ONLY_19,
    REGEX_DECOY_MATCH,
    REGEX_DECOY_SECRET,
    REGEX_SECRET,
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
)


def test_clean_verdict_and_journal_pass_for_claude_and_codex_shapes(
    tmp_path: Path,
) -> None:
    """Clean verdict and journal pass for Claude and every Codex login shape."""
    for name, cred_kwargs in (
        (
            "claude-both",
            {"anthropic_api_key": ANTHROPIC_KEY, "claude_oauth_token": CLAUDE_OAUTH},
        ),
        (
            "claude-oauth-only-unset-api",
            {"anthropic_api_key": None, "claude_oauth_token": CLAUDE_OAUTH},
        ),
        (
            "claude-oauth-only-empty-api",
            {"anthropic_api_key": "", "claude_oauth_token": CLAUDE_OAUTH},
        ),
    ):
        claude_res = check_verdict_credentials(
            tmp_path / name,
            agent="claude-code",
            verdict=PR_152_VERDICT,
            **cred_kwargs,
        )
        assert claude_res.returncode == 0, f"{name}: {claude_res.stdout}{claude_res.stderr}"

    for name, auth in (
        ("pat", pat_codex_auth()),
        ("identity-str", identity_str_codex_auth()),
        ("identity-obj", identity_obj_codex_auth()),
        ("top-level-string", f'"{CODEX_PAT}"'),
        ("top-level-array", f'["{CODEX_PAT}"]'),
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
    """Codex ignores auth.json keys, values < 20 chars after trim (by chars, not bytes), and email/last_refresh with all they hold."""
    refresh_obj_val = "last-refresh-object-long-value-12345"
    refresh_arr_val = "last-refresh-array-long-value-67890"
    email_obj_val = "email-object-long-address@example.com"
    email_arr_val = "email-array-long-address@example.com"
    auth = identity_obj_codex_auth() | {
        LONG_FIELD_NAME: f"   {ONLY_19}   ",
        "multibyte_short": MULTIBYTE_19,
        "last_refresh": EXCLUDED_REFRESH,
        "email": EXCLUDED_EMAIL,
        "entries": [
            {
                "email": "array-long-email@example.com",
                "last_refresh": "2026-01-01T00:00:00.000Z",
            },
            {
                "last_refresh": {"nested": refresh_obj_val},
                "email": {"primary": email_obj_val},
            },
            {
                "last_refresh": [refresh_arr_val],
                "email": [email_arr_val],
            },
        ],
    }
    verdict = make_verdict(
        blocking=[
            make_finding(
                1,
                body=(
                    f"Mentions {LONG_FIELD_NAME}, {ONLY_19}, {MULTIBYTE_19}, "
                    f"{EXCLUDED_REFRESH}, {EXCLUDED_EMAIL}, "
                    "nested-long-address@example.com, "
                    "2026-12-28T23:59:59.000000Z, array-long-email@example.com, "
                    "2026-01-01T00:00:00.000Z, "
                    f"{refresh_obj_val}, {refresh_arr_val}, "
                    f"{email_obj_val}, {email_arr_val}"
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


def test_claude_ignores_credentials_shorter_than_20_chars_after_trim(
    tmp_path: Path,
) -> None:
    """Claude skips credentials shorter than 20 chars after trimming, and fails when none >= 20 remain."""
    only_short = check_verdict_credentials(
        tmp_path / "only-short",
        agent="claude-code",
        verdict=PR_152_VERDICT,
        anthropic_api_key=f"   {ONLY_19}   ",
        claude_oauth_token=MULTIBYTE_19,
    )
    combined = only_short.stdout + only_short.stderr
    assert only_short.returncode != 0
    assert len(non_empty_lines(combined)) == 1
    assert has_workflow_command(combined, "error")

    mixed_clean = check_verdict_credentials(
        tmp_path / "mixed-clean",
        agent="claude-code",
        verdict=make_verdict(
            blocking=[make_finding(1, body=f"contains {ONLY_19} and {MULTIBYTE_19}")]
        ),
        anthropic_api_key=ONLY_19,
        claude_oauth_token=CLAUDE_OAUTH,
    )
    assert mixed_clean.returncode == 0, mixed_clean.stdout + mixed_clean.stderr

    mixed_leaked = check_verdict_credentials(
        tmp_path / "mixed-leaked",
        agent="claude-code",
        verdict=make_verdict(
            blocking=[make_finding(1, body=f"leaked {CLAUDE_OAUTH}")]
        ),
        anthropic_api_key=ONLY_19,
        claude_oauth_token=CLAUDE_OAUTH,
    )
    mixed_leaked_out = mixed_leaked.stdout + mixed_leaked.stderr
    assert mixed_leaked.returncode != 0
    assert len(non_empty_lines(mixed_leaked_out)) == 1
    assert has_workflow_command(mixed_leaked_out, "error")
    assert CLAUDE_OAUTH not in mixed_leaked_out

    exact_leaked = check_verdict_credentials(
        tmp_path / "exact-20",
        agent="claude-code",
        verdict=make_verdict(blocking=[make_finding(1, body=f"got {EXACT_20}")]),
        anthropic_api_key=f"  {EXACT_20}  ",
    )
    exact_out = exact_leaked.stdout + exact_leaked.stderr
    assert exact_leaked.returncode != 0
    assert len(non_empty_lines(exact_out)) == 1
    assert has_workflow_command(exact_out, "error")
    assert EXACT_20 not in exact_out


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
        (CODEX_PAT, "codex", {"codex_auth": {"tokens": [CODEX_PAT], "other": "z" * 30}}),
        (CODEX_PAT, "codex", {"codex_auth": f'"{CODEX_PAT}"'}),
        (CODEX_PAT, "codex", {"codex_auth": f'["{CODEX_PAT}"]'}),
        (EXACT_20, "codex", {"codex_auth": {"token": f"head\n  {EXACT_20}  \ntail"}}),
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
        "codex-array-element",
        "codex-top-level-string",
        "codex-top-level-array",
        "codex-multiline-line",
    ],
)
@pytest.mark.parametrize(
    "place",
    [
        "finding-body",
        "field-name",
        "journal-top-field",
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
    elif place == "journal-top-field":
        journal = APPROVED | {"runToken": RUN_TOKEN, "note": f"top {secret}", "events": []}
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


@pytest.mark.parametrize("agent", ["claude-code", "codex"])
def test_multiline_credential_whose_lines_are_all_short_counts_as_a_whole(
    agent: str, tmp_path: Path
) -> None:
    """A multiline credential whose lines are all < 20 chars still counts as a whole when >= 20 chars."""
    short_line_1 = "line-one-11"
    short_line_2 = "line-two-11"
    short_line_3 = "line-three1"
    whole_secret = f"{short_line_1}\n{short_line_2}\n{short_line_3}"
    assert all(len(line) < 20 for line in whole_secret.splitlines())
    assert len(whole_secret) >= 20

    cred_kwargs: dict[str, object] = (
        {"anthropic_api_key": f"  {whole_secret}  "}
        if agent == "claude-code"
        else {"codex_auth": {"token": f"  {whole_secret}  "}}
    )

    clean_res = check_verdict_credentials(
        tmp_path / "clean",
        agent=agent,
        verdict=make_verdict(blocking=[make_finding(1, body=f"only {short_line_1}")]),
        **cred_kwargs,
    )
    assert clean_res.returncode == 0, clean_res.stdout + clean_res.stderr

    leaked_res = check_verdict_credentials(
        tmp_path / "leaked",
        agent=agent,
        verdict=make_verdict(
            blocking=[make_finding(1, body=f"leaked whole:\n{whole_secret}\nend")]
        ),
        **cred_kwargs,
    )
    leaked_out = leaked_res.stdout + leaked_res.stderr
    assert leaked_res.returncode != 0
    assert len(non_empty_lines(leaked_out)) == 1
    assert has_workflow_command(leaked_out, "error")
    assert short_line_1 not in leaked_out
    assert short_line_2 not in leaked_out


@pytest.mark.parametrize("sep", ["\r", "\r\n"], ids=["lone-cr", "crlf"])
@pytest.mark.parametrize("agent", ["claude-code", "codex"])
def test_credential_lines_split_on_lone_cr_and_crlf(
    agent: str, sep: str, tmp_path: Path
) -> None:
    """Both lone carriage return and CRLF end lines when extracting >= 20-char credential lines."""
    part_24 = "cr-line-secret-value-24c"
    assert len(part_24) == 24
    secret = f"short-a{sep}  {part_24}  {sep}short-b"
    cred_kwargs: dict[str, object] = (
        {"anthropic_api_key": secret}
        if agent == "claude-code"
        else {"codex_auth": {"token": secret}}
    )

    clean_res = check_verdict_credentials(
        tmp_path / "clean",
        agent=agent,
        verdict=make_verdict(blocking=[make_finding(1, body="short-a and short-b")]),
        **cred_kwargs,
    )
    assert clean_res.returncode == 0, clean_res.stdout + clean_res.stderr

    leaked_res = check_verdict_credentials(
        tmp_path / "leaked",
        agent=agent,
        verdict=make_verdict(blocking=[make_finding(1, body=f"leaked {part_24}")]),
        **cred_kwargs,
    )
    leaked_out = leaked_res.stdout + leaked_res.stderr
    assert leaked_res.returncode != 0
    assert len(non_empty_lines(leaked_out)) == 1
    assert has_workflow_command(leaked_out, "error")
    assert part_24 not in leaked_out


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
            "multi-doc-journal-clean",
            {
                "verdict": PR_152_VERDICT,
                "journal": '{"sealed": true, "events": []}\n{"extra": "clean"}\n',
                "anthropic_api_key": ANTHROPIC_KEY,
            },
        ),
        (
            "multi-doc-journal-second-leaks",
            {
                "verdict": PR_152_VERDICT,
                "journal": '{"sealed": true, "events": []}\n{"leak": "'
                + ANTHROPIC_KEY
                + '"}\n',
                "anthropic_api_key": ANTHROPIC_KEY,
            },
        ),
        (
            "multi-doc-auth-clean",
            {
                "agent": "codex",
                "verdict": PR_152_VERDICT,
                "codex_auth": '{"token": "'
                + CODEX_PAT
                + '"}\n{"token": "'
                + CODEX_ACCESS
                + '"}\n',
            },
        ),
        (
            "multi-doc-auth-second-leaks-in-verdict",
            {
                "agent": "codex",
                "verdict": make_verdict(
                    blocking=[make_finding(1, body=f"leaked {CODEX_ACCESS}")]
                ),
                "codex_auth": '{"token": "'
                + CODEX_PAT
                + '"}\n{"token": "'
                + CODEX_ACCESS
                + '"}\n',
            },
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
            "empty-array-codex-auth",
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
    assert CODEX_ACCESS not in combined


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


def test_credential_with_regex_metacharacters_is_compared_literally(
    tmp_path: Path,
) -> None:
    """Characters `+`, `.`, `*`, `[`, and `\\` in a credential are matched literally, not as regex."""
    leaked = check_verdict_credentials(
        tmp_path / "literal-leak",
        agent="claude-code",
        verdict=make_verdict(blocking=[make_finding(1, body=f"saw {REGEX_SECRET}")]),
        anthropic_api_key=REGEX_SECRET,
    )
    leaked_out = leaked.stdout + leaked.stderr
    assert leaked.returncode != 0
    assert len(non_empty_lines(leaked_out)) == 1
    assert has_workflow_command(leaked_out, "error")
    assert REGEX_SECRET not in leaked_out

    clean_decoy = check_verdict_credentials(
        tmp_path / "regex-decoy",
        agent="claude-code",
        verdict=make_verdict(blocking=[make_finding(1, body=REGEX_DECOY_MATCH)]),
        anthropic_api_key=REGEX_DECOY_SECRET,
    )
    assert clean_decoy.returncode == 0, clean_decoy.stdout + clean_decoy.stderr

    literal_decoy = check_verdict_credentials(
        tmp_path / "literal-decoy",
        agent="claude-code",
        verdict=make_verdict(blocking=[make_finding(1, body=REGEX_DECOY_SECRET)]),
        anthropic_api_key=REGEX_DECOY_SECRET,
    )
    assert literal_decoy.returncode != 0
    assert has_workflow_command(literal_decoy.stdout + literal_decoy.stderr, "error")


def test_mktemp_failure_emits_fixed_error_and_rm_failure_keeps_clean_verdict_passing(
    tmp_path: Path,
) -> None:
    """A failing `mktemp` fails closed with the fixed error; a failing cleanup never rejects a clean run."""
    baseline = check_verdict_credentials(
        tmp_path / "baseline",
        agent="claude-code",
        verdict=None,
        anthropic_api_key=ANTHROPIC_KEY,
    )
    failed_mktemp = check_verdict_credentials(
        tmp_path / "bad-mktemp",
        agent="claude-code",
        verdict=PR_152_VERDICT,
        anthropic_api_key=ANTHROPIC_KEY,
        mktemp_script="#!/bin/sh\nexit 1\n",
    )
    assert failed_mktemp.returncode != 0
    assert non_empty_lines(failed_mktemp.stdout + failed_mktemp.stderr) == non_empty_lines(
        baseline.stdout + baseline.stderr
    )

    failed_rm = check_verdict_credentials(
        tmp_path / "bad-rm",
        agent="claude-code",
        verdict=PR_152_VERDICT,
        anthropic_api_key=ANTHROPIC_KEY,
        rm_script="#!/bin/sh\nexit 1\n",
    )
    assert failed_rm.returncode == 0, failed_rm.stdout + failed_rm.stderr


@pytest.mark.parametrize("boundary", [4096, 8192, 16384, 65536])
@pytest.mark.parametrize("target", ["verdict", "journal", "auth"])
def test_truncated_second_document_at_buffer_boundaries_fails_closed(
    boundary: int, target: str, tmp_path: Path
) -> None:
    """A truncated second JSON document at 4K/8K/16K/64K buffer boundaries is refused."""
    prefix = '{"k":"'
    suffix = '"}'
    pad_len = boundary - len(prefix) - len(suffix)
    if target == "auth":
        first_doc = prefix + ("c" * 24) + ("x" * (pad_len - 24)) + suffix
    else:
        first_doc = prefix + ("x" * pad_len) + suffix
    assert len(first_doc.encode("utf-8")) == boundary
    truncated = first_doc + "{"

    if target == "verdict":
        result = check_verdict_credentials(
            tmp_path,
            agent="claude-code",
            verdict=truncated,
            anthropic_api_key=ANTHROPIC_KEY,
        )
    elif target == "journal":
        result = check_verdict_credentials(
            tmp_path,
            agent="claude-code",
            verdict=PR_152_VERDICT,
            journal=truncated,
            anthropic_api_key=ANTHROPIC_KEY,
        )
    else:
        result = check_verdict_credentials(
            tmp_path,
            agent="codex",
            verdict=PR_152_VERDICT,
            codex_auth=truncated,
        )

    combined = result.stdout + result.stderr
    assert result.returncode != 0
    assert len(non_empty_lines(combined)) == 1
    assert has_workflow_command(combined, "error")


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
