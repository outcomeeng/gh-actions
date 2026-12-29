# ISSUES — verification-gates

## 1. `SPX_VERDICT_*` sink contract is not canonically declared across both repos

[`spx/54-verification-gates.surface/18-verification-host.adr.md`](spx/54-verification-gates.surface/18-verification-host.adr.md) declares the host's side of the `SPX_VERDICT_*`
sink contract — the variable names and the write credential. The same names are
read by the `spx` CLI (`outcomeeng/spx`), whose hosted-pull-request verdict-delivery
command — the command that posts a rendered verdict back to the pull request — does
not yet exist, so no single canonical declaration spans both repos. The `spx` CLI
runs hermetic-local today: it renders verdict projections but reserves remote
pull-request mutation to a separate, not-yet-built command.

Resolve when the `spx` CLI gains that hosted-PR verdict-delivery command: declare the
`SPX_VERDICT_*` contract canonically in that command's spec node in `outcomeeng/spx`,
then cite that path from [`spx/54-verification-gates.surface/18-verification-host.adr.md`](spx/54-verification-gates.surface/18-verification-host.adr.md) so the host and the CLI
cannot drift on the names. This entry tracks that gap; it is not itself the contract.

## 2. The outcome check guards against a defect the pinned action no longer has

**Evidence:** Step `Verify the agent run completed` of `claude.yml`,
`outcomeeng.yml` and `claude-code-review.yml` exists because
`anthropics/claude-code-action` once took a run for successful from the
`subtype` of its result alone. A run rejected before it did any work still gave
`{"subtype": "success", "is_error": true, "num_turns": 1, "total_cost_usd": 0}`,
so the check of a review that never ran was green. At the commit the workflows
pin, `bbf0250c9672175517039bce8e01e0ec1dfc7b23` (v1.0.298),
`base-action/src/run-claude-sdk.ts` takes a run for successful only when
`is_error` is not set either, and throws otherwise. This was read in the source
and has not been run. The action still declares the output `execution_file`,
which the step reads.

**Impact:** Three workflows carry a step, its rules
`execution-record-outcome-resolution` and `unfinished-run-fails-job` in
[`spx/32-agent-invocation.substrate/agent-invocation.spec.md`](spx/32-agent-invocation.substrate/agent-invocation.spec.md)
and its tests, for a case the action now reports by itself, and the
comment above the step still says that the action does not look at `is_error`.
The step still fails a run in which the action succeeds and leaves no record:
when it could not write one, or when it ended without starting an agent.

**Settlement condition:** It is decided whether the step stays as a second
guard. If it goes, its rules and its tests go with it.

## 3. The posted verdict drops its findings when the verdict exceeds 60000 bytes

Step `Resolve sealed review run` of `.github/workflows/outcomeeng-verification.yml`
strips the event log from the sealed review journal and measures the rest. When
the pretty-printed verdict exceeds 60000 bytes, it deletes `findings` and adds a
`findingsOmitted` note before handing the verdict to the persistence job:

```bash
if ((verdict_size > 60000)); then
  verdict=$(jq -c 'del(.findings) + {findingsOmitted: "The findings exceed the comment size limit; read them in the job summary."}' <<< "$verdict")
fi
```

The pull-request comment then carries the verdict with no findings, so a
`rejected` review with many findings reaches the pull request without the
findings that reject it. That breaks `sealed-review-output-preserved` in
[`spx/54-verification-gates.surface/15-verification-host.pdr.md`](spx/54-verification-gates.surface/15-verification-host.pdr.md):
the host alters the sealed verdict instead of persisting and rendering it
verbatim. The full journal still reaches the job summary, but the summary is not
the persistence boundary that
[`spx/54-verification-gates.surface/verification-gates.spec.md`](spx/54-verification-gates.surface/verification-gates.spec.md)
(`review-verdict-posted`) names.

The 60000-byte bound exists because one pull-request comment holds at most
65536 characters. It is measured on the pretty-printed verdict, the form in which
the comment carries it. Resolve when the comment follows `long-verdict-cut-openly` of
[`spx/54-verification-gates.surface/15-verification-host.pdr.md`](spx/54-verification-gates.surface/15-verification-host.pdr.md)
and step `Resolve sealed review run` keeps every finding.

## 4. A verification run does not state the model id its session ran

