"""Run a reusable workflow's authorization steps against a staged pull request.

The steps read the pull request's author and repository from the event
payload, and the permission step asks the `gh` CLI for the author's
collaborator permission. This harness resolves each `${{ }}` expression the
steps name from the contexts a case supplies, puts a recording `gh` on PATH
that answers the permission request with the response the case supplies, runs
the steps as the workflow ships them, and reports what they did. It decides
nothing about who ought to be authorized.

A case runs either one step of the `authorize` job alone, or the whole job:
every step in the order the workflow lists it, each skipped when its own `if:`
condition is false or an earlier step failed, and the job's outputs resolved
from the outputs the steps that ran wrote.

The step bodies, their `env:` blocks, their `if:` conditions, and the job's
output expressions are all read from the workflow file they ship in, so the
evidence follows an edit to the shipped job rather than a copy that can drift
from it.

The recording `gh` stands in for the GitHub API, which is a shared remote
service: the evidence needs the API to answer "Not Found" and server errors on
demand, which the real service cannot be made to do.
"""

from __future__ import annotations

import os
import re
import stat
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import yaml

TRUSTED_BOT_STEP = "Check trusted bot author"
PERMISSION_STEP = "Check PR author permission"
JOB_NAME = "authorize"

AUTHORIZED_OUTPUT = "authorized"

CONTEXT_AUTHOR = "github.event.pull_request.user.login"
CONTEXT_HEAD_REPOSITORY = "github.event.pull_request.head.repo.full_name"
CONTEXT_REPOSITORY = "github.repository"
CONTEXT_TRUSTED_BOTS = "inputs.trusted_bots"
CONTEXT_TRIGGER_PHRASE = "inputs.trigger_phrase"
CONTEXT_TOKEN = "github.token"

# The token is a placeholder the recording `gh` never validates.
PLACEHOLDER_TOKEN = "placeholder-token"

RUN_SHELL = "/bin/bash"

_EXPRESSION = re.compile(r"\$\{\{\s*(.*?)\s*\}\}", re.DOTALL)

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


@dataclass(frozen=True)
class StepRecord:
    """What happened to one step of a job run: skipped, or run with a result."""

    name: str
    ran: bool
    returncode: int | None = None
    stderr: str = ""
    outputs: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class JobRun:
    """What one run of a whole job reported."""

    workflow: str
    succeeded: bool
    steps: tuple[StepRecord, ...]
    outputs: dict[str, str]
    gh_calls: tuple[str, ...]

    def step(self, name: str) -> StepRecord:
        for record in self.steps:
            if record.name == name:
                return record
        raise LookupError(f"{self.workflow}: the job run holds no step {name!r}")


@dataclass(frozen=True)
class _Step:
    workflow: str
    job: str
    name: str
    step_id: str | None
    condition: str | None
    body: str
    env: dict[str, str]


def _repository_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _workflows_dir() -> Path:
    return _repository_root() / ".github" / "workflows"


def _load_workflow(workflow: str) -> dict:
    path = _workflows_dir() / workflow
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def workflows_carrying_step(step_name: str) -> list[str]:
    """Name every workflow file whose jobs carry a step with this name.

    A caller that requires the step to exist must assert the result is
    non-empty: a renamed or deleted step yields an empty discovery, and a
    parametrization over an empty list would otherwise pass by running nothing.
    """
    carrying = []
    for path in sorted(_workflows_dir().glob("*.yml")):
        document = yaml.safe_load(path.read_text(encoding="utf-8"))
        for job in (document.get("jobs") or {}).values():
            if any(step.get("name") == step_name for step in job.get("steps") or []):
                carrying.append(path.name)
                break
    return carrying


def _as_step(workflow: str, job_name: str, step: dict) -> _Step:
    name = step.get("name", "")
    if "run" not in step:
        raise LookupError(
            f"{workflow}: step {name!r} in job {job_name!r} carries no inline shell"
        )
    condition = step.get("if")
    return _Step(
        workflow=workflow,
        job=job_name,
        name=name,
        step_id=step.get("id"),
        condition=None if condition is None else str(condition),
        body=step["run"],
        env={key: str(value) for key, value in (step.get("env") or {}).items()},
    )


def _read_step(workflow: str, step_name: str) -> _Step:
    document = _load_workflow(workflow)
    for job_name, job in (document.get("jobs") or {}).items():
        for step in job.get("steps") or []:
            if step.get("name") == step_name:
                return _as_step(workflow, job_name, step)
    raise LookupError(f"{workflow}: no step named {step_name!r}")


