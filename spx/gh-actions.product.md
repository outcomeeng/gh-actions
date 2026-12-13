---
id: 01a26cf3-7220-7f99-a603-0bd7cf5b2f9f
kind: product
---

# Outcome Engineering GitHub Actions

Reusable, SHA-pinned GitHub Actions workflows, caller templates, and supporting `gh_actions` tooling that bring AI coding agents into a repository's CI for mention-triggered assistance, verification gates, and review-findings extraction.

## Product boundaries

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
| Agent skill, prompt, review taxonomy, and review verdict logic         | Governed in `outcomeeng/plugins-src` by `spx/61-verification.domain/41-review.capability` (review), `spx/61-verification.domain/15-verification-runs.adr.md` (sealed verdicts), and `spx/71-application.domain/15-merging.pdr.md` (merge gates); cross-referenced, never restated                                             |
| The AI models                                                          | Provided by the agent vendors                                                                                                                                                                                                                                                                                                 |
| Non-GitHub CI platforms                                                | The product targets GitHub Actions                                                                                                                                                                                                                                                                                            |
