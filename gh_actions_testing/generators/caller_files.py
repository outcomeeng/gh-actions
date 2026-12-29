"""Generate what GitHub answers about a caller's workflow file across three commits."""

from __future__ import annotations

import base64

from gh_actions_testing.harnesses.gh_stub import (
    GhEndpoint,
    GhRoute,
    contents_endpoint,
    http_error,
    json_route,
)

REPO = "acme/widget"
CALLER_PATH = ".github/workflows/nested/verify.yml"
HEAD_SHA = "1" * 40
WORKFLOW_SHA = "2" * 40
DEFAULT_BRANCH = "main"
VALID_SKILL_SHA = "a" * 40
BLOB_SHA = "89abcdef0123456789abcdef0123456789abcdef"
HEAD_BLOB_SHA = "fedcba9876543210fedcba9876543210fedcba98"
WORKFLOW_BLOB_SHA = "11223344556677889900aabbccddeeff00112233"
DEFAULT_BLOB_SHA = "0123456789abcdef0123456789abcdef01234567"
REGULAR_WORKFLOW_TEXT = "name: caller\non: pull_request\n"
BETA_WORKFLOW_TEXT = "name: caller\n# BETA TESTER: preview enabled\non: pull_request\n"
MARKER = "# BETA TESTER:"


def encoded_content(text: str) -> str:
    """The `content` field: base64 in lines of 60 characters, then an empty line."""
    encoded = base64.b64encode(text.encode("utf-8")).decode("ascii")
    lines = [encoded[start : start + 60] for start in range(0, len(encoded), 60)]
    return "\n".join(lines) + "\n\n"


def _sha_json_value(blob: str) -> str | None:
    return None if blob == "null" else blob


def caller_routes(
    *,
    head_sha_blob: str | None = BLOB_SHA,
    workflow_sha_blob: str | None = BLOB_SHA,
    default_sha_blob: str | None = BLOB_SHA,
    head_content_text: str | None = REGULAR_WORKFLOW_TEXT,
    caller_path: str = CALLER_PATH,
    default_branch: str = DEFAULT_BRANCH,
    workflow_sha: str = WORKFLOW_SHA,
    repo_route: GhRoute | None = None,
    head_content_route: GhRoute | None = None,
    head_sha_route: GhRoute | None = None,
    workflow_sha_route: GhRoute | None = None,
    default_sha_route: GhRoute | None = None,
) -> dict[tuple[str | GhEndpoint, str | None], GhRoute]:
    head_endpoint = contents_endpoint(REPO, caller_path, HEAD_SHA)
    workflow_endpoint = contents_endpoint(REPO, caller_path, workflow_sha)
    default_endpoint = contents_endpoint(REPO, caller_path, default_branch)
    not_found = http_error("Not Found", 404)

    routes: dict[tuple[str | GhEndpoint, str | None], GhRoute] = {
        (f"repos/{REPO}", None): repo_route
        or json_route({"default_branch": default_branch}),
        (workflow_endpoint, None): workflow_sha_route
        or (
            json_route({"sha": _sha_json_value(workflow_sha_blob)})
            if workflow_sha_blob is not None
            else not_found
        ),
        (default_endpoint, None): default_sha_route
        or (
            json_route({"sha": _sha_json_value(default_sha_blob)})
            if default_sha_blob is not None
            else not_found
        ),
    }

    if head_sha_route is None and head_content_route is None:
        if head_sha_blob is None and head_content_text is None:
            routes[(head_endpoint, None)] = not_found
        elif head_sha_blob is not None and head_content_text is not None:
            routes[(head_endpoint, None)] = json_route(
                {
                    "sha": _sha_json_value(head_sha_blob),
                    "content": encoded_content(head_content_text),
                }
            )
        else:
            routes[(head_endpoint, ".sha")] = (
                json_route({"sha": _sha_json_value(head_sha_blob)})
                if head_sha_blob is not None
                else not_found
            )
            routes[(head_endpoint, ".content")] = (
                json_route({"content": encoded_content(head_content_text)})
                if head_content_text is not None
                else not_found
            )
    else:
        routes[(head_endpoint, ".sha")] = head_sha_route or (
            json_route({"sha": _sha_json_value(head_sha_blob)})
            if head_sha_blob is not None
            else not_found
        )
        routes[(head_endpoint, ".content")] = head_content_route or (
            json_route({"content": encoded_content(head_content_text)})
            if head_content_text is not None
            else not_found
        )
    return routes
