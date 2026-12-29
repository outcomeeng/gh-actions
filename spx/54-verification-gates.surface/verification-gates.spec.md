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
- pre-agent-changed-file-scope: ALWAYS: each verification gate scopes its run by changed paths before the agent starts, so a change outside that gate's declared paths starts no agent for that gate.
- gates-evidence-model: ALWAYS: verification-gates validation follows [`spx/21-self-test-harness.substrate/15-evidence-model.adr.md`](spx/21-self-test-harness.substrate/15-evidence-model.adr.md), combining `actionlint` and `shellcheck` workflow validation, the in-repo self-test harness, and audit assertions without YAML-string tests.

### Audit: review gate and host defaults

- one-review-surface: ALWAYS: the review gate ships only as the verification host `outcomeeng-verification.yml`, and every caller of the review gate — its self-test caller and its caller template — calls the host; no reusable workflow, self-test caller, or caller template named `outcomeeng-review.yml` exists.
- review-verdict-posted: ALWAYS: for the review gate, `outcomeeng-verification.yml` posts the rendered verdict of the sealed Review run to the pull request as one comment through the separate persistence boundary of [`spx/54-verification-gates.surface/18-verification-host.adr.md`](spx/54-verification-gates.surface/18-verification-host.adr.md) even when the sealed verdict is `rejected` or stale.
- host-review-defaults: ALWAYS: `outcomeeng-verification.yml` defaults `skill` to `product-graph` and `skill_command` to `review run`, prompts the agent to run that skill command with `<base>..<head>`, resolves an empty `skill_path` to `claude/product-graph` for the Claude Code agent and `codex/product-graph` for the Codex agent only when `skill` is `product-graph`, refuses any other `skill` with an empty `skill_path` before the agent starts, and renders the review journal of the run token the review command prints.
- review-names-change: ALWAYS: when `skill` is `product-graph` and `skill_command` is `review run`, `outcomeeng-verification.yml` runs the step `Resolve review change` of [`spx/32-agent-invocation.substrate/agent-invocation.spec.md`](spx/32-agent-invocation.substrate/agent-invocation.spec.md) directly after the step that validates the inputs of the run, on the plugin directory that `skill_path` resolves to, and hands its option to the agent unchanged, behind the range in the command the agent is told to run. The Review query context file of `query-output-file-handoff` in [`spx/54-verification-gates.surface/18-verification-host.adr.md`](spx/54-verification-gates.surface/18-verification-host.adr.md) states the matching fact once, above the list of changed files, in exactly these words, alone on a line: `Change record of this Changeset: <owner>/<repo>#<N>` for `--change`, and `This Changeset has no Change record.` for `--no-change`. When the option is empty, the host adds no word about a Change to the command or to that file. No `env:` or `with:` value of the workflow holds the title or the body of the pull request, and the option and its fact are all that the host takes from the two into the prompt or that file.
- verification-model-and-cli-defaults: ALWAYS: `outcomeeng-verification.yml` pins its default coding-agent CLI versions via Renovate-tracked exact semver defaults at or above the floor (`>= 2.1.346` for `@anthropic-ai/claude-code` and `>= 0.177.4` for `@openai/codex`), and resolves an empty `model` input to an explicit verification model default per agent (`sonnet` for `claude-code` and `gpt-6.2-sol` for `codex`) rather than leaving the CLI unpinned, while honoring any non-empty caller `model` override.