# A minimal evaluator for the GitHub Actions expression forms the authorize
# job uses: context references, string and boolean literals, `==`, `!=`, `&&`,
# `||`, `!`, and parentheses. Anything else raises, so a job that starts using
# a form the evidence cannot evaluate fails loudly instead of being guessed at.

_TOKEN = re.compile(
    r"\s*(?:(?P<string>'(?:[^']|'')*')|(?P<op>==|!=|&&|\|\||!|\(|\))"
    r"|(?P<name>[A-Za-z_][A-Za-z0-9_\-]*(?:\.[A-Za-z_][A-Za-z0-9_\-\[\]]*)*))"
)


def _tokenize(expression: str) -> list[tuple[str, str]]:
    tokens = []
    position = 0
    text = expression.strip()
    while position < len(text):
        match = _TOKEN.match(text, position)
        if match is None or match.end() == position:
            raise LookupError(f"unsupported expression syntax in {expression!r}")
        kind = match.lastgroup
        tokens.append((kind, match.group(kind)))
        position = match.end()
        while position < len(text) and text[position].isspace():
            position += 1
    return tokens


def _truthy(value: object) -> bool:
    return value not in (None, False, "", 0)


def _equal(left: object, right: object) -> bool:
    if isinstance(left, str) and isinstance(right, str):
        return left.casefold() == right.casefold()
    return left == right


class _Evaluator:
    def __init__(self, expression: str, lookup) -> None:
        self._expression = expression
        self._tokens = _tokenize(expression)
        self._index = 0
        self._lookup = lookup

    def evaluate(self) -> object:
        value = self._or()
        if self._index != len(self._tokens):
            raise LookupError(f"unsupported expression syntax in {self._expression!r}")
        return value

    def _peek(self) -> tuple[str, str] | None:
        if self._index < len(self._tokens):
            return self._tokens[self._index]
        return None

    def _take(self) -> tuple[str, str]:
        token = self._peek()
        if token is None:
            raise LookupError(f"truncated expression {self._expression!r}")
        self._index += 1
        return token

    def _or(self) -> object:
        value = self._and()
        while self._peek() == ("op", "||"):
            self._take()
            right = self._and()
            value = value if _truthy(value) else right
        return value

    def _and(self) -> object:
        value = self._comparison()
        while self._peek() == ("op", "&&"):
            self._take()
            right = self._comparison()
            value = right if _truthy(value) else value
        return value

    def _comparison(self) -> object:
        value = self._unary()
        while self._peek() in (("op", "=="), ("op", "!=")):
            _, operator = self._take()
            right = self._unary()
            same = _equal(value, right)
            value = same if operator == "==" else not same
        return value

    def _unary(self) -> object:
        if self._peek() == ("op", "!"):
            self._take()
            return not _truthy(self._unary())
        return self._primary()

    def _primary(self) -> object:
        kind, text = self._take()
        if kind == "string":
            return text[1:-1].replace("''", "'")
        if (kind, text) == ("op", "("):
            value = self._or()
            if self._take() != ("op", ")"):
                raise LookupError(f"unbalanced parentheses in {self._expression!r}")
            return value
        if kind == "name":
            if self._peek() == ("op", "("):
                raise LookupError(
                    f"function call {text}() in {self._expression!r} is not supported"
                )
            if text == "true":
                return True
            if text == "false":
                return False
            if text == "null":
                return None
            return self._lookup(text)
        raise LookupError(f"unexpected {text!r} in {self._expression!r}")


def _render(value: object) -> str:
    if value is True:
        return "true"
    if value is False:
        return "false"
    if value is None:
        return ""
    return str(value)


def _context_lookup(contexts: dict[str, str], step_outputs: dict[str, dict[str, str]]):
    def lookup(reference: str) -> object:
        if reference.startswith("steps."):
            parts = reference.split(".")
            if len(parts) != 4 or parts[2] != "outputs":
                raise LookupError(f"unsupported steps reference {reference!r}")
            return step_outputs.get(parts[1], {}).get(parts[3], "")
        if reference not in contexts:
            raise LookupError(
                f"the job reads ${{{{ {reference} }}}}, which the case does not supply"
            )
        return contexts[reference]

    return lookup


def _substitute(text: str, lookup) -> str:
    return _EXPRESSION.sub(
        lambda match: _render(_Evaluator(match.group(1), lookup).evaluate()), text
    )


def _condition_holds(condition: str, lookup) -> bool:
    stripped = condition.strip()
    whole = _EXPRESSION.fullmatch(stripped)
    expression = whole.group(1) if whole else stripped
    return _truthy(_Evaluator(expression, lookup).evaluate())


