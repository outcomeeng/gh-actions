# ISSUES — verification-gates

## 1. `SPX_VERDICT_*` sink contract is not canonically declared across both repos

[`spx/18-verification-host.adr.md`](spx/18-verification-host.adr.md) declares the host's side of the `SPX_VERDICT_*`
sink contract — the variable names and the write credential. The same names are
read by the `spx` CLI (`outcomeeng/spx`), whose hosted-pull-request verdict-delivery
command — the command that posts a rendered verdict back to the pull request — does
not yet exist, so no single canonical declaration spans both repos. The `spx` CLI
runs hermetic-local today: it renders verdict projections but reserves remote
pull-request mutation to a separate, not-yet-built command.

Resolve when the `spx` CLI gains that hosted-PR verdict-delivery command: declare the
`SPX_VERDICT_*` contract canonically in that command's spec node in `outcomeeng/spx`,
then cite that path from [`spx/18-verification-host.adr.md`](spx/18-verification-host.adr.md) so the host and the CLI
cannot drift on the names. This entry tracks that gap; it is not itself the contract.

## 2. The pinned `spx` release predates the review command's `--verifier` option

`.github/workflows/outcomeeng-verification.yml` installs `@outcomeeng/spx` 0.9.0.
The product-graph plugin's bundled review script opens its run with
`spx verification run start --verifier`, and 0.9.0's `start` declares no such
option, so the script seals no run on that pair. The gate's check then fails and no
verdict reaches the pull request.

Resolve when an `spx` release that takes `--verifier` is published: advance the
`spx_version` default in the host and the fallback in
`examples/caller-workflows/outcomeeng-verification.yml`.

## 3. The invoking action reports success for an agent run that errored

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
(`spx/gh-actions.product.md`, excluded scope), so the root cause is not fixable
here. Each agent-invoking workflow instead resolves its own outcome from the
run's execution record, per the product-level assertions on outcome resolution.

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
[`spx/18-verification-host.adr.md`](spx/18-verification-host.adr.md) supersedes these action-based surfaces —
that host invokes the agent CLI directly and resolves its outcome from the
sealed review run, so it never inherits this defect.
