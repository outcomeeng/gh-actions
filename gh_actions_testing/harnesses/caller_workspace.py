"""Harness for staging caller-workflow manifests and workspaces under test roots.

Defines workspace file paths and valid workflow/README templates independently
of ``gh_actions.caller_workflows``, allowing property and compliance tests to
exercise ``load_manifest`` and CLI commands on isolated temporary directories
and verify zero file mutation on rejected runs.
"""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from gh_actions_testing.generators.caller_manifests import (
    DEFAULT_VALID_SHA,
    valid_manifest_yaml,
)
from gh_actions_testing.generators.pinned_callers import (
    CALLED_WORKFLOW,
    TIMEOUT_INPUT,
    job,
    snippet,
)

MANIFEST_REL_PATH: Final = Path("examples/caller-workflows/manifest.yaml")
EXAMPLE_REL_PATH: Final = Path("examples/caller-workflows/example.yml")
REUSABLE_REL_PATH: Final = Path(".github/workflows/example.yml")
README_REL_PATH: Final = Path("README.md")


@dataclass(frozen=True)
class StagedCallerWorkspace:
    """Paths and tracked files for a staged caller-workflow test workspace."""

    root: Path
    manifest_path: Path
    example_path: Path
    reusable_path: Path
    readme_path: Path
    expected_sha: str

    def read_snapshot(self) -> dict[Path, bytes]:
        """Read exact raw bytes for every staged workspace file."""
        return {
            path: path.read_bytes()
            for path in (
                self.manifest_path,
                self.example_path,
                self.reusable_path,
                self.readme_path,
            )
        }


def stage_manifest_only(root: Path, manifest_text: str) -> Path:
    """Write ``manifest_text`` to the manifest location inside ``root``."""
    manifest_path = root / MANIFEST_REL_PATH
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(manifest_text, encoding="utf-8")
    return manifest_path


def stage_caller_workspace(
    root: Path,
    *,
    expected_sha: str = DEFAULT_VALID_SHA,
) -> StagedCallerWorkspace:
    """Stage a valid caller-workflow manifest, example, reusable, and README."""
    manifest_path = stage_manifest_only(
        root, valid_manifest_yaml(default_expected_sha=expected_sha)
    )

    example_path = root / EXAMPLE_REL_PATH
    example_path.parent.mkdir(parents=True, exist_ok=True)
    example_path.write_text(
        "\n".join(
            [
                "jobs:",
                "  call:",
                f"    uses: outcomeeng/gh-actions/.github/workflows/example.yml@{expected_sha} # main",
                "    with:",
                "      timeout_minutes: ${{ vars.OUTCOMEENG_EXAMPLE_TIMEOUT_MINUTES || '30' }}",
                "",
            ]
        ),
        encoding="utf-8",
    )

    reusable_path = root / REUSABLE_REL_PATH
    reusable_path.parent.mkdir(parents=True, exist_ok=True)
    reusable_path.write_text(
        (
            "on:\n"
            "  workflow_call:\n"
            "    inputs:\n"
            "      timeout_minutes:\n"
            "        required: false\n"
            "        type: string\n"
            '        default: "30"\n'
            "jobs:\n"
            "  invoke:\n"
            "    steps:\n"
            "      - timeout-minutes: ${{ fromJSON(inputs.timeout_minutes || '30') }}\n"
        ),
        encoding="utf-8",
    )

    readme_path = root / README_REL_PATH
    readme_path.write_text(
        "```yaml\n"
        f"uses: outcomeeng/gh-actions/.github/workflows/example.yml@{expected_sha} # main\n"
        "```\n",
        encoding="utf-8",
    )

    return StagedCallerWorkspace(
        root=root,
        manifest_path=manifest_path,
        example_path=example_path,
        reusable_path=reusable_path,
        readme_path=readme_path,
        expected_sha=expected_sha,
    )


class CallerRepository:
    """A Git repository whose callers pin one of its own commits."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self._git("init", "--quiet", "--initial-branch=main")

    def commit(self) -> str:
        """Commit every file, or nothing new, and return the full commit SHA."""
        self._git("add", "--all")
        self._git("commit", "--quiet", "--allow-empty", "--message=test commit")
        return self._git("rev-parse", "HEAD")

    def commit_reusable(self, text: str) -> str:
        """Commit ``text`` as the reusable workflow and return the commit SHA."""
        self._write(REUSABLE_REL_PATH, text)
        return self.commit()

    def commit_outside_history(self) -> str:
        """Commit the current files on a branch that ``main`` does not contain."""
        self._git("switch", "--quiet", "--create", "side")
        sha = self.commit()
        self._git("switch", "--quiet", "main")
        return sha

    def pin_callers(
        self,
        sha: str,
        *,
        template: str | None = None,
        readme: str | None = None,
        manifest_sha: str | None = None,
    ) -> None:
        """Write both callers with ``<pin>`` in their texts set to ``sha``.

        By default the template passes its timeout alone, and the README shows
        two jobs that pass nothing.
        """
        stage_caller_workspace(self.root, expected_sha=manifest_sha or sha)
        plain = snippet("backticks", job())
        callers = {
            EXAMPLE_REL_PATH: template or f"{job()}    with:\n      {TIMEOUT_INPUT}\n",
            README_REL_PATH: readme or f"Copy this:\n\n{plain}\nOr this:\n\n{plain}",
        }
        for path, caller in callers.items():
            self._write(path, caller.replace("<pin>", f"{CALLED_WORKFLOW}@{sha}"))

    def remove_template(self) -> None:
        """Take the caller template away while the manifest still names it."""
        (self.root / EXAMPLE_REL_PATH).unlink()

    def _write(self, rel_path: Path, text: str) -> None:
        path = self.root / rel_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def _git(self, *args: str) -> str:
        return subprocess.run(
            ["git", *args],
            cwd=self.root,
            check=True,
            text=True,
            capture_output=True,
            env={
                "PATH": os.environ.get("PATH", ""),
                "HOME": str(self.root),
                "GIT_CONFIG_GLOBAL": os.devnull,
                "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_AUTHOR_NAME": "Tests",
                "GIT_AUTHOR_EMAIL": "tests@example.invalid",
                "GIT_COMMITTER_NAME": "Tests",
                "GIT_COMMITTER_EMAIL": "tests@example.invalid",
            },
        ).stdout.strip()
