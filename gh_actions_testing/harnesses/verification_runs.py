"""Stage saved verification runs behind an `spx` stub for workflow shell steps.

The stub answers the two queries a host step can ask about saved runs. `paths`
names the directory a run of one type is written to, and `render` projects one
run. As the real command does, `render` refuses a run whose recorded type or
scope differs from the selector, and it renders an unsealed run with
`sealed: false`.
"""

from __future__ import annotations

import json
import stat
import sys
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class SavedRun:
    """One verification run as the agent run left it on disk."""

    token: str
    scope: str
    verification_type: str = "review"
    sealed: bool = True
    terminal_status: str | None = "approved"
    events: tuple[dict[str, object], ...] = field(default=())


def stage_saved_runs(work_dir: Path, runs: Iterable[SavedRun]) -> Path:
    """Write the runs and an `spx` stub that reads them; return the stub's directory."""
    branch_dir = work_dir / ".spx" / "branch" / "detached-example"
    records = work_dir / "spx_runs.json"
    serialized = []
    for run in runs:
        runs_dir = branch_dir / run.verification_type / "runs"
        runs_dir.mkdir(parents=True, exist_ok=True)
        journal = runs_dir / f"run-{run.token}.jsonl"
        journal.write_text("", encoding="utf-8")
        if run.sealed:
            Path(f"{journal}.sealed").touch()
        serialized.append(
            {
                "type": run.verification_type,
                "scope": run.scope,
                "projection": {
                    "runToken": run.token,
                    "sealed": run.sealed,
                    "terminalStatus": run.terminal_status if run.sealed else None,
                    "findings": {},
                    "events": list(run.events),
                },
            }
        )
    records.write_text(json.dumps(serialized), encoding="utf-8")

    bin_dir = work_dir / "bin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    stub = bin_dir / "spx"
    stub.write_text(
        f"""#!{sys.executable}
import json
import sys
from pathlib import Path

branch_dir = Path({str(branch_dir)!r})
records = json.loads(Path({str(records)!r}).read_text(encoding="utf-8"))
argv = sys.argv[1:]
if argv[:2] != ["verification", "run"] or len(argv) < 3:
    sys.exit(f"unexpected spx command: {{argv!r}}")
options = dict(zip(argv[3::2], argv[4::2]))
kind = options.get("--verification-type")
if argv[2] == "paths":
    path = str(branch_dir / kind / "runs")
    print(json.dumps({{"writeDirectories": [
        {{"role": "journal-runs", "path": path}},
        {{"role": "payloads", "path": str(branch_dir / kind / "payloads")}},
    ]}}))
elif argv[2] == "render":
    for record in records:
        if record["projection"]["runToken"] != options.get("--run"):
            continue
        if record["type"] == kind and record["scope"] == options.get("--scope"):
            print(json.dumps(record["projection"]))
            sys.exit(0)
        sys.exit("spx verification run selector does not match the recorded run")
    sys.exit("spx verification run was not found")
else:
    sys.exit(f"unexpected spx command: {{argv!r}}")
""",
        encoding="utf-8",
    )
    stub.chmod(stub.stat().st_mode | stat.S_IXUSR)
    return bin_dir
