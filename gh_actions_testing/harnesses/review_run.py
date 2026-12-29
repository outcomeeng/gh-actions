"""Run the verification host's steps that resolve, check, post, and gate a sealed review run.

`spx` is replaced by a stand-in that answers `spx verification run render` as
the real CLI does: it prints the journal of the run it is asked for and exits
0, whether that run is sealed or not, and for a run it does not know it prints
nothing to standard output, says so on standard error, and exits 1. `gh` is
replaced by a stand-in that records every call, its arguments, token, and body.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import stat
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from gh_actions_testing.generators.review_journals import (
    APPROVED,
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
REVIEW_WORKFLOW = "claude-code-review.yml"
RESOLVE_STEP = "Resolve sealed review run"
CHECK_CREDENTIALS_STEP = "Check verdict for credentials"
POST_STEP = "Post review verdict to the pull request"
GATE_STEP = "Gate check on sealed review verdict"
JOB_SUMMARY_STEP = "Publish job summary"
VERDICT_SUMMARY_STEP = "Publish verdict summary"
CHANGED_FILES_STEP = "Resolve changed files"
REVIEW_PROMPT_STEP = "Set review prompt"

FENCE_RE = re.compile(r"```json\n(.*?)\n```", re.DOTALL)
_UNSET = object()


def extract_json_block(body: str) -> tuple[str, dict[str, object]] | None:
    """Return `(raw_json, parsed_object)` from the first fenced JSON block, or `None`."""
    match = FENCE_RE.search(body)
    if match is None:
        return None
    raw = match.group(1)
    return raw, json.loads(raw)


def comment_header(body: str) -> str:
    """Return the portion of a posted comment that precedes the fenced JSON block."""
    marker = "```json"
    idx = body.find(marker)
    return body if idx < 0 else body[:idx]


def total_findings(verdict: dict[str, object]) -> int | None:
    """Return the total number of findings across every list in `verdict['findings']`, or `None`."""
    findings = verdict.get("findings")
    if not isinstance(findings, dict):
        return None
    return sum(len(items) for items in findings.values() if isinstance(items, list))


def non_empty_lines(text: str) -> list[str]:
    """Return non-empty lines split strictly on line feeds."""
    return [line for line in text.split("\n") if line.strip()]


@dataclass(frozen=True)
class ResolvedRun:
    """How the resolving step ended, the outputs it wrote, and its verdict and journal files."""

    process: subprocess.CompletedProcess[str]
    outputs: dict[str, str]
    verdict_file: Path
    journal_file: Path


@dataclass(frozen=True)
class GhCommentCall:
    """One recorded invocation of `gh` from the comment-posting step."""

    args: list[str]
    token: str
    body: str | None


@dataclass(frozen=True)
class PostedComment:
    """How the comment-posting step ended and every `gh` call it made."""

    process: subprocess.CompletedProcess[str]
    calls: list[GhCommentCall]

    @property
    def body(self) -> str | None:
        return self.calls[-1].body if self.calls else None


def _stage_spx(bin_dir: Path, scope: str, journals: dict[str, object]) -> None:
    """Stage an `spx` that knows the journals of these run tokens for one scope."""
    bin_dir.mkdir(parents=True, exist_ok=True)
    cases = []
    for index, (token, journal) in enumerate(journals.items()):
        path = bin_dir / f"journal-{index}.json"
        if isinstance(journal, str):
            path.write_text(journal, encoding="utf-8")
        else:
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


def _stage_gh_pr_comment(
    bin_dir: Path,
    calls_log: Path,
    *,
    exit_code: int = 0,
) -> None:
    """Stage a `gh` stub that logs every invocation's argv, GH_TOKEN, and `--body-file`."""
    bin_dir.mkdir(parents=True, exist_ok=True)
    script = f"""#!{sys.executable}
import json
import os
import sys
from pathlib import Path

args = sys.argv[1:]
body = None
for index, arg in enumerate(args):
    if arg == "--body-file" and index + 1 < len(args):
        body = Path(args[index + 1]).read_text(encoding="utf-8")

record = {{"args": args, "token": os.environ.get("GH_TOKEN", ""), "body": body}}
with Path({str(calls_log)!r}).open("a", encoding="utf-8") as handle:
    handle.write(json.dumps(record) + "\\n")

sys.exit({exit_code})
"""
    gh = bin_dir / "gh"
    gh.write_text(script, encoding="utf-8")
    gh.chmod(gh.stat().st_mode | stat.S_IXUSR)


