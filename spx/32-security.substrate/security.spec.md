---
id: 01a2701f-5e3c-7498-8f8c-9f64c9ee9267
malleability: spec
---

# Security

SUPPLIES the product's trust boundary — full-SHA dependency pinning with Renovate-managed updates, least-privilege permissions with explicit per-job grants, collaborator-permission authorization, caller-workflow byte-match validation for caller-driven pull-request surfaces, no-interpolation secret handling, and sanitized agent-subprocess containment
SO THAT every reusable workflow and the surfaces built on it
CAN run only for authorized actors, against dependencies that cannot be redirected, with the narrowest permissions, and without leaking secrets

## Assertions

### Audit: authorization, permissions, and containment

- collaborator-permission-gate: ALWAYS: the `authorize` job resolves the actor's permission via `repos/{owner}/{repo}/collaborators/{actor}/permission` and the agent job runs only on `admin`, `maintain`, or `write`; other actors yield a skipped (not failed) job.
- caller-workflow-validate-gate: ALWAYS: a pull-request surface whose behavior is driven by caller-supplied inputs — including judgment-code `skill` and `ref` inputs — runs a `validate-workflow` job that compares the caller workflow at the pull-request head to the default branch and skips with a notice when they differ outside an explicit same-repo preview exception, so a same-repo pull request cannot redirect those inputs.
- least-privilege-permissions: ALWAYS: every workflow declares top-level `permissions: {}` with explicit per-job grants limited to the narrowest permissions each job requires — least privilege bounds the blast radius of a compromised step.
- no-run-interpolation: NEVER: a secret or user-controlled input reaches a `run:` body via `${{ }}` interpolation — values flow through `with:` inputs or job-level `env:` only.
- sanitized-subprocess-containment: ALWAYS: when a workflow invokes an isolated agent CLI directly in a child process rather than via a wrapper action, it launches that subprocess with a process-level cleared environment admitting only OS minimums, explicit non-secret input parameters, and the selected agent credential or job-scoped agent home — keeping ambient CI/runner variables (`GITHUB_*`, `RUNNER_*`), host-side output-routing or write-credential variables, and raw preparatory tokens absent — and checks out the workspace without persisted repository credentials (`persist-credentials: false`), with host-side write persistence running in a separate job.

### Audit: supply-chain pinning and evidence

- full-sha-uses-pinning: ALWAYS: every `uses:` reference is pinned by full-length commit SHA with a trailing `# tag` or `# branch` comment that Renovate advances.
- claude-action-renovate-cadence: ALWAYS: `anthropics/claude-code-action` is tracked by a dedicated Renovate rule with a weekday update cadence while remaining full-SHA pinned to concrete release tags, so trusted beta consumers on `outcomeeng/gh-actions@main` receive reviewed upstream fixes from this repository and production consumers receive them through pinned reusable-workflow update pull requests.
- skill-ref-sha-pinning: ALWAYS: a caller-supplied `skill` source `ref` input that selects judgment code running with agent credentials follows the same full-SHA pinning discipline: a production caller pins a full-length commit SHA, and a floating ref is admitted only for a trusted-boundary same-repo preview caller carrying the documented `# BETA TESTER:` exception marker.
- security-evidence-model: ALWAYS: security governance verification follows [`spx/21-self-test-harness.substrate/15-evidence-model.adr.md`](spx/21-self-test-harness.substrate/15-evidence-model.adr.md), combining `actionlint` and `shellcheck` workflow validation, the in-repo self-test harness, and audit assertions without YAML-string tests.
