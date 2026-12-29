"""Stage isolated executable stubs and mock `gh api` responses for workflow shell steps."""

from __future__ import annotations

import json
import stat
import sys
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import parse_qs


@dataclass(frozen=True)
class GhRoute:
    """Canned response for one `gh api` endpoint and optional `--jq` expression."""

    returncode: int = 0
    stdout: str = ""
    stderr: str = ""


@dataclass(frozen=True)
class GhEndpoint:
    """Logical GitHub REST resource after URL parsing and percent-decoding."""

    segments: tuple[str, ...]
    query: tuple[tuple[str, str], ...] = ()


def contents_endpoint(repo: str, path: str, ref: str | None = None) -> GhEndpoint:
    """Build the logical Contents API resource for `path` in `repo` at `ref`."""
    owner, name = repo.split("/", 1)
    segments = ("repos", owner, name, "contents", *path.split("/"))
    query = (("ref", ref),) if ref is not None else ()
    return GhEndpoint(segments=segments, query=query)


def _normalize_route_endpoint(
    endpoint: str | GhEndpoint,
) -> tuple[list[str], dict[str, str]]:
    if isinstance(endpoint, GhEndpoint):
        return list(endpoint.segments), dict(endpoint.query)
    raw_path, _, raw_query = endpoint.partition("?")
    segments = raw_path.split("/")
    parsed = parse_qs(raw_query, keep_blank_values=True)
    query = {key: vals[0] for key, vals in parsed.items()}
    return segments, query


def http_error(message: str, status: int) -> GhRoute:
    """What `gh api` does when GitHub answers with an error.

    With a message, it prints the error body to standard output (also under
    `--jq`), writes `gh: <message> (HTTP <status>)` to standard error, and
    exits 1. Without a message, `gh` writes `gh: HTTP <status>` and exits 1.
    """
    if not message:
        return GhRoute(
            returncode=1,
            stdout="",
            stderr=f"gh: HTTP {status}\n",
        )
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
    routes: Mapping[tuple[str | GhEndpoint, str | None], GhRoute],
) -> tuple[Path, Path]:
    """Stage a `gh` executable stub inside `work_dir/bin` backed by `routes`.

    Every `gh` invocation records its argument vector as JSONL to `call_log`,
    leaving the workflow step's own environment free of test-harness variables.
    The stub expands `gh` path placeholders (`{owner}`, `{repo}`, `{branch}`,
    `:owner`, `:repo`, `:branch`) before URL parsing, strips fragments, splits
    query parameters, percent-decodes path segments and query values, resolves
    an absent or empty `ref` on Contents endpoints to the repository's default
    branch, and records every unmatched call to `gh_unmatched.jsonl`.
    """
    bin_dir = work_dir / "bin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    config_path = work_dir / "gh_routes.json"
    call_log = work_dir / "gh_calls.jsonl"
    unmatched_log = work_dir / "gh_unmatched.jsonl"

    serialized = []
    for (endpoint, jq_expr), route in routes.items():
        segments, query = _normalize_route_endpoint(endpoint)
        serialized.append(
            {
                "segments": segments,
                "query": query,
                "jq": jq_expr,
                "returncode": route.returncode,
                "stdout": route.stdout,
                "stderr": route.stderr,
            }
        )
    config_path.write_text(json.dumps(serialized), encoding="utf-8")

    stub_script = f"""#!{sys.executable}
import json
import re
import sys
from pathlib import Path
from urllib.parse import parse_qs, unquote

config_path = Path({str(config_path)!r})
call_log = Path({str(call_log)!r})
unmatched_log = Path({str(unmatched_log)!r})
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

# Resolve repository context for `gh api` placeholder expansion.
placeholder_owner = ""
placeholder_repo = ""
placeholder_branch = ""
for entry in routes:
    segs = entry["segments"]
    if len(segs) == 3 and segs[0] == "repos":
        placeholder_owner, placeholder_repo = segs[1], segs[2]
        if entry["jq"] == ".default_branch" and entry["returncode"] == 0:
            candidate = entry["stdout"].strip()
            if candidate and candidate != "null":
                placeholder_branch = candidate
        break

before_frag = endpoint.split("#", 1)[0]
raw_path_part, sep_q, raw_query_part = before_frag.partition("?")
expanded_segments = []
for seg in raw_path_part.split("/"):
    if placeholder_owner:
        seg = seg.replace("{{owner}}", placeholder_owner)
        seg = re.sub(r"^:owner(?=$|\\.)", placeholder_owner, seg)
    if placeholder_repo:
        seg = seg.replace("{{repo}}", placeholder_repo)
        seg = re.sub(r"^:repo(?=$|\\.)", placeholder_repo, seg)
    if placeholder_branch:
        seg = seg.replace("{{branch}}", placeholder_branch)
        seg = re.sub(r"^:branch(?=$|\\.)", placeholder_branch, seg)
    expanded_segments.append(seg)
expanded_path = "/".join(expanded_segments)
expanded_before_frag = expanded_path + (sep_q + raw_query_part if sep_q else "")

if re.search(r"%(?![0-9A-Fa-f]{{2}})", expanded_before_frag):
    sys.stderr.write(f'gh: parse "{{endpoint}}": invalid URL escape\\n')
    sys.exit(1)
if any(ch in expanded_before_frag for ch in " \\t\\r\\n"):
    sys.stderr.write(f'gh: parse "{{endpoint}}": invalid character in URL\\n')
    sys.exit(1)

raw_path, _, raw_query = expanded_before_frag.partition("?")
segments = [unquote(seg) for seg in raw_path.split("/")]
parsed_qs = parse_qs(raw_query, keep_blank_values=True)
query = {{key: vals[0] for key, vals in parsed_qs.items()}}

is_contents = (
    len(segments) >= 5 and segments[0] == "repos" and segments[3] == "contents"
)
if is_contents and not query.get("ref"):
    repo_segments = segments[:3]
    for entry in routes:
        if (
            entry["segments"] == repo_segments
            and entry["jq"] == ".default_branch"
            and entry["returncode"] == 0
        ):
            default_branch = entry["stdout"].strip()
            if default_branch and default_branch != "null":
                query["ref"] = default_branch
            break


def matches_resource(entry):
    if entry["segments"] != segments:
        return False
    if is_contents:
        return entry["query"].get("ref") == query.get("ref")
    return entry["query"] == query


match = None
for entry in routes:
    if matches_resource(entry) and entry["jq"] == jq_expr:
        match = entry
        break
if match is None:
    for entry in routes:
        if matches_resource(entry) and entry["jq"] is None:
            match = entry
            break

if match is None:
    with unmatched_log.open("a", encoding="utf-8") as handle:
        handle.write(
            json.dumps(
                {{
                    "endpoint": endpoint,
                    "segments": segments,
                    "query": query,
                    "jq": jq_expr,
                }}
            )
            + "\\n"
        )
    sys.stderr.write(
        f"unmatched gh api call: endpoint={{endpoint!r}} segments={{segments!r}} query={{query!r}} jq={{jq_expr!r}}\\n"
    )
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


def read_unmatched_gh_calls(work_dir: Path) -> list[dict[str, object]]:
    """Read any unmatched `gh api` calls recorded inside `work_dir`."""
    unmatched_log = work_dir / "gh_unmatched.jsonl"
    if not unmatched_log.exists():
        return []
    return [
        json.loads(line)
        for line in unmatched_log.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
