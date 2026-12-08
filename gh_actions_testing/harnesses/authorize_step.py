"""Run a reusable workflow's authorization steps against a staged pull request.

The steps read the pull request's author and repository from the event
payload, and the permission step asks the `gh` CLI for the author's
collaborator permission. This harness resolves each `${{ }}` expression the
step's `env:` block names from the contexts a case supplies, puts a recording
`gh` on PATH that answers the permission request with the response the case
supplies, runs the step as the workflow ships it, and reports what the step
did. It decides nothing about who ought to be authorized.

The recording `gh` stands in for the GitHub API, which is a shared remote
service: the evidence needs the API to answer "Not Found" and server errors on
demand, which the real service cannot be made to do.
"""

from __future__ import annotations

import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path

from gh_actions_testing.harnesses.workflow_steps import (
    StepShell,
    read_step_shell,
    run_step_shell,
)

TRUSTED_BOT_STEP = "Check trusted bot author"
PERMISSION_STEP = "Check PR author permission"
JOB_NAME = "authorize"

AUTHORIZED_OUTPUT = "authorized"

CONTEXT_AUTHOR = "github.event.pull_request.user.login"
CONTEXT_HEAD_REPOSITORY = "github.event.pull_request.head.repo.full_name"
CONTEXT_REPOSITORY = "github.repository"
CONTEXT_TRUSTED_BOTS = "inputs.trusted_bots"
CONTEXT_TOKEN = "github.token"

# The token is a placeholder the recording `gh` never validates.
PLACEHOLDER_TOKEN = "placeholder-token"

_EXPRESSION = re.compile(r"\$\{\{\s*(.*?)\s*\}\}")

_GH_STUB = """#!/bin/bash
printf '%s\\n' "$*" >> "{calls}"
cat "{stdout}"
cat "{stderr}" >&2
exit "$(cat "{status}")"
"""


@dataclass(frozen=True)
class PermissionResponse:
    """What the recording `gh` answers to a collaborator-permission request."""

    stdout: str = ""
    stderr: str = ""
    status: int = 0


@dataclass(frozen=True)
class AuthorizationRun:
    """What one run of an authorization step reported."""

    workflow: str
    returncode: int
    stderr: str
    outputs: dict[str, str]
    gh_calls: tuple[str, ...]


def step_names_in_job(workflow: str, job: str) -> list[str]:
    """The names of a job's steps, in the order the workflow runs them."""
    import yaml

    from gh_actions_testing.harnesses.workflow_steps import workflow_path

    document = yaml.safe_load(workflow_path(workflow).read_text(encoding="utf-8"))
    steps = document["jobs"][job].get("steps") or []
    return [step.get("name", "") for step in steps]


def resolve_env(step: StepShell, contexts: dict[str, str]) -> dict[str, str]:
    """Resolve every `${{ context }}` in the step's `env:` from the case's contexts.

    An expression no case context supplies raises LookupError, so a step that
    starts reading a value the evidence does not stage fails loudly instead of
    running with it unset.
    """

    def substitute(match: re.Match[str]) -> str:
        expression = match.group(1)
        if expression not in contexts:
            raise LookupError(
                f"{step.workflow}: step {step.name!r} reads ${{{{ {expression} }}}}, "
                "which the case does not supply"
            )
        return contexts[expression]

    return {
        name: _EXPRESSION.sub(substitute, value) for name, value in step.env.items()
    }


def _parse_outputs(text: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in text.splitlines():
        name, separator, value = line.partition("=")
        if separator:
            values[name] = value
    return values


def run_authorization_step(
    workflow: str,
    step_name: str,
    work_directory: Path,
    contexts: dict[str, str],
    permission_response: PermissionResponse | None = None,
) -> AuthorizationRun:
    """Run one step of the workflow's `authorize` job with the case's contexts."""
    stub_directory = work_directory / "bin"
    stub_directory.mkdir(parents=True, exist_ok=True)
    response = permission_response or PermissionResponse()
    calls = work_directory / "gh_calls"
    calls.touch()
    stdout = work_directory / "gh_stdout"
    stderr = work_directory / "gh_stderr"
    status = work_directory / "gh_status"
    stdout.write_text(response.stdout, encoding="utf-8")
    stderr.write_text(response.stderr, encoding="utf-8")
    status.write_text(str(response.status), encoding="utf-8")
    stub = stub_directory / "gh"
    stub.write_text(
        _GH_STUB.format(calls=calls, stdout=stdout, stderr=stderr, status=status),
        encoding="utf-8",
    )
    stub.chmod(stub.stat().st_mode | stat.S_IXUSR)

    output_file = work_directory / "github_output"
    output_file.touch()

    step = read_step_shell(workflow, step_name)
    environment = resolve_env(step, {CONTEXT_TOKEN: PLACEHOLDER_TOKEN, **contexts})
    environment["GITHUB_OUTPUT"] = str(output_file)
    environment["PATH"] = f"{stub_directory}{os.pathsep}{os.environ.get('PATH', '')}"

    result = run_step_shell(step, environment, working_directory=work_directory)

    return AuthorizationRun(
        workflow=workflow,
        returncode=result.returncode,
        stderr=result.stderr,
        outputs=_parse_outputs(output_file.read_text(encoding="utf-8")),
        gh_calls=tuple(calls.read_text(encoding="utf-8").splitlines()),
    )
