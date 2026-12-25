"""Run chosen steps of a workflow job by the runner's rules for when a step runs.

The steps run in the order the job ships them. Each step's condition, its
environment and the job's outputs are evaluated from the shipped file, so a step
that would not start on a runner does not start here either. Only the part of
the expression syntax these jobs use is understood. Everything else raises, so
an unknown construct fails the evidence and never passes as true or false.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from gh_actions_testing.harnesses.github_commands import parse_github_file_commands
from gh_actions_testing.harnesses.workflow_steps import (
    StepShell,
    run_step_shell,
    workflow_path,
)

SUCCESS = "success"
FAILURE = "failure"
CANCELLED = "cancelled"
SKIPPED = "skipped"

_STATUS_FUNCTIONS = ("success", "failure", "cancelled", "always")
_TOKEN = re.compile(
    r"\s*(?:(?P<op>&&|\|\||==|!=|!|\(|\))|'(?P<text>(?:[^']|'')*)'|(?P<name>[A-Za-z_][\w.-]*))"
)
_TEMPLATE = re.compile(r"\$\{\{(.*?)\}\}", re.DOTALL)


@dataclass
class JobState:
    """What expressions can ask about: the job's status and its contexts."""

    values: Mapping[str, str]
    status: str = SUCCESS
    outcomes: dict[str, str] = field(default_factory=dict)
    outputs: dict[str, dict[str, str]] = field(default_factory=dict)

    def call(self, function: str) -> bool:
        if function == "always":
            return True
        if function not in _STATUS_FUNCTIONS:
            raise LookupError(f"unsupported function {function!r}")
        return self.status == function

    def look_up(self, name: str) -> str:
        if name in self.values:
            return self.values[name]
        step = re.fullmatch(r"steps\.([\w-]+)\.(outcome|outputs\.([\w-]+))", name)
        if step is None or step[1] not in self.outcomes:
            raise LookupError(f"the job gives no value for {name!r}")
        if step[2] == "outcome":
            return self.outcomes[step[1]]
        return self.outputs.get(step[1], {}).get(step[3], "")


class _Expression:
    """Evaluate one expression by recursive descent."""

    def __init__(self, source: str, state: JobState) -> None:
        self._state = state
        self._tokens: list[tuple[str, str]] = []
        rest = source.strip()
        while rest:
            match = _TOKEN.match(rest)
            if match is None:
                raise ValueError(f"unsupported expression at {rest!r}")
            kind = str(match.lastgroup)
            self._tokens.append((kind, match[kind]))
            rest = rest[match.end() :].strip()

    def evaluate(self) -> str | bool:
        value = self._either()
        if self._tokens:
            raise ValueError(f"unexpected {self._tokens[0][1]!r}")
        return value

    def _take(self, *operators: str) -> str | None:
        if self._tokens and self._tokens[0] in [("op", name) for name in operators]:
            return self._tokens.pop(0)[1]
        return None

    def _either(self) -> str | bool:
        value = self._both()
        while self._take("||"):
            other = self._both()
            value = value or other
        return value

    def _both(self) -> str | bool:
        value = self._compared()
        while self._take("&&"):
            other = self._compared()
            value = value and other
        return value

    def _compared(self) -> str | bool:
        value = self._single()
        operator = self._take("==", "!=")
        if operator is None:
            return value
        return (value == self._single()) == (operator == "==")

    def _single(self) -> str | bool:
        if self._take("!"):
            return not self._single()
        if self._take("("):
            value = self._either()
            self._close()
            return value
        if not self._tokens:
            raise ValueError("the expression ends early")
        kind, text = self._tokens.pop(0)
        if kind == "text":
            return text.replace("''", "'")
        if kind != "name":
            raise ValueError(f"unexpected {text!r}")
        if self._take("("):
            self._close()
            return self._state.call(text)
        return self._state.look_up(text)

    def _close(self) -> None:
        if self._take(")") is None:
            raise ValueError("a parenthesis is not closed")


def condition_holds(condition: str | None, state: JobState) -> bool:
    """Decide as the runner does, which adds `success()` where no status is asked."""
    source = "success()" if condition is None else str(condition).strip()
    template = _TEMPLATE.fullmatch(source)
    if template is not None:
        source = template[1]
    asks_status = re.search(rf"\b(?:{'|'.join(_STATUS_FUNCTIONS)})\s*\(", source)
    if asks_status is None and state.status != SUCCESS:
        return False
    return bool(_Expression(source, state).evaluate())


def fill_template(text: str, state: JobState) -> str:
    """Replace each `${{ }}` in a value by what it evaluates to."""
    return _TEMPLATE.sub(
        lambda match: str(_Expression(match[1], state).evaluate()), text
    )


def read_job(workflow: str, job: str) -> dict[str, Any]:
    document = yaml.safe_load(workflow_path(workflow).read_text(encoding="utf-8"))
    return document["jobs"][job]


@dataclass(frozen=True)
class JobRun:
    """What the chosen steps left behind."""

    result: str
    outcomes: dict[str, str]
    logs: dict[str, str]
    outputs: dict[str, str]
    summary: str

    @property
    def log(self) -> str:
        return "".join(self.logs.values())


def run_job_steps(
    workflow: str,
    job: str,
    step_names: Collection[str],
    *,
    values: Mapping[str, str],
    environment: Mapping[str, str],
    work_dir: Path,
    working_directory: Path,
    cancelled_during: str | None = None,
) -> JobRun:
    """Run the named steps of a job, and take the job's other steps as passed.

    `values` holds the contexts the run starts from, outputs of steps that are
    not run included. `cancelled_during` names the step a person cancels the run
    in. A step that times out counts as failed, as it does on a runner.
    """
    shipped = read_job(workflow, job)
    missing = set(step_names) - {step.get("name") for step in shipped["steps"]}
    if missing:
        raise LookupError(
            f"{workflow}: job {job!r} has no step named {sorted(missing)}"
        )

    state = JobState(values)
    outcomes: dict[str, str] = {}
    logs: dict[str, str] = {}
    summary = work_dir / "job_summary.md"
    summary.touch()
    for number, step in enumerate(shipped["steps"]):
        name = step.get("name")
        if name not in step_names:
            continue
        if "continue-on-error" in step:
            raise LookupError(f"{name!r} uses the unsupported key continue-on-error")
        if condition_holds(step.get("if"), state):
            github_output = work_dir / f"github_output_{number}.txt"
            github_output.touch()
            env = {
                key: fill_template(str(value), state)
                for key, value in (step.get("env") or {}).items()
            }
            process = run_step_shell(
                StepShell(workflow, job, name, step["run"], env),
                {
                    **environment,
                    **env,
                    "GITHUB_OUTPUT": str(github_output),
                    "GITHUB_STEP_SUMMARY": str(summary),
                },
                working_directory=working_directory,
            )
            logs[name] = process.stdout + process.stderr
            outcome = SUCCESS if process.returncode == 0 else FAILURE
            if name == cancelled_during:
                outcome = CANCELLED
            if "id" in step:
                state.outputs[step["id"]] = parse_github_file_commands(
                    github_output.read_text(encoding="utf-8")
                )
        else:
            outcome = SKIPPED
        outcomes[name] = outcome
        if "id" in step:
            state.outcomes[step["id"]] = outcome
        if outcome == CANCELLED or (outcome == FAILURE and state.status == SUCCESS):
            state.status = outcome

    outputs = {
        key: fill_template(value, state)
        for key, value in (shipped.get("outputs") or {}).items()
    }
    return JobRun(
        state.status, outcomes, logs, outputs, summary.read_text(encoding="utf-8")
    )
