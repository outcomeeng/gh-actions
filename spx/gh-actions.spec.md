---
id: 01a2701f-5e3b-7f3f-95d3-18a35027282f
kind: product
---

# Outcome Engineering GitHub Actions

Outcome Engineering GitHub Actions provides security-hardened, SHA-pinned
reusable GitHub Actions workflows and supporting maintainer tooling for
consuming repositories and teams integrating AI coding agents into CI, so
repositories consume one provider-configurable implementation by commit SHA
instead of maintaining workflow logic per repository.

## Product boundaries

**Exposes:** SHA-pinned reusable GitHub Actions workflows for consuming
repositories, alongside caller onboarding templates, configuration
documentation, and maintainer CLI utilities.

**Consumes:** GitHub Actions runtime and GitHub repository APIs, pinned
upstream coding-agent actions and CLIs (`anthropics/claude-code-action`, Claude
Code CLI, Codex CLI), external AI model providers and cloud runtimes, the `spx`
CLI (`outcomeeng/spx`), and marketplace agent skills and plugins
(`outcomeeng/plugins` / `outcomeeng/plugins-src`).

**Excludes:**

| Excluded                                                               | Rationale                                                                                                                                                                                                                                                                                                                     |
| ---------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Upstream agent actions and CLIs (e.g. `anthropics/claude-code-action`) | Consumed as pinned dependencies, not built here                                                                                                                                                                                                                                                                               |
| Agent skill, prompt, review taxonomy, and review verdict logic         | Governed in `outcomeeng/plugins-src` by `spx/61-verification.domain/41-review.capability` (review), `spx/61-verification.domain/15-verification-runs.adr.md` (sealed verdicts), and `spx/71-application.domain/15-merging.pdr.md` (merge gates); cross-referenced, never restated |
| The AI models                                                          | Provided by the agent vendors                                                                                                                                                                                                                                                                                                 |
| Non-GitHub CI platforms                                                | The product targets GitHub Actions                                                                                                                                                                                                                                                                                            |
