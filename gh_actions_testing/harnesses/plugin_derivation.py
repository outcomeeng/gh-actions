"""Run a reusable workflow's plugin-derivation step over a consumer's settings.

The step reads the caller repository's `.claude/settings.json` from its
checkout and writes the plugin list it derived to the file `GITHUB_OUTPUT`
names. This harness stages a settings payload as that checkout, runs the step
as the workflow ships it, and reports what the step derived. It decides
nothing about what the derived list ought to hold.
"""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from pathlib import Path

from gh_actions_testing.harnesses.github_commands import (
    parse_heredoc_records,
    read_file_commands,
)
from gh_actions_testing.harnesses.workflow_steps import (
    fixture_path,
    read_step_shell,
    run_step_shell,
    step_carriers,
)

PLUGIN_DERIVATION_STEP = "Derive Claude plugins and marketplaces"
WORKFLOWS = step_carriers(
    PLUGIN_DERIVATION_STEP,
    "claude-code-review.yml",
    "claude.yml",
    "outcomeeng.yml",
)

PLUGINS_OUTPUT = "plugins"
MARKETPLACES_OUTPUT = "marketplaces"


@dataclass(frozen=True)
class DerivedPlugins:
    """What one run of the derivation step reported."""

    workflow: str
    returncode: int
    stderr: str
    plugins: tuple[str, ...]
    marketplaces: tuple[str, ...]


def derive_plugins(
    workflow: str,
    work_directory: Path,
    settings_payload: Path | None,
    extra_plugins: str = "",
    use_project_plugins: str = "true",
    plugin_marketplaces: str = "",
) -> DerivedPlugins:
    """Run the workflow's derivation step with the caller's project plugins opted in.

    `settings_payload` is copied to the checkout's `.claude/settings.json`; with
    none, the checkout holds no settings file. `extra_plugins` is the caller's
    space-separated input, and `use_project_plugins` its switch for the settings.
    """
    if settings_payload is not None:
        settings_home = work_directory / ".claude"
        settings_home.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(settings_payload, settings_home / "settings.json")

    output_file = work_directory / "github_output"
    output_file.touch()

    step = read_step_shell(workflow, PLUGIN_DERIVATION_STEP)
    result = run_step_shell(
        step,
        {
            "USE_PROJECT_PLUGINS": use_project_plugins,
            "PLUGIN_MARKETPLACES": plugin_marketplaces,
            "EXTRA_PLUGINS": extra_plugins,
            "GITHUB_OUTPUT": str(output_file),
        },
        working_directory=work_directory,
    )

    derived = parse_heredoc_records(read_file_commands(output_file))
    plugins, marketplaces = (
        tuple(line for line in derived.get(name, "").split("\n") if line)
        for name in (PLUGINS_OUTPUT, MARKETPLACES_OUTPUT)
    )
    return DerivedPlugins(
        workflow=workflow,
        returncode=result.returncode,
        stderr=result.stderr,
        plugins=plugins,
        marketplaces=marketplaces,
    )


def enabled_plugins(fixture: str) -> list[str]:
    """The plugins a settings fixture enables, read from the fixture itself."""
    payload = json.loads(fixture_path(fixture).read_text(encoding="utf-8"))
    return [name for name, value in payload["enabledPlugins"].items() if value is True]
