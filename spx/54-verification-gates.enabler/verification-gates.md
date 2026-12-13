# Verification Gates

PROVIDES the four verification gates as CI surfaces — validation, test, audit, and review — each running an AI coding agent over a pull request and reporting findings
SO THAT a repository's pull-request flow
CAN obtain agent-run verification across the four layers, gated and invoked through the shared substrate

## Assertions

### Compliance

- ALWAYS: each gate runs on `pull_request` events, is authorized via `spx/32-security.enabler`, and is invoked via `spx/32-agent-invocation.enabler` ([audit])
- ALWAYS: the realization of a verification gate is governed by [`spx/54-verification-gates.enabler/18-verification-host.adr.md`](spx/54-verification-gates.enabler/18-verification-host.adr.md) — verdict logic lives in the installed skill, not the gate workflow ([audit])
- ALWAYS: a changed-file filter scopes the run before the agent starts, so a change outside a gate's declared paths starts no agent for that gate ([audit])
- NEVER: a gate's changed-file filter decides from the push event's file list alone when the gate makes a security-relevant decision — it resolves the changed set through a checkout- or API-based source the PR head cannot forge, per [`spx/54-verification-gates.enabler/15-verification-host.pdr.md`](spx/54-verification-gates.enabler/15-verification-host.pdr.md) ([audit])

### Audit: review gate

- review-gate-output: ALWAYS: the review gate's output is the Review run the review command seals, approved or rejected, which the host persists and renders without a decision of its own, per `outcomeeng/plugins-src` `spx/61-verification.domain/41-review.capability` and `spx/61-verification.domain/15-verification-runs.adr.md`.
- review-cross-reference: NEVER: this product restates the review (governed in `outcomeeng/plugins-src` by `spx/61-verification.domain/41-review.capability`), its sealed verdict (`spx/61-verification.domain/15-verification-runs.adr.md`), or the merge gates (`spx/71-application.domain/15-merging.pdr.md`) — it cross-references them.
- one-review-surface: ALWAYS: the review gate ships only as the verification host `outcomeeng-verification.yml`, and every caller of the review gate — its self-test caller and its caller template — calls the host; no reusable workflow, self-test caller or caller template named `outcomeeng-review.yml` remains.
- review-verdict-posted: ALWAYS: the host posts the rendered verdict of the sealed Review run to the pull request as one comment with `gh pr comment`, from a job of its own that alone holds `pull-requests: write`; the agent's job holds no token that can write to the pull request.

### Audit: verification host defaults

- host-review-defaults: ALWAYS: `outcomeeng-verification.yml` defaults `skill` to `product-graph` and `skill_command` to `review run`, prompts the agent to run that skill command with `<base>..<head>`, resolves an empty `skill_path` to `claude/product-graph` for the Claude Code agent and `codex/product-graph` for the Codex agent only while `skill` is `product-graph`, refuses any other `skill` with an empty `skill_path` before the agent starts, and renders the review journal of the run token the review command prints.
