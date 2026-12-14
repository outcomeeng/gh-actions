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
- pre-agent-changed-file-scope: ALWAYS: each verification gate scopes its run by changed paths before the agent starts, skipping out-of-scope pull requests while excluding `SKILL.md` and `references/*.md` from markdown-only skips so skill documentation edits always run verification.
- ci-container-fallback-and-signed-manifest: ALWAYS: probe-executing verification gates invoke `plugin-build`'s hardened `--network none` CI container fallback driver under [`spx/32-security.substrate/security.spec.md`](spx/32-security.substrate/security.spec.md) and emit CI-signed `spx` `trial-manifest.json` (`driveMode: spx`) with cumulative `(repo, pr, head_sha)` attempt reporting under [`spx/54-verification-gates.surface/15-verification-host.pdr.md`](spx/54-verification-gates.surface/15-verification-host.pdr.md) and [`spx/54-verification-gates.surface/18-verification-host.adr.md`](spx/54-verification-gates.surface/18-verification-host.adr.md).
- repo-root-scripts-and-headroom-gates: ALWAYS: verification gates enforce repository-root `/scripts/` rejection under [`spx/32-security.substrate/security.spec.md`](spx/32-security.substrate/security.spec.md) and `is_error: true` plus runner-headroom fail-closed enforcement under [`spx/32-agent-invocation.substrate/agent-invocation.spec.md`](spx/32-agent-invocation.substrate/agent-invocation.spec.md).
- gates-evidence-model: ALWAYS: verification-gates validation follows [`spx/21-self-test-harness.substrate/15-evidence-model.adr.md`](spx/21-self-test-harness.substrate/15-evidence-model.adr.md), combining `actionlint` and `shellcheck` workflow validation, the in-repo self-test harness, and audit assertions without YAML-string tests.

### Audit: review gate and host defaults

- one-review-surface: ALWAYS: the review gate ships only as the verification host `outcomeeng-verification.yml`, and every caller of the review gate — its self-test caller and its caller template — calls the host; no reusable workflow, self-test caller, or caller template named `outcomeeng-review.yml` exists.
- review-verdict-posted: ALWAYS: for the review gate, `outcomeeng-verification.yml` posts the rendered verdict of the sealed Review run to the pull request as one comment through the separate persistence boundary of [`spx/54-verification-gates.surface/18-verification-host.adr.md`](spx/54-verification-gates.surface/18-verification-host.adr.md).
- host-review-defaults: ALWAYS: `outcomeeng-verification.yml` defaults `skill` to `product-graph` and `skill_command` to `review run`, prompts the agent to run that skill command with `<base>..<head>`, resolves an empty `skill_path` to `claude/product-graph` for the Claude Code agent and `codex/product-graph` for the Codex agent only when `skill` is `product-graph`, refuses any other `skill` with an empty `skill_path` before the agent starts, and renders the review journal of the run token the review command prints.
- verification-model-and-cli-defaults: ALWAYS: `outcomeeng-verification.yml` pins its default coding-agent CLI versions via Renovate-tracked exact semver defaults at or above the floor (`>= 2.1.346` for `@anthropic-ai/claude-code` and `>= 0.177.4` for `@openai/codex`), and resolves an empty `model` input to an explicit verification model default per agent (`sonnet` for `claude-code` and `gpt-6.2-sol` for `codex`) rather than leaving the CLI unpinned, while honoring any non-empty caller `model` override.
