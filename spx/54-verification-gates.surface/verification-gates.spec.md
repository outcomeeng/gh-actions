---
id: 01a26d1d-12ad-7a76-9725-444b83bfad0c
malleability: spec
---

# Verification Gates

EXPOSES the four agentic verification gates — validation, test, audit, and review — as reusable pull-request workflows backed by [`spx/21-self-test-harness.substrate/15-evidence-model.adr.md`](spx/21-self-test-harness.substrate/15-evidence-model.adr.md), `spx/32-security.substrate`, and `spx/32-agent-invocation.substrate`
TO consuming repositories' pull-request pipelines
SO THAT a repository's pull-request flow
CAN obtain agent-run verification across the four layers, gated and invoked through the shared substrate

## Assertions

### Audit: gate invocation

- gate-pull-request-substrate: ALWAYS: each gate runs on `pull_request` events, is authorized via `spx/32-security.substrate`, and is invoked via `spx/32-agent-invocation.substrate`.
- gate-verification-host-realization: ALWAYS: the realization of a verification gate is governed by [`spx/54-verification-gates.surface/18-verification-host.adr.md`](spx/54-verification-gates.surface/18-verification-host.adr.md) — verdict logic lives in the installed skill, not the gate workflow.
- changed-file-scope-filter: ALWAYS: a changed-file filter scopes the run before the agent starts, so a change outside a gate's declared paths starts no agent for that gate.
- unforgeable-security-filter: NEVER: a gate's changed-file filter decides from the push event's file list alone when the gate makes a security-relevant decision — it resolves the changed set through an unforgeable source per [`spx/54-verification-gates.surface/15-verification-host.pdr.md`](spx/54-verification-gates.surface/15-verification-host.pdr.md).

### Audit: review gate

- review-gate-output: ALWAYS: the review gate's output is the Review run the review command seals, approved or rejected, which the host persists and renders without a decision of its own, per `outcomeeng/plugins-src` `spx/61-verification.domain/41-review.capability` and `spx/61-verification.domain/15-verification-runs.adr.md`.
- review-cross-reference: NEVER: this product restates the review (governed in `outcomeeng/plugins-src` by `spx/61-verification.domain/41-review.capability`), its sealed verdict (`spx/61-verification.domain/15-verification-runs.adr.md`), or the merge gates (`spx/71-application.domain/15-merging.pdr.md`) — it cross-references them.
- one-review-surface: ALWAYS: the review gate ships only as the verification host `outcomeeng-verification.yml`, and every caller of the review gate — its self-test caller and its caller template — calls the host; no reusable workflow, self-test caller or caller template named `outcomeeng-review.yml` remains.
- review-verdict-posted: ALWAYS: the host posts the rendered verdict of the sealed Review run to the pull request as one comment with `gh pr comment`, from a job of its own that alone holds `pull-requests: write`; the agent's job holds no token that can write to the pull request.

### Audit: verification host defaults

- host-review-defaults: ALWAYS: `outcomeeng-verification.yml` defaults `skill` to `product-graph` and `skill_command` to `review run`, prompts the agent to run that skill command with `<base>..<head>`, resolves an empty `skill_path` to `claude/product-graph` for the Claude Code agent and `codex/product-graph` for the Codex agent only while `skill` is `product-graph`, refuses any other `skill` with an empty `skill_path` before the agent starts, and renders the review journal of the run token the review command prints.