`.github/workflows/outcomeeng-verification.yml` logs the installed CLI version
through `claude --version` or `codex --version`. For the model, it logs only the
requested value. With an empty `model` input, a Claude Code run logs
`MODEL: sonnet`, which is an alias. The
[verification run of pull request 132](https://github.com/outcomeeng/gh-actions/actions/runs/51009402319)
logs `2.1.355 (Claude Code)` and `MODEL: sonnet`, and names no model id. Nobody
can confirm from a run which model judged a review.

The host calls `claude --print` with its default text output, which carries no
model id. The Claude Code documentation names two outputs that do: the `model` of
the `system/init` event under `--output-format stream-json`, and the per-model
`modelUsage` of the result message, which also covers subagents. What
`codex exec` reports has not been checked.

Resolve when a verification run states, for each supported agent, the model id
its session reports beside the installed CLI version. Step
`Run verification skill` then reads structured output, and step
`Resolve sealed review run` still finds the run token in the agent's final text.
`verification-model-and-cli-defaults` in
[`spx/54-verification-gates.surface/verification-gates.spec.md`](spx/54-verification-gates.surface/verification-gates.spec.md)
covers the model a run requests, so the reported model needs an Assertion of its
own.

## 5. On Node 26, `Install spx` depends on a Corepack that the runner provides

Step `Install spx` of `.github/workflows/outcomeeng-verification.yml` runs
`corepack pnpm install` and `corepack pnpm run build`. On Node 24, `corepack`
comes from the Node release that `actions/setup-node` installs. Node 26 no longer
ships it: the official linux-x64 archive of Node 24.24.0 contains `bin/corepack`,
and the archive of Node 26.15.1 contains only `node`, `npm` and `npx` in `bin/`.

On GitHub's Ubuntu runner images, `Install spx` on Node 26 would use the
`corepack` that comes with the image's own preinstalled Node. On 2026-12-22, that
Node is version 22 on
[Ubuntu 24.04](https://github.com/actions/runner-images/blob/main/images/ubuntu/Ubuntu2404-Readme.md)
and 24 on
[Ubuntu 26.04](https://github.com/actions/runner-images/blob/main/images/ubuntu/Ubuntu2604-Readme.md).
On a runner that provides no `corepack` of its own, `Install spx` on Node 26
would fail before the agent starts. Callers that choose such a runner would then
lose their verification. This workflow has not been run on Node 26. The checks on
Renovate's own pull requests do not show whether `Install spx` works on Node 26,
because the agent jobs are skipped on them.

`renovate.json` holds Node below 25 for the workflows. Node 24 is in maintenance
and is supported until 2028-04-30.

Resolve when the host builds `spx` without depending on a Corepack that the
runner provides, a verification run completes on Node 26, and the hold in
`renovate.json` is gone. Two ways are open:

- Install Corepack before the step calls it.
- Set up pnpm without Corepack, at the version the `packageManager` field of
  `spx` names.

## 6. The verification host checks a result only for the command `review run`

**Evidence:** `.github/workflows/outcomeeng-verification.yml` accepts any
`skill_command` made of plain words, and an empty one. Step
`Resolve sealed review run` fails the job when the agent reports no run token,
or when the run is not sealed. It runs only under
`if: inputs.skill_command == 'review run'`. For every other command, no step
after `Run verification skill` checks a result. A failing exit code of the agent
CLI still fails that step. No rule asks the host for more:
`unfinished-run-fails-job` in
[`spx/32-agent-invocation.substrate/agent-invocation.spec.md`](spx/32-agent-invocation.substrate/agent-invocation.spec.md)
covers the jobs that invoke the agent through `anthropics/claude-code-action`.
This was read in the workflow and has not been run.

**Impact:** A caller that sets another command, such as an audit, can get a
green check from an agent run that sealed nothing. The in-repo caller and the
caller template use `review run` unless a repository variable overrides it.

**Settlement condition:** For every `skill_command` the host accepts, the job
fails unless the agent run's record shows a completed run. For a command that
seals a verification run, the job also fails unless that run is sealed.

## 7. No rule says how the verification host installs `spx`

**Evidence:** On `main` at `eb095da`, no spec, Decision Record or Test says from
which versions step `Install spx` of
`.github/workflows/outcomeeng-verification.yml` builds and runs `spx`.
`README.md` says of the input `spx_commit` only that it names the commit to build
and install. The step there installs the packed `spx` through `npm install`,
which looks up every dependency again within its version range. On 2026-12-28,
npm announced a release it could not deliver yet, and a review in a consumer
repository failed in this step.

**Impact:** No check of this repository notices when an edit of the step lets the
versions of the dependencies float. A review then runs code that nobody chose, or
fails when some package publishes a broken release.

**Settlement condition:** A rule of
[`spx/54-verification-gates.surface/verification-gates.spec.md`](spx/54-verification-gates.surface/verification-gates.spec.md)
says that the host runs `spx` with every dependency at the version the lock file
of `spx_commit` names, and from a folder outside the runner's temporary folder,
and a Verifier has audited that rule.
