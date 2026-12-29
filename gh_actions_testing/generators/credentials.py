"""Inert fixture credentials and Codex login payloads for credential-leak checks."""

from __future__ import annotations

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
REGEX_SECRET = r"cred+dot.star*[slash\end-12345"
REGEX_DECOY_SECRET = "a+b.c*d-01234567890123"
REGEX_DECOY_MATCH = "aaabXd-01234567890123"
MULTIBYTE_19 = "\u00e9" * 19


def pat_codex_auth() -> dict[str, object]:
    """Build a Codex `auth.json` holding `personal_access_token`."""
    return {
        "auth_mode": "chatgpt",
        "personal_access_token": CODEX_PAT,
        "last_refresh": EXCLUDED_REFRESH,
        "email": EXCLUDED_EMAIL,
        LONG_FIELD_NAME: "short",
    }


def identity_str_codex_auth() -> dict[str, object]:
    """Build a Codex `auth.json` holding `agent_identity` as a string."""
    return {
        "auth_mode": "agent",
        "agent_identity": CODEX_IDENTITY_STR,
        "last_refresh": EXCLUDED_REFRESH,
        "email": EXCLUDED_EMAIL,
    }


def identity_obj_codex_auth() -> dict[str, object]:
    """Build a Codex `auth.json` holding `agent_identity` as a nested object plus `tokens`."""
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