def resolve_sealed_run(
    work_dir: Path,
    *,
    base: str,
    head: str,
    agent_output: str | None,
    journals: dict[str, object],
    run_attempt: str = "1",
) -> ResolvedRun:
    """Execute the shipped step after an agent run that printed `agent_output`.

    With None the agent left no output file. `journals` holds, by run token, what
    `spx` renders for the scope `<base>..<head>`.
    """
    runner_temp = work_dir / "temp"
    runner_temp.mkdir(parents=True, exist_ok=True)
    github_output = work_dir / "github_output"
    github_output.touch()
    verdict_file = runner_temp / "outcomeeng-review-verdict.json"
    if agent_output is not None:
        (runner_temp / "outcomeeng-verification-output.txt").write_bytes(
            agent_output.encode("utf-8")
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
            "RUN_ATTEMPT": run_attempt,
            "VERDICT_FILE": str(verdict_file),
        },
    )
    return ResolvedRun(
        process=process,
        outputs=parse_github_file_commands(read_file_commands(github_output)),
        verdict_file=verdict_file,
        journal_file=runner_temp / "outcomeeng-review-journal.json",
    )


def resolve_run(
    work_dir: Path,
    journal: dict[str, object] | str,
    agent_output: str | None = f"Sealed review run token: {RUN_TOKEN}\n",
    *,
    run_attempt: str = "1",
) -> ResolvedRun:
    """Execute the shipped step over the one run that `spx` knows, `RUN_TOKEN`."""
    return resolve_sealed_run(
        work_dir,
        base=BASE_SHA,
        head=HEAD_SHA,
        agent_output=agent_output,
        journals={RUN_TOKEN: journal},
        run_attempt=run_attempt,
    )


def check_verdict_credentials(
    work_dir: Path,
    *,
    verdict: dict[str, object] | str | None,
    journal: dict[str, object] | str | None | object = _UNSET,
    agent: str = "claude-code",
    anthropic_api_key: str | None = None,
    claude_oauth_token: str | None = None,
    codex_auth: dict[str, object] | str | None = None,
    home_dir: Path | None = None,
    jq_script: str | None = None,
    mktemp_script: str | None = None,
    rm_script: str | None = None,
) -> subprocess.CompletedProcess[str]:
    """Execute the shipped credential-leak check over file-backed verdict and journal."""
    work_dir.mkdir(parents=True, exist_ok=True)
    verdict_file = work_dir / "verdict.json"
    if isinstance(verdict, dict):
        verdict_file.write_text(json.dumps(verdict), encoding="utf-8")
    elif isinstance(verdict, str):
        verdict_file.write_text(verdict, encoding="utf-8")

    journal_file = work_dir / "journal.json"
    if journal is _UNSET:
        journal_payload: dict[str, object] | str | None = APPROVED | {
            "runToken": RUN_TOKEN,
            "events": [{"type": "sh.spx.verify.run-started", "data": {}}],
        }
    else:
        journal_payload = journal  # type: ignore[assignment]
    if isinstance(journal_payload, dict):
        journal_file.write_text(json.dumps(journal_payload), encoding="utf-8")
    elif isinstance(journal_payload, str):
        journal_file.write_text(journal_payload, encoding="utf-8")

    codex_home = work_dir / "codex-home"
    if codex_auth is not None:
        codex_home.mkdir(parents=True, exist_ok=True)
        auth_file = codex_home / "auth.json"
        if isinstance(codex_auth, dict):
            auth_file.write_text(json.dumps(codex_auth), encoding="utf-8")
        else:
            auth_file.write_text(codex_auth, encoding="utf-8")

    path_value = os.environ.get("PATH", "")
    tool_overrides = [
        ("jq", jq_script),
        ("mktemp", mktemp_script),
        ("rm", rm_script),
    ]
    if any(script is not None for _, script in tool_overrides):
        bin_dir = work_dir / "bin"
        bin_dir.mkdir(parents=True, exist_ok=True)
        for tool_name, script in tool_overrides:
            if script is not None:
                fake_tool = bin_dir / tool_name
                fake_tool.write_text(script, encoding="utf-8")
                fake_tool.chmod(fake_tool.stat().st_mode | stat.S_IXUSR)
        path_value = f"{bin_dir}:{path_value}"

    env: dict[str, str] = {
        "PATH": path_value,
        "AGENT": agent,
        "VERDICT_FILE": str(verdict_file),
        "JOURNAL_FILE": str(journal_file),
        "CODEX_HOME": str(codex_home),
    }
    if anthropic_api_key is not None:
        env["ANTHROPIC_API_KEY"] = anthropic_api_key
    if claude_oauth_token is not None:
        env["CLAUDE_CODE_OAUTH_TOKEN"] = claude_oauth_token
    if home_dir is not None:
        env["HOME"] = str(home_dir)

    return run_step_shell(
        read_step_shell(WORKFLOW, CHECK_CREDENTIALS_STEP),
        env,
    )


