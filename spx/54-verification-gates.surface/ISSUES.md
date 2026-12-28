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

## 2. The invoking action reports success for an agent run that errored

`anthropics/claude-code-action` derives a run's outcome from the result
record's `subtype` alone and does not consult `is_error`
(`base-action/src/run-claude-sdk.ts`, pinned at
`558b1d6cab4085c7753fe402c10bef0fbb92ac7a`):

```ts
const isSuccess = resultMessage.subtype === "success";
result.conclusion = isSuccess ? "success" : "failure";
```

A run rejected before it does any work still emits
`{"subtype": "success", "is_error": true, "num_turns": 1, "total_cost_usd": 0}`,
so the action concludes success, the step stays green, and the gate's check
reports a review that never ran. An expired agent credential reproduces it in
under two seconds. Observed on a consumer repository, where three consecutive
runs reported a passing review check while posting no review.

The action is an upstream dependency this product consumes and does not build
(`spx/gh-actions.spec.md`, excluded scope), so the root cause is not fixable
here. Each agent-invoking workflow instead resolves its own outcome from the
run's execution record, per [`spx/32-agent-invocation.substrate/agent-invocation.spec.md`](spx/32-agent-invocation.substrate/agent-invocation.spec.md)
(`execution-record-outcome-resolution` and `outcome-completion-only`).

**The output the check reads.** `execution_file` is a declared output of the
pinned action, not an internal detail: `action.yml` at
`558b1d6cab4085c7753fe402c10bef0fbb92ac7a` declares it as "Path to the Claude
Code execution output file". `base-action/src/run-claude-sdk.ts` writes the
record unconditionally on every run and `base-action/src/execution-file.ts`
sets the output whenever that file exists; neither path is gated by
`show_full_output`, which controls only whether per-turn output is streamed to
the job log. The self-test harness confirms this on every pull request — the
check runs against a real invocation with `show_full_output` at its default and
reads real turn and cost values, so an output that vanished or fell empty would
fail this repository's own pull requests before reaching a consumer. Because
the output is a pinned dependency's surface rather than a documented
compatibility contract, an action-version bump is the point at which it is
re-confirmed.

**Resolution path.** The local check is a defence against a specific upstream
defect, not product truth of its own. Retire it if the action gains an outcome
that reflects `is_error`, or if the verification host of
[`spx/54-verification-gates.surface/18-verification-host.adr.md`](spx/54-verification-gates.surface/18-verification-host.adr.md) supersedes these action-based surfaces —
that host invokes the agent CLI directly and resolves the outcome of
`review run` from the sealed run, so that command never inherits this defect.
Entry 6 covers the host's other commands.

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
65536 characters. It is measured on the pretty-printed verdict while the comment
carries the compact form, so the findings drop before the comment would reach
that limit. Resolve by persisting the complete verdict without removing any
finding, for example through one comment that links to the rendered verdict in
full; splitting it across several comments would first need
`review-verdict-posted`, which names one comment, amended.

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
CLI still fails that step. That departs from
`execution-record-outcome-resolution` in
[`spx/32-agent-invocation.substrate/agent-invocation.spec.md`](spx/32-agent-invocation.substrate/agent-invocation.spec.md),
which fails an agent-invoking job unless the run's record shows a completed run.
This was read in the workflow and has not been run.

**Impact:** A caller that sets another command, such as an audit, can get a
green check from an agent run that sealed nothing. The in-repo caller and the
caller template use `review run` unless a repository variable overrides it.

**Settlement condition:** For every `skill_command` the host accepts, the job
fails unless the agent run's record shows a completed run. For a command that
seals a verification run, the job also fails unless that run is sealed.

## 7. A Review ends without a verdict when its model does not know a changed version

**Evidence:** On 2026-12-28, a verification run in a consumer repository judged a
change of `pnpm-lock.yaml` alone, from `cross-spawn` 7.0.6 to 7.1.2. The
reviewing agent wrote that it believed 7.0.6 to be the latest release. It tried
`curl` and `pnpm view`, which step `Run verification skill` of
`.github/workflows/outcomeeng-verification.yml` does not allow, and ended after
19 seconds without a sealed run. Step `Resolve sealed review run` then failed the
job, as it should. The npm registry has 7.1.2 since 2026-11-29, with the
integrity hash of the lock file. That run called the host at `42acc66`; the
allowed tools and the context handed to the agent are the same on `main` at
`b873544`.

**Impact:** An update to any release newer than the model's knowledge can block
its pull request, security fixes first of all. The update of this case closes
three advisories. A second run can end the same way.

**Settlement condition:** Before the agent starts, a step of the host that holds
no credential looks up each package version a changed lock file adds, and writes
into the Review query context whether the registry has it, since when, and
whether the hash agrees. A lookup that fails, and a lock file the step cannot
read, are named there as not looked up. The agent gets no new command that
reaches the network, because its session holds the agent credential and reads
text from the pull request. A Review of an update to a release newer than its
model ends with a sealed verdict.

## 8. The Review session holds the agent credential and is not kept from the network

**Evidence:** Step `Run verification skill` of
`.github/workflows/outcomeeng-verification.yml` starts the agent with its
credential in reach, on files that the pull request supplies. The host limits
which tools the agent may call. No rule of this Node and no step of the workflow
limits which addresses the session can reach. This was read in the workflow and
has not been tried. What the Codex adapter's own permissions leave open has not
been checked.

What limits it today:

- The agent job runs only for an author with write permission or more, or for a
  bot that the caller names and that works on a branch of the same repository.
- The caller's workflow file has to equal the one on the default branch, outside
  the preview exception.
- The checkout keeps no GitHub token, and the session gets none. The job that
  posts the verdict is a separate one.
- The agent's prompt is written by the host and holds no text of the pull request
  but the names of the changed files.

**Impact:** The agent credential is protected only as far as the agent follows no
instruction it finds in a changed file. An author with write permission can bring
in text that others wrote, such as an update of vendored files.

**Settlement condition:** The Review session reaches the model provider and no
other address, or it holds no credential that is of use outside the run, for each
supported agent. A check shows it in a real run, and a rule of this Node states
it.

## 9. No rule says how the verification host installs `spx`

**Evidence:** No spec, Decision Record or Test in this repository says from which
versions step `Install spx` of `.github/workflows/outcomeeng-verification.yml`
builds and runs `spx`. `README.md` says of the input `spx_commit` only that it
names the commit to build and install. On 2026-12-28, the step installed the
packed `spx` through `npm install`, which looks up every dependency again within
its version range. npm announced a release it could not deliver yet, and every
review stopped. https://github.com/outcomeeng/gh-actions/pull/152 repairs the
step, so that the lock file of `spx` alone names the versions.

**Impact:** The next edit of the step can bring the open versions back, and no
check of this repository notices. A review then runs code that nobody chose, or
stops when some package publishes a broken release.

**Settlement condition:** A rule of this Node, or of
`spx/32-agent-invocation.substrate`, says that `spx` runs with the versions its
lock file names and from a place outside the runner's temporary folder, and a
Verifier has audited that rule.
