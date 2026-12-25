"""Generate caller jobs and the reusable workflows their pinned commits hold.

The forms come from GitHub's workflow syntax, from YAML and from Markdown, and
owe nothing to the checker. In each text, ``<pin>`` stands for the pinned
reference, ``<input>`` for an input and ``<secret>`` for a secret.
"""

from __future__ import annotations

from typing import Final

DECLARED_INPUT: Final = "model"
DECLARED_SECRET: Final = "TOKEN"
CALLED_WORKFLOW: Final = "outcomeeng/gh-actions/.github/workflows/example.yml"
TIMEOUT_INPUT: Final = (
    "timeout_minutes: ${{ vars.OUTCOMEENG_EXAMPLE_TIMEOUT_MINUTES || '30' }}"
)

REUSABLE_WORKFLOW: Final = f"""\
on:
  workflow_call:
    inputs:
      timeout_minutes:
        type: string
        default: "30"
      {DECLARED_INPUT}:
        type: string
    secrets:
      {DECLARED_SECRET}:
        required: true
jobs:
  invoke:
    steps:
      - timeout-minutes: ${{{{ fromJSON(inputs.timeout_minutes || '30') }}}}
"""

# Each declares the trigger and neither an input nor a secret.
BARE_REUSABLE_WORKFLOWS: Final = {
    "empty-mapping": "on:\n  workflow_call:\njobs: {}\n",
    "quoted-key": '"on":\n  workflow_call:\njobs: {}\n',
    "list": "on: [push, workflow_call]\njobs: {}\n",
    "single-name": "on: workflow_call\njobs: {}\n",
}

# No caller can use one of these as a reusable workflow.
OTHER_WORKFLOWS: Final = {
    "mapping": "on:\n  push:\njobs: {}\n",
    "list": "on: [push, pull_request]\njobs: {}\n",
    "single-name": "on: push\njobs: {}\n",
    "no-trigger": "jobs: {}\n",
    "empty-file": "",
    "broken-yaml": "on: [push\n",
}

# The same call, one input and one secret, in every form a workflow may take.
JOB_FORMS: Final = {
    "keys-below-uses": """\
jobs:
  call:
    uses: <pin> # main
    with:
      <input>: value
    secrets:
      <secret>: value
""",
    "keys-above-uses": """\
jobs:
  call:
    secrets:
      <secret>: value
    with:
      <input>: value
    uses: <pin> # main
""",
    "keys-on-both-sides": """\
jobs:
  call:
    with:
      <input>: value
    uses: <pin> # main
    secrets:
      <secret>: value
""",
    "gaps-and-comments": """\
jobs:
  call:

# Outdented.
    uses: <pin> # main

        # Indented.
    with:
      # First.

      <input>: value
# Outdented.
    secrets:

      <secret>: value
""",
    "no-trailing-comment": """\
jobs:
  call:
    uses: <pin>
    with:
      <input>: value
    secrets:
      <secret>: value
""",
    "double-quoted": """\
"jobs":
  "call":
    "uses": "<pin>" # main
    "with":
      "<input>": "value"
    "secrets":
      "<secret>": "value"
""",
    "single-quoted": """\
'jobs':
  'call':
    'uses': '<pin>' # main
    'with':
      '<input>': 'value'
    'secrets':
      '<secret>': 'value'
""",
    "flow-values": """\
jobs:
  call:
    uses: <pin> # main
    with: {<input>: value}
    secrets: {<secret>: value}
""",
    "flow-job": """\
jobs: {call: {uses: "<pin>", with: {<input>: value}, secrets: {<secret>: value}}}
""",
    "folded-reference": """\
jobs:
  call:
    uses: >-
      <pin>
    with:
      <input>: value
    secrets:
      <secret>: value
""",
    "wide-indentation": """\
jobs:
        call:
                uses: <pin> # main
                with:
                    <input>: value
                secrets:
                    <secret>: value
""",
    "aliased-values": """\
env: &values
  <input>: value
jobs:
  call:
    uses: <pin> # main
    with: *values
    secrets:
      <secret>: value
""",
    "between-other-jobs": """\
jobs:
  first:
    uses: <pin> # main
  call:
    uses: <pin> # main
    with:
      <input>: value
    secrets:
      <secret>: value
  last:
    steps:
      - uses: actions/checkout@v6
        with:
          path: elsewhere
""",
    "document-marker": """\
---
jobs:
  call:
    uses: <pin> # main
    with:
      <input>: value
    secrets:
      <secret>: value
""",
}
PLAIN_FORM: Final = JOB_FORMS["keys-below-uses"]

# How a README may show such a job. ``<job>`` stands for its lines.
SNIPPET_FORMS: Final = {
    "backticks": ("", "```yaml\n<job>```\n"),
    "no-language": ("", "```\n<job>```\n"),
    "longer-fence": ("", "````yaml\nenv:\n  NOTE: |\n    ```\n<job>````\n"),
    "tildes": ("", "~~~yaml\n<job>~~~\n"),
    "in-a-list-item": ("   ", "1. Copy this:\n\n   ```yaml\n<job>   ```\n"),
    "unclosed": ("", "```yaml\n<job>"),
}

# Places where the check cannot read the call, so it has to say so.
UNREADABLE_SNIPPETS: Final = {
    "quoted-block": "> ```yaml\n> uses: <pin> # main\n> ```\n",
    "indented-code": "Copy this:\n\n    uses: <pin> # main\n",
    "inline-code": "Write `uses: <pin>` there.\n",
    "broken-yaml": "```yaml\njobs: [\nuses: <pin> # main\n```\n",
    "several-documents": "```yaml\na: b\n---\nuses: <pin> # main\n```\n",
    "list-item": "```yaml\nsteps:\n  - uses: <pin> # main\n```\n",
}


def job(*, inputs: tuple[str, ...] = (), secrets: tuple[str, ...] = ()) -> str:
    """Render the plain form of a job that passes exactly these names."""
    lines = ["jobs:", "  call:", "    uses: <pin> # main"]
    for key, names in (("with", inputs), ("secrets", secrets)):
        if names:
            lines += [f"    {key}:", *(f"      {name}: value" for name in names)]
    return "\n".join([*lines, ""])


def fill(form: str, *, input_name: str, secret_name: str) -> str:
    """Put the two passed names into one of the forms above."""
    return form.replace("<input>", input_name).replace("<secret>", secret_name)


def snippet(form: str, job_text: str) -> str:
    """Show a job in a README in one of the ``SNIPPET_FORMS``."""
    indent, frame = SNIPPET_FORMS[form]
    lines = "".join(f"{indent}{line}" for line in job_text.splitlines(keepends=True))
    return frame.replace("<job>", lines)