def publish_job_summary(
    work_dir: Path,
    *,
    review_run_outcome: str = "success",
    credential_check_outcome: str = "success",
    artifact_name: str = "outcomeeng-review-verdict-attempt-1-deadbeef",
    artifact_id: str = "123456",
    skill_command: str = "review run",
    agent_output: str = "agent finished\n",
    journal_text: str | None = '{"sealed": true, "events": [{"secret": "journal-marker"}]}',
) -> tuple[subprocess.CompletedProcess[str], str]:
    """Execute `Publish job summary` and return the process and written summary text."""
    runner_temp = work_dir / "temp"
    runner_temp.mkdir(parents=True, exist_ok=True)
    summary_file = work_dir / "step_summary.md"
    summary_file.touch()
    (runner_temp / "outcomeeng-verification-output.txt").write_text(
        agent_output, encoding="utf-8"
    )
    if journal_text is not None:
        (runner_temp / "outcomeeng-review-journal.json").write_text(
            journal_text, encoding="utf-8"
        )
    process = run_step_shell(
        read_step_shell(WORKFLOW, JOB_SUMMARY_STEP),
        {
            "RUNNER_TEMP": str(runner_temp),
            "GITHUB_STEP_SUMMARY": str(summary_file),
            "GITHUB_SERVER_URL": "https://github.com",
            "GITHUB_REPOSITORY": "outcomeeng/example",
            "GITHUB_RUN_ID": "987654321",
            "SKILL": "product-graph",
            "SKILL_COMMAND": skill_command,
            "SKILL_REPOSITORY": "outcomeeng/plugins",
            "SKILL_REF": HEAD_SHA,
            "PREVIEW_MODE": "false",
            "REVIEW_RUN_OUTCOME": review_run_outcome,
            "CREDENTIAL_CHECK_OUTCOME": credential_check_outcome,
            "ARTIFACT_NAME": artifact_name,
            "ARTIFACT_ID": artifact_id,
            "RUN_ATTEMPT": "1",
        },
    )
    return process, summary_file.read_text(encoding="utf-8")


def publish_verdict_summary(
    work_dir: Path,
    *,
    verdict: dict[str, object],
    artifact_name: str = "outcomeeng-review-verdict-attempt-1-deadbeef",
    artifact_id: str = "123456",
) -> tuple[subprocess.CompletedProcess[str], str]:
    """Execute `Publish verdict summary` and return the process and written summary text."""
    runner_temp = work_dir / "temp"
    runner_temp.mkdir(parents=True, exist_ok=True)
    summary_file = work_dir / "step_summary.md"
    summary_file.touch()
    verdict_file = runner_temp / "outcomeeng-review-verdict.json"
    verdict_file.write_text(json.dumps(verdict), encoding="utf-8")
    process = run_step_shell(
        read_step_shell(WORKFLOW, VERDICT_SUMMARY_STEP),
        {
            "RUNNER_TEMP": str(runner_temp),
            "GITHUB_STEP_SUMMARY": str(summary_file),
            "GITHUB_SERVER_URL": "https://github.com",
            "GITHUB_REPOSITORY": "outcomeeng/example",
            "GITHUB_RUN_ID": "987654321",
            "VERDICT_FILE": str(verdict_file),
            "ARTIFACT_NAME": artifact_name,
            "ARTIFACT_ID": artifact_id,
            "RUN_ATTEMPT": "1",
        },
    )
    return process, summary_file.read_text(encoding="utf-8")


