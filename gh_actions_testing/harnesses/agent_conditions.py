"""Run the verification host's condition step against checks that change over time.

The step sees a clock that only its own sleeping moves, so a wait of half an
hour takes no time, and what it sleeps is what the evidence reads.
"""

from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from gh_actions_testing.harnesses.workflow_steps import read_step_shell, run_step_shell

WORKFLOW = "outcomeeng-verification.yml"
STEP = "Require a ready pull request and a green check"
REPO = "acme/widget"
HEAD_SHA = "0123456789abcdef0123456789abcdef01234567"


@dataclass(frozen=True)
class CheckRun:
    """One check run on a commit, as GitHub reports it from ``since`` on."""

    name: str
    status: str = "completed"
    conclusion: str | None = "success"
    since: int = 0
    until: int | None = None
    superseded: bool = False
    sha: str = HEAD_SHA


@dataclass(frozen=True)
class Outcome:
    """How the step ended, the seconds it slept, and how often it asked."""

    returncode: int
    stdout: str
    stderr: str
    slept: int
    requests: int

    @property
    def errors(self) -> list[str]:
        """Every line that GitHub renders as an error annotation."""
        return [
            line for line in self.stdout.splitlines() if line.startswith("::error::")
        ]


# Answers `gh api` for check runs only, filters them as GitHub does by the
# commit, `check_name` and `filter`, and applies the step's own `--jq` with jq.
GH_STUB = f"""#!{sys.executable}
import json, subprocess, sys
from pathlib import Path

state = Path(__file__).resolve().parent.parent
now = int((state / "clock").read_text())
with (state / "requests").open("a") as log:
    log.write("asked\\n")
if now < json.loads((state / "outage").read_text()):
    sys.exit("gh: Server Error (HTTP 502)")
argv = sys.argv[1:]
fields = dict(argv[i + 1].split("=", 1) for i, arg in enumerate(argv) if arg == "-f")
if fields and argv[argv.index("--method") + 1] != "GET":
    sys.exit("gh: fields need the method GET here")
[path] = [arg for arg in argv if arg.startswith("repos/")]
page = []
for run in json.loads((state / "runs.json").read_text()):
    if path != "repos/" + run["repo"] + "/commits/" + run["sha"] + "/check-runs":
        continue
    if run["name"] != fields.get("check_name", run["name"]):
        continue
    if run["superseded"] and fields.get("filter", "latest") == "latest":
        continue
    if run["since"] <= now and (run["until"] is None or now < run["until"]):
        page.append(run)
jq = argv[argv.index("--jq") + 1]
body = json.dumps(dict(total_count=len(page), check_runs=page))
sys.exit(subprocess.run(["jq", "-r", jq], input=body, text=True).returncode)
"""

# Shell builtins alone, because a long wait calls both at every request.
SLEEP_STUB = """#!/bin/sh
clock="${0%/*}/../clock"
read -r now < "$clock"
echo "$((now + $1))" > "$clock"
"""

DATE_STUB = """#!/bin/sh
[ "$*" = "+%s" ] || exit 97
read -r now < "${0%/*}/../clock"
echo "$now"
"""


def judge(
    work_dir: Path,
    *,
    draft: bool = False,
    required_check: str = "",
    runs: Sequence[CheckRun] = (),
    timeout_minutes: str = "30",
    outage_seconds: int = 0,
) -> Outcome:
    """Execute the shipped step for one pull request and the checks on its head."""
    bin_dir = work_dir / "bin"
    bin_dir.mkdir()
    for name, body in (("gh", GH_STUB), ("sleep", SLEEP_STUB), ("date", DATE_STUB)):
        stub = bin_dir / name
        stub.write_text(body, encoding="utf-8")
        stub.chmod(stub.stat().st_mode | stat.S_IXUSR)
    clock = work_dir / "clock"
    clock.write_text("0\n", encoding="utf-8")
    requests = work_dir / "requests"
    requests.touch()
    (work_dir / "outage").write_text(json.dumps(outage_seconds), encoding="utf-8")
    (work_dir / "runs.json").write_text(
        json.dumps([{"repo": REPO, **vars(run)} for run in runs]), encoding="utf-8"
    )
    process: subprocess.CompletedProcess[str] = run_step_shell(
        read_step_shell(WORKFLOW, STEP),
        {
            "PATH": f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}",
            "GH_TOKEN": "test-token",
            "REPO": REPO,
            "HEAD_SHA": HEAD_SHA,
            "IS_DRAFT": json.dumps(draft),
            "REQUIRED_CHECK": required_check,
            "TIMEOUT_MINUTES": timeout_minutes,
        },
        working_directory=work_dir,
    )
    return Outcome(
        returncode=process.returncode,
        stdout=process.stdout,
        stderr=process.stderr,
        slept=int(clock.read_text(encoding="utf-8")),
        requests=len(requests.read_text(encoding="utf-8").splitlines()),
    )
