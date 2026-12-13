---
id: 01a2701f-5e3b-7f3f-95d3-18a35027282f
kind: product
---

# Outcome Engineering GitHub Actions

## Why this product exists

Bringing an AI coding agent into a repository's CI — reviewing every pull
request, answering mentions, running the verification gates a team relies on —
takes workflow logic that is security-sensitive (token handling, supply-chain
pinning, authorization) and provider-specific. This product provides that
integration as reusable workflows a repository consumes by reference and pins
by commit SHA, so one hardened implementation serves every consuming
repository.

## Product hypothesis

WE BELIEVE THAT reusable, SHA-pinned GitHub Actions workflows that bring AI coding agents into a repository's CI
WILL let teams adopt and evolve agentic automation by pinning a reusable rather than authoring and maintaining workflow logic per repo
CONTRIBUTING TO lower CI-maintenance and security-regression cost and consistent agent automation across the organization

### Evidence of success

| Metric                          | Current           | Target                                  | Measurement approach                                            |
| ------------------------------- | ----------------- | --------------------------------------- | --------------------------------------------------------------- |
| Consumer repos on the reusables | existing installs | org-wide adoption                       | callers referencing `outcomeeng/gh-actions/.github/workflows/*` |
| Workflow logic per consumer     | duplicated inline | one pinned `uses:` stub plus a secret   | logic lines in each consumer's `.github/workflows/`             |
| Supply-chain pin currency       | manual            | Renovate-managed SHA pins, no bare refs | actionlint + Renovate status                                    |

## Scope

### What's included

- Agent-automation surfaces: mention-triggered assistance, automated PR review, and the verification gates (validation, test, audit, review)
- Coding-agent integration: agent selection (Claude Code first, then Codex and Gemini) as a configuration axis over one invocation shape, defaulting to Claude Code
- Provider and runtime integration: Anthropic (API, Bedrock, Vertex), OpenAI / cloud review, and further providers behind a common invocation shape
- Supply-chain security and least privilege: full-SHA pinning, Renovate-managed updates, top-level `permissions: {}` with explicit per-job grants, secrets that never cross a `run:` body
- Authorization and workflow-validation gating: collaborator-permission gate, caller-workflow byte-match validation
- Agent and plugin provisioning: authentication including subscription-backed Codex authentication, plugin and marketplace install, tool-boundary composition
- Consumer onboarding and configuration: copy-paste caller templates, repo-variable overrides, documentation
- Self-test harness: in-repo callers exercising the reusables against this repository
- Secret and credential provisioning tooling
- Review-findings tooling: extraction and classification of the review gate's findings from a pull request for maintainer assessment

### What's excluded

| Excluded                                                               | Rationale                                                                                                                                                                                                                                                                                                                     |
| ---------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Upstream agent actions and CLIs (e.g. `anthropics/claude-code-action`) | Consumed as pinned dependencies, not built here                                                                                                                                                                                                                                                                               |
| Agent skill, prompt, review taxonomy, and review verdict logic         | Governed in `outcomeeng/plugins-src` by `spx/61-verification.domain/41-review.capability` (review), `spx/61-verification.domain/15-verification-runs.adr.md` (sealed verdicts), and `spx/71-application.domain/15-merging.pdr.md` (merge gates); cross-referenced, never restated |
| The AI models                                                          | Provided by the agent vendors                                                                                                                                                                                                                                                                                                 |
| Non-GitHub CI platforms                                                | The product targets GitHub Actions                                                                                                                                                                                                                                                                                            |
