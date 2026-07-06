"""GitHub I/O boundary — fetch PR issue comments through the gh CLI.

Isolated from parsing so the pure transforms in `parse` and `classify` stay
network-free and testable with injected fixtures.
"""

from __future__ import annotations

import json
import subprocess


class GhError(RuntimeError):
    """Raised when the gh CLI fails for a repo/PR request."""


def fetch_pr_comments(repo: str, pr: int) -> list[dict]:
    """Return every issue comment on `repo`#`pr` as dicts, via `gh api --paginate`.

    Each element is emitted as one compact JSON object per line (jq `.[]`), so the
    stream parses line-by-line regardless of how many pages gh fetched.
    """
    proc = subprocess.run(
        [
            "gh", "api", f"repos/{repo}/issues/{pr}/comments", "--paginate",
            "--jq", ".[] | {id, created_at, url: .html_url, login: .user.login, body}",
        ],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise GhError(f"gh api failed for {repo}#{pr}: {proc.stderr.strip()}")
    return [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
