"""Stage isolated executable stubs and mock `gh api` responses for workflow shell steps."""

from __future__ import annotations

import json
import stat
import sys
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class GhRoute:
    """Canned response for one `gh api` endpoint and optional `--jq` expression."""

    returncode: int = 0
    stdout: str = ""
    stderr: str = ""


def http_error(message: str, status: int) -> GhRoute:
    """What `gh api` does when GitHub answers with an error.

    It prints the error body to standard output, also under `--jq`, names the
    message and the status on standard error, and exits 1.
    """
    return GhRoute(
        returncode=1,
        stdout=json.dumps({"message": message, "status": str(status)}),
        stderr=f"gh: {message} (HTTP {status})\n",
    )


def stage_command_stubs(bin_dir: Path, commands: Iterable[str]) -> Path:
    """Create executable stub binaries for the named commands inside `bin_dir`."""
    bin_dir.mkdir(parents=True, exist_ok=True)
    for name in commands:
        target = bin_dir / name
        target.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        target.chmod(target.stat().st_mode | stat.S_IXUSR)
    return bin_dir


def stage_gh_api_stub(
    work_dir: Path,
    routes: Mapping[tuple[str, str | None], GhRoute],
) -> tuple[Path, Path]:
    """Stage a `gh` executable stub inside `work_dir/bin` backed by `routes`.

    Every `gh` invocation records its argument vector as JSONL to `call_log`,
    leaving the workflow step's own environment free of test-harness variables.
    """
    bin_dir = work_dir / "bin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    config_path = work_dir / "gh_routes.json"
    call_log = work_dir / "gh_calls.jsonl"

    serialized = [
        {
            "endpoint": endpoint,
            "jq": jq_expr,
            "returncode": route.returncode,
            "stdout": route.stdout,
            "stderr": route.stderr,
        }
        for (endpoint, jq_expr), route in routes.items()
    ]
    config_path.write_text(json.dumps(serialized), encoding="utf-8")

    stub_script = f"""#!{sys.executable}
import json
import sys
from pathlib import Path

config_path = Path({str(config_path)!r})
call_log = Path({str(call_log)!r})
argv = sys.argv[1:]

with call_log.open("a", encoding="utf-8") as handle:
    handle.write(json.dumps(argv) + "\\n")

if not argv or argv[0] != "api":
    sys.stderr.write(f"unexpected gh subcommand: {{argv!r}}\\n")
    sys.exit(98)

endpoint = argv[1] if len(argv) > 1 else ""
jq_expr = None
if "--jq" in argv:
    idx = argv.index("--jq")
    if idx + 1 < len(argv):
        jq_expr = argv[idx + 1]

routes = json.loads(config_path.read_text(encoding="utf-8"))
match = None
for entry in routes:
    if entry["endpoint"] == endpoint and entry["jq"] == jq_expr:
        match = entry
        break
if match is None:
    for entry in routes:
        if entry["endpoint"] == endpoint and entry["jq"] is None:
            match = entry
            break

if match is None:
    sys.stderr.write(f"unmatched gh api call: endpoint={{endpoint!r}} jq={{jq_expr!r}}\\n")
    sys.exit(99)

sys.stdout.write(match["stdout"])
sys.stderr.write(match["stderr"])
sys.exit(match["returncode"])
"""
    gh_path = bin_dir / "gh"
    gh_path.write_text(stub_script, encoding="utf-8")
    gh_path.chmod(gh_path.stat().st_mode | stat.S_IXUSR)
    return bin_dir, call_log


def read_gh_calls(call_log: Path) -> list[list[str]]:
    """Read recorded `gh` CLI argument vectors from `call_log`."""
    if not call_log.exists():
        return []
    return [
        json.loads(line)
        for line in call_log.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
