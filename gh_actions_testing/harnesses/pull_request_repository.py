"""Build a Git repository as a full-history pull-request checkout leaves it.

The checkout stands on the merge commit GitHub makes of the head and the base
branch, and the base branch is known only through its remote-tracking ref. The
merge commit always holds the tip of the base branch, so a step that asks about
the checked-out commit in place of the pull-request head gets a different
answer here, as it would on a runner.
"""

from __future__ import annotations

import os
import subprocess
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

_IDENTITY = {
    "GIT_AUTHOR_NAME": "Example",
    "GIT_AUTHOR_EMAIL": "example@example.com",
    "GIT_COMMITTER_NAME": "Example",
    "GIT_COMMITTER_EMAIL": "example@example.com",
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_SYSTEM": os.devnull,
}


@dataclass(frozen=True)
class PullRequestRepository:
    """The checkout with the commits a base-tip question is about."""

    root: Path
    base_branch: str
    head: str
    tip: str


def _git(root: Path, *args: str, stdin: str = "") -> str:
    completed = subprocess.run(  # noqa: S603 - fixed program, arguments from the harness
        ["git", *args],  # noqa: S607
        cwd=root,
        env={"PATH": os.environ.get("PATH", ""), **_IDENTITY},
        input=stdin.encode(),
        capture_output=True,
        check=True,
    )
    return completed.stdout.decode().strip()


def stage_pull_request(
    root: Path,
    *,
    base_branch: str = "main",
    base_subjects: Sequence[str] = (),
    head_has_tip: bool = False,
) -> PullRequestRepository:
    """Commit `base_subjects` to the base branch after the head branched off.

    With `head_has_tip`, the head then merges the base branch, so it lacks none
    of those commits. Messages are stored as given, control characters included.
    """
    root.mkdir(parents=True, exist_ok=True)
    _git(root, "init", "--quiet")
    tree = _git(root, "mktree")

    def commit(message: str, *parents: str) -> str:
        parent_args = [arg for parent in parents for arg in ("-p", parent)]
        return _git(root, "commit-tree", tree, *parent_args, stdin=message)

    fork_point = commit("chore: start")
    head = commit("feat: change", fork_point)
    tip = fork_point
    for subject in base_subjects:
        tip = commit(subject, tip)
    if head_has_tip:
        head = commit("chore: bring the base branch in", head, tip)

    _git(root, "update-ref", f"refs/remotes/origin/{base_branch}", tip)
    checked_out = commit("chore: test merge", tip, head)
    _git(root, "update-ref", "--no-deref", "HEAD", checked_out)
    return PullRequestRepository(root, base_branch, head, tip)