def _parse_outputs(text: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in text.splitlines():
        name, separator, value = line.partition("=")
        if separator:
            values[name] = value
    return values


def _stage_gh(work_directory: Path, response: PermissionResponse) -> tuple[Path, Path]:
    stub_directory = work_directory / "bin"
    stub_directory.mkdir(parents=True, exist_ok=True)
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
    return stub_directory, calls


def _execute(
    step: _Step,
    lookup,
    stub_directory: Path,
    output_file: Path,
    work_directory: Path,
) -> subprocess.CompletedProcess[str]:
    # The environment is built whole rather than merged over this process's,
    # so a variable the step reads is present only when the case supplies it.
    environment = {name: _substitute(value, lookup) for name, value in step.env.items()}
    environment["GITHUB_OUTPUT"] = str(output_file)
    environment["PATH"] = f"{stub_directory}{os.pathsep}{os.environ.get('PATH', '')}"
    return subprocess.run(  # noqa: S603 - fixed interpreter, body from the repo
        [RUN_SHELL, "-c", step.body],
        capture_output=True,
        text=True,
        env=environment,
        cwd=work_directory,
        check=False,
    )


def run_authorization_step(
    workflow: str,
    step_name: str,
    work_directory: Path,
    contexts: dict[str, str],
    permission_response: PermissionResponse | None = None,
) -> AuthorizationRun:
    """Run one step of the workflow's `authorize` job alone with the case's contexts."""
    stub_directory, calls = _stage_gh(
        work_directory, permission_response or PermissionResponse()
    )
    output_file = work_directory / "github_output"
    output_file.touch()

    step = _read_step(workflow, step_name)
    lookup = _context_lookup({CONTEXT_TOKEN: PLACEHOLDER_TOKEN, **contexts}, {})
    result = _execute(step, lookup, stub_directory, output_file, work_directory)

    return AuthorizationRun(
        workflow=workflow,
        returncode=result.returncode,
        stderr=result.stderr,
        outputs=_parse_outputs(output_file.read_text(encoding="utf-8")),
        gh_calls=tuple(calls.read_text(encoding="utf-8").splitlines()),
    )


def run_authorize_job(
    workflow: str,
    work_directory: Path,
    contexts: dict[str, str],
    permission_response: PermissionResponse | None = None,
    job_name: str = JOB_NAME,
) -> JobRun:
    """Run every step of the workflow's `authorize` job in workflow order.

    Each step runs only when every earlier step that ran succeeded and its own
    `if:` condition, evaluated against the outputs earlier steps wrote, holds.
    The job's outputs are then resolved from the job's own output expressions.
    """
    stub_directory, calls = _stage_gh(
        work_directory, permission_response or PermissionResponse()
    )
    document = _load_workflow(workflow)
    job = (document.get("jobs") or {}).get(job_name)
    if job is None:
        raise LookupError(f"{workflow}: no job named {job_name!r}")
    steps = [_as_step(workflow, job_name, step) for step in job.get("steps") or []]
    if not steps:
        raise LookupError(f"{workflow}: the {job_name} job carries no steps")

    step_outputs: dict[str, dict[str, str]] = {}
    lookup = _context_lookup(
        {CONTEXT_TOKEN: PLACEHOLDER_TOKEN, **contexts}, step_outputs
    )
    records: list[StepRecord] = []
    succeeded = True

    for position, step in enumerate(steps):
        if not succeeded or (
            step.condition is not None and not _condition_holds(step.condition, lookup)
        ):
            records.append(StepRecord(name=step.name, ran=False))
            continue
        output_file = work_directory / f"github_output_{position}"
        output_file.touch()
        result = _execute(step, lookup, stub_directory, output_file, work_directory)
        outputs = _parse_outputs(output_file.read_text(encoding="utf-8"))
        if step.step_id is not None:
            step_outputs[step.step_id] = outputs
        records.append(
            StepRecord(
                name=step.name,
                ran=True,
                returncode=result.returncode,
                stderr=result.stderr,
                outputs=outputs,
            )
        )
        if result.returncode != 0:
            succeeded = False

    job_outputs = {
        name: _substitute(str(expression), lookup)
        for name, expression in (job.get("outputs") or {}).items()
    }

    return JobRun(
        workflow=workflow,
        succeeded=succeeded,
        steps=tuple(records),
        outputs=job_outputs,
        gh_calls=tuple(calls.read_text(encoding="utf-8").splitlines()),
    )
