"""Compliance evidence: `Check verdict for credentials` blocks any leaked agent credential."""

from __future__ import annotations

from pathlib import Path

import pytest

from gh_actions_testing.generators.review_journals import (
    PR_152_VERDICT,
    make_finding,
    make_verdict,
)
from gh_actions_testing.harnesses.review_run import check_verdict_credentials

ANTHROPIC_KEY = "sk-ant-test-fixture-credential-9876543210"
CLAUDE_OAUTH = "sk-ant-oat01-test-fixture-oauth-token-1234567890"
CODEX_ACCESS = "eyJhbGciOiJSUzI1NiJ9.codex-access-fixture-payload.sig12345"
CODEX_REFRESH = "rt_codex_refresh_fixture_token_987654321"
CODEX_ID = "eyJhbGciOiJSUzI1NiJ9.codex-id-fixture-payload.sig67890"
CODEX_API_KEY = "sk-proj-codex-apikey-fixture-555555555"


def _full_codex_auth() -> dict[str, object]:
    return {
        "auth_mode": "chatgpt",
        "OPENAI_API_KEY": CODEX_API_KEY,
        "tokens": {
            "access_token": CODEX_ACCESS,
            "refresh_token": CODEX_REFRESH,
            "id_token": CODEX_ID,
            "account_id": "acct-public-123",
        },
    }


def test_clean_verdict_passes_with_all_credentials_present(tmp_path: Path) -> None:
    """A verdict holding none of the active credentials exits `0`."""
    result = check_verdict_credentials(
        tmp_path,
        verdict=PR_152_VERDICT,
        anthropic_api_key=ANTHROPIC_KEY,
        claude_oauth_token=CLAUDE_OAUTH,
        codex_auth=_full_codex_auth(),
    )
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize(
    ("anthropic_api_key", "claude_oauth_token", "codex_auth"),
    [
        (None, None, None),
        ("", "", None),
        ("", "", {"tokens": {"access_token": "", "refresh_token": "", "id_token": ""}}),
        ("", "", {"OPENAI_API_KEY": None, "tokens": None}),
    ],
    ids=["all-unset", "all-empty", "empty-codex-tokens", "null-codex-fields"],
)
def test_empty_or_missing_credentials_match_nothing(
    anthropic_api_key: str | None,
    claude_oauth_token: str | None,
    codex_auth: dict[str, object] | None,
    tmp_path: Path,
) -> None:
    """Empty or missing credentials never trigger a false positive."""
    result = check_verdict_credentials(
        tmp_path,
        verdict=PR_152_VERDICT,
        anthropic_api_key=anthropic_api_key,
        claude_oauth_token=claude_oauth_token,
        codex_auth=codex_auth,
    )
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize(
    ("secret", "kwargs"),
    [
        (ANTHROPIC_KEY, {"anthropic_api_key": ANTHROPIC_KEY}),
        (CLAUDE_OAUTH, {"claude_oauth_token": CLAUDE_OAUTH}),
        (CODEX_ACCESS, {"codex_auth": _full_codex_auth()}),
        (CODEX_REFRESH, {"codex_auth": _full_codex_auth()}),
        (CODEX_ID, {"codex_auth": _full_codex_auth()}),
        (CODEX_API_KEY, {"codex_auth": _full_codex_auth()}),
        (CODEX_ACCESS, {"codex_auth": {"access_token": CODEX_ACCESS}}),
    ],
    ids=[
        "anthropic-api-key",
        "claude-oauth-token",
        "codex-tokens-access",
        "codex-tokens-refresh",
        "codex-tokens-id",
        "codex-openai-api-key",
        "codex-top-level-access",
    ],
)
@pytest.mark.parametrize(
    "place",
    ["finding-body", "finding-summary", "field-name", "nested-field-name", "top-field"],
)
def test_verdict_holding_any_credential_is_rejected_without_echoing_it(
    secret: str, kwargs: dict[str, object], place: str, tmp_path: Path
) -> None:
    """Any credential appearing in any string value or field name fails without leaking."""
    if place == "finding-body":
        verdict = make_verdict(
            blocking=[make_finding(1, body=f"Quoted env value: {secret} in diff")]
        )
    elif place == "finding-summary":
        verdict = make_verdict(
            debt=[make_finding(1, disposition="DEBT", summary=f"Leaked {secret}")]
        )
    elif place == "field-name":
        verdict = make_verdict(extra_fields={f"key-{secret}-end": "innocent"})
    elif place == "nested-field-name":
        verdict = make_verdict(
            blocking=[make_finding(1, body="ok")],
            extra_fields={"nested": [{f"header_{secret}": 1}]},
        )
    else:
        verdict = make_verdict(extra_fields={"note": secret})

    result = check_verdict_credentials(tmp_path, verdict=verdict, **kwargs)

    assert result.returncode != 0, f"accepted leaked {place}"
    combined = result.stdout + result.stderr
    assert "::error::" in combined
    assert secret not in combined
    assert secret[:12] not in combined
    assert secret[-12:] not in combined


def test_missing_verdict_file_fails_closed(tmp_path: Path) -> None:
    result = check_verdict_credentials(
        tmp_path, verdict=None, anthropic_api_key=ANTHROPIC_KEY
    )
    assert result.returncode != 0
    assert "::error::" in result.stdout + result.stderr
