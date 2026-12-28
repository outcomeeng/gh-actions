# ISSUES — agent invocation

## 1. The outcome check trusts the turn count of the execution record

**Evidence:** Step `Verify the agent run completed` of
`.github/workflows/claude.yml`, `.github/workflows/outcomeeng.yml` and
`.github/workflows/claude-code-review.yml` reads the turn count from the agent's
execution record and compares it as a number in the shell. It does not check
first that the value is a number. The shell evaluates such a value as an
expression, so a crafted value can make the step run a command. This happens only
for a record that reports a failed run.
`.github/workflows/outcomeeng-verification.yml` has no such comparison.

What limits it today:

- The agent action writes the record. The count comes from the agent program, and
  no text of a pull request, an issue or a comment is copied into it.
- The jobs run only for an author or an actor with write permission or more.
- The step is given no secret of its own.

**Impact:** Whoever controls the record can run commands in the agent's job after
the agent has ended, outside the list of tools the agent may use. The job can
write to pull requests and issues and can request an identity token, and values
passed as `additional_env` are in the step's environment. Controlling the record
takes a changed agent action or agent program, or an agent that can already write
files outside the checkout.

**Settlement condition:** The step uses the turn count and the cost only after
checking that each is a number, in all three workflows. A record with any other
value fails the check with its usual message and runs nothing, and
`execution-record-outcome-resolution` holds that case.
