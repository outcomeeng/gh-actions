"""Run the verification host's steps that read the sealed review run.

`spx` is replaced by a stand-in that answers `spx verification run render` as
the real CLI does: it prints the journal of the run it is asked for and exits
0, whether that run is sealed or not, and for a run it does not know it prints
nothing to standard output, says so on standard error, and exits 1.
"""

from __future__ import annotations

import json
import os
import shlex
import stat
import subprocess
from dataclasses import dataclass
from pathlib import Path

from gh_actions_testing.generators.review_journals import (
    BASE_SHA,
    HEAD_SHA,
    RUN_TOKEN,
)
from gh_actions_testing.harnesses.github_commands import (
    parse_github_file_commands,
    read_file_commands,
)
from gh_actions_testing.harnesses.workflow_steps import read_step_shell, run_step_shell

WORKFLOW = "outcomeeng-verification.yml"
RESOLVE_STEP = "Resolve sealed review run"
GATE_STEP = "Gate check on sealed review verdict"


@dataclass(frozen=True)
class ResolvedRun:
    """How the resolving step ended, and the outputs it wrote."""

    process: subprocess.CompletedProcess[str]
    outputs: dict[str, str]


def _stage_spx(bin_dir: Path, scope: str, journals: dict[str, object]) -> None:
    """Stage an `spx` that knows the journals of these run tokens for one scope."""
    bin_dir.mkdir()
    cases = []
    for index, (token, journal) in enumerate(journals.items()):
        path = bin_dir / f"journal-{index}.json"
        path.write_text(json.dumps(journal) + "\n", encoding="utf-8")
        call = f"review changeset {scope} {token}"
        cases.append(f"  {shlex.quote(call)}) cat {shlex.quote(str(path))} ;;\n")
    script = (
        "#!/bin/sh\n"
        '[ "$1 $2 $3" = "verification run render" ] || exit 64\n'
        "shift 3\n"
        "while [ $# -gt 0 ]; do\n"
        '  case "$1" in\n'
        '    --verification-type) type="$2" ;;\n'
        '    --scope-type) kind="$2" ;;\n'
        '    --scope) scope="$2" ;;\n'
        '    --run) run="$2" ;;\n'
        "    *) exit 64 ;;\n"
        "  esac\n"
        "  shift 2 || exit 64\n"
        "done\n"
        'case "$type $kind $scope $run" in\n'
        + "".join(cases)
        + '  *) echo "spx verification run could not locate the requested run" >&2\n'
        "     exit 1 ;;\n"
        "esac\n"
    )
    spx = bin_dir / "spx"
    spx.write_text(script, encoding="utf-8")
    spx.chmod(spx.stat().st_mode | stat.S_IXUSR)


def resolve_sealed_run(
    work_dir: Path,
    *,
    base: str,
    head: str,
    agent_output: str | None,
    journals: dict[str, object],
) -> ResolvedRun:
    """Execute the shipped step after an agent run that printed `agent_output`.

    With None the agent left no output file. `journals` holds, by run token, what
    `spx` renders for the scope `<base>..<head>`.
    """
    runner_temp = work_dir / "temp"
    runner_temp.mkdir()
    github_output = work_dir / "github_output"
    github_output.touch()
    if agent_output is not None:
        (runner_temp / "outcomeeng-verification-output.txt").write_text(
            agent_output, encoding="utf-8"
        )
    bin_dir = work_dir / "bin"
    _stage_spx(bin_dir, f"{base}..{head}", journals)

    process = run_step_shell(
        read_step_shell(WORKFLOW, RESOLVE_STEP),
        {
            "PATH": f"{bin_dir}:{os.environ.get('PATH', '')}",
            "RUNNER_TEMP": str(runner_temp),
            "GITHUB_OUTPUT": str(github_output),
            "BASE_REF": base,
            "HEAD_REF": head,
        },
    )
    return ResolvedRun(
        process=process,
        outputs=parse_github_file_commands(read_file_commands(github_output)),
    )


def resolve_run(
    work_dir: Path,
    journal: dict[str, object],
    agent_output: str | None = f"Sealed review run token: {RUN_TOKEN}\n",
) -> ResolvedRun:
    """Execute the shipped step over the one run that `spx` knows, `RUN_TOKEN`."""
    return resolve_sealed_run(
        work_dir,
        base=BASE_SHA,
        head=HEAD_SHA,
        agent_output=agent_output,
        journals={RUN_TOKEN: journal},
    )


def gate_on_verdict(
    *,
    verdict: str,
    head_ref: str = HEAD_SHA,
    scope: str = f"{BASE_SHA}..{HEAD_SHA}",
    reviewed_head: str = HEAD_SHA,
) -> subprocess.CompletedProcess[str]:
    """Execute the shipped step that turns a posted verdict into the check's result."""
    return run_step_shell(
        read_step_shell(WORKFLOW, GATE_STEP),
        {
            "HEAD_REF": head_ref,
            "SCOPE": scope,
            "REVIEWED_HEAD": reviewed_head,
            "VERDICT": verdict,
        },
    )