def resolve_changed_files(
    work_dir: Path,
    files: list[str],
    *,
    path_filters: str = "",
) -> subprocess.CompletedProcess[str]:
    """Execute `Resolve changed files` with a mocked `gh` returning `files`."""
    bin_dir = work_dir / "bin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    github_output = work_dir / "github_output"
    github_output.touch()
    payload = "\n".join(files) + ("\n" if files else "")
    gh = bin_dir / "gh"
    gh.write_text(
        f"#!/bin/sh\nprintf %s {shlex.quote(payload)}\n",
        encoding="utf-8",
    )
    gh.chmod(gh.stat().st_mode | stat.S_IXUSR)
    return run_step_shell(
        read_step_shell(WORKFLOW, CHANGED_FILES_STEP),
        {
            "PATH": f"{bin_dir}:{os.environ.get('PATH', '')}",
            "GH_TOKEN": "test-token",
            "REPO": "outcomeeng/example",
            "PR_NUMBER": "42",
            "PATH_FILTERS": path_filters,
            "GITHUB_OUTPUT": str(github_output),
        },
    )


def set_review_prompt(
    work_dir: Path,
    *,
    custom_prompt: str = "Review this change.",
) -> subprocess.CompletedProcess[str]:
    """Execute `Set review prompt` in `claude-code-review.yml`."""
    github_output = work_dir / "github_output"
    github_output.touch()
    return run_step_shell(
        read_step_shell(REVIEW_WORKFLOW, REVIEW_PROMPT_STEP),
        {
            "CUSTOM_PROMPT": custom_prompt,
            "GITHUB_OUTPUT": str(github_output),
        },
    )


def post_verdict_comment(
    work_dir: Path,
    *,
    verdict: dict[str, object] | str | None,
    scope: str = f"{BASE_SHA}..{HEAD_SHA}",
    run_attempt: str = "1",
    github_run_attempt: str = "1",
    server_url: str = "https://github.com",
    repository: str = "outcomeeng/example",
    run_id: str = "987654321",
    pr_number: str = "42",
    token: str = "verdict-token",
    gh_exit_code: int = 0,
) -> PostedComment:
    """Execute the shipped comment-posting step with a file-backed verdict."""
    runner_temp = work_dir / "temp"
    runner_temp.mkdir(parents=True, exist_ok=True)
    verdict_file = work_dir / "verdict.json"
    if isinstance(verdict, dict):
        verdict_file.write_text(json.dumps(verdict), encoding="utf-8")
    elif isinstance(verdict, str):
        verdict_file.write_text(verdict, encoding="utf-8")

    bin_dir = work_dir / "bin"
    calls_log = work_dir / "gh_calls.jsonl"
    _stage_gh_pr_comment(bin_dir, calls_log, exit_code=gh_exit_code)

    process = run_step_shell(
        read_step_shell(WORKFLOW, POST_STEP),
        {
            "PATH": f"{bin_dir}:{os.environ.get('PATH', '')}",
            "RUNNER_TEMP": str(runner_temp),
            "SPX_VERDICT_SINK": "pull-request",
            "SPX_VERDICT_REPO": repository,
            "SPX_VERDICT_PR": pr_number,
            "SPX_VERDICT_TOKEN": token,
            "SCOPE": scope,
            "RUN_ATTEMPT": run_attempt,
            "VERDICT_FILE": str(verdict_file),
            "GITHUB_SERVER_URL": server_url,
            "GITHUB_REPOSITORY": repository,
            "GITHUB_RUN_ID": run_id,
            "GITHUB_RUN_ATTEMPT": github_run_attempt,
        },
    )
    calls: list[GhCommentCall] = []
    if calls_log.exists():
        for line in calls_log.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            item = json.loads(line)
            calls.append(
                GhCommentCall(
                    args=item["args"],
                    token=item["token"],
                    body=item["body"],
                )
            )
    return PostedComment(process=process, calls=calls)


def gate_on_verdict(
    work_dir: Path,
    *,
    verdict: str | None,
    head_ref: str = HEAD_SHA,
    scope: str = f"{BASE_SHA}..{HEAD_SHA}",
    reviewed_head: str = HEAD_SHA,
) -> subprocess.CompletedProcess[str]:
    """Execute the shipped gating step with a file-backed verdict."""
    work_dir.mkdir(parents=True, exist_ok=True)
    verdict_file = work_dir / "verdict.json"
    if verdict is not None:
        verdict_file.write_text(verdict, encoding="utf-8")
    return run_step_shell(
        read_step_shell(WORKFLOW, GATE_STEP),
        {
            "HEAD_REF": head_ref,
            "SCOPE": scope,
            "REVIEWED_HEAD": reviewed_head,
            "VERDICT_FILE": str(verdict_file),
        },
    )
