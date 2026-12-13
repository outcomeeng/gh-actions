---
id: 01a2701f-5e3f-79fb-a3c5-21e32e141876
malleability: spec
---

# Verification Gates

EXPOSES the four verification gates as pull-request CI surfaces — validation, test, audit, and review — each running an AI coding agent over a pull request through the verification host and reporting structured results
TO consuming repository pull-request workflows
SO THAT a repository's pull-request flow
CAN obtain agent-run verification across the four layers, gated and invoked through the shared substrates

## Assertions

### Audit: gate execution and host governance

- gate-authorization-and-invocation: ALWAYS: each gate runs on `pull_request` events, is authorized via [`spx/32-security.substrate/security.spec.md`](spx/32-security.substrate/security.spec.md), and is invoked via [`spx/32-agent-invocation.substrate/agent-invocation.spec.md`](spx/32-agent-invocation.substrate/agent-invocation.spec.md).
- verification-host-contract: ALWAYS: the consumer contract and runtime realization of a verification gate conform to [`spx/54-verification-gates.surface/15-verification-host.pdr.md`](spx/54-verification-gates.surface/15-verification-host.pdr.md) and [`spx/54-verification-gates.surface/18-verification-host.adr.md`](spx/54-verification-gates.surface/18-verification-host.adr.md) — verdict logic lives in the installed skill, not the gate workflow.
- pre-agent-changed-file-scope: ALWAYS: a changed-file filter scopes the run before the agent starts, so a change outside a gate's declared paths starts no agent for that gate.
- unforgeable-changed-file-source: NEVER: a gate's changed-file filter decides from the push event's file list alone when the gate makes a security-relevant decision — it resolves the changed set through a checkout- or API-based source the pull-request head cannot forge, per [`spx/54-verification-gates.surface/15-verification-host.pdr.md`](spx/54-verification-gates.surface/15-verification-host.pdr.md).
- gates-evidence-model: ALWAYS: verification-gates validation follows [`spx/21-self-test-harness.substrate/15-evidence-model.adr.md`](spx/21-self-test-harness.substrate/15-evidence-model.adr.md), combining `actionlint` and `shellcheck` workflow validation, the in-repo self-test harness, and audit assertions without YAML-string tests.

### Audit: review gate and host defaults

- review-gate-output: ALWAYS: the review gate's output is the Review run the review command seals, approved or rejected, which the host persists and renders without a decision of its own, per `outcomeeng/plugins-src` `spx/61-verification.domain/41-review.capability` and `spx/61-verification.domain/15-verification-runs.adr.md`.
- review-cross-reference: NEVER: this product restates the review (governed in `outcomeeng/plugins-src` by `spx/61-verification.domain/41-review.capability`), its sealed verdict (`spx/61-verification.domain/15-verification-runs.adr.md`), or the merge gates (`spx/71-application.domain/15-merging.pdr.md`) — it cross-references them.
- one-review-surface: ALWAYS: the review gate ships only as the verification host `outcomeeng-verification.yml`, and every caller of the review gate — its self-test caller and its caller template — calls the host; no reusable workflow, self-test caller, or caller template named `outcomeeng-review.yml` exists.
- review-verdict-posted: ALWAYS: the host posts the rendered verdict of the sealed Review run to the pull request as one comment with `gh pr comment`, from a job of its own that alone holds `pull-requests: write`; the agent's job holds no token that can write to the pull request.
- host-review-defaults: ALWAYS: `outcomeeng-verification.yml` defaults `skill` to `product-graph` and `skill_command` to `review run`, prompts the agent to run that skill command with `<base>..<head>`, resolves an empty `skill_path` to `claude/product-graph` for the Claude Code agent and `codex/product-graph` for the Codex agent only when `skill` is `product-graph`, refuses any other `skill` with an empty `skill_path` before the agent starts, and renders the review journal of the run token the review command prints.
- host-tools-and-query-handoff: ALWAYS: `outcomeeng-verification.yml` includes `Edit` in Claude Code `--tools` matching `Edit(/$RUNNER_TEMP/**)` in `--allowedTools`, and stages neutral pull-request Review query context to a scratch file under `$RUNNER_TEMP` passed via `--query-output-file` when invoking `/product-graph review run`.
