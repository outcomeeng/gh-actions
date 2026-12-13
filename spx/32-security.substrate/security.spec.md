---
id: 01a26d1d-12a7-7fe7-afc2-c9c232b912d5
malleability: spec
---

# Security

SUPPLIES full-SHA pinning with Renovate-managed updates, least-privilege `permissions: {}` with explicit per-job grants, the collaborator-permission authorization gate, caller-workflow byte-match validation for caller-driven pull-request surfaces, the no-secrets-in-`run:` discipline, and sanitized verification-host launch boundaries, verified per [`spx/21-self-test-harness.substrate/15-evidence-model.adr.md`](spx/21-self-test-harness.substrate/15-evidence-model.adr.md)
TO all `gh-actions` workflow surfaces
SO THAT every reusable workflow and the surfaces built on it
CAN run only for authorized actors, against dependencies that cannot be redirected, with minimal token permissions, and without leaking secrets

## Assertions

### Audit: trust boundary

- collaborator-permission-gate: ALWAYS: the `authorize` job resolves the actor's permission via `repos/{owner}/{repo}/collaborators/{actor}/permission` and the agent job runs only on `admin`, `maintain`, or `write`; other actors yield a skipped (not failed) job.
- caller-workflow-byte-match: ALWAYS: a surface whose behavior is driven by caller-supplied inputs — including the verification host whose `skill`/`ref` inputs select judgment code — runs a `validate-workflow` job that compares the caller workflow at the PR head to the default branch and skips with a notice when they differ, except when a same-repo trusted preview caller explicitly enables `allow_branch_preview: true` under the `# BETA TESTER:` preview lane.
- full-sha-pinning: ALWAYS: every `uses:` reference is pinned by full-length commit SHA with a trailing `# tag` or `# branch` comment that Renovate advances, apart from local `./` self-test callers and marked `# BETA TESTER:` preview lanes.
- top-level-empty-permissions: ALWAYS: every workflow declares top-level `permissions: {}` and grants each job only the narrowest permissions that job requires.
- claude-code-action-renovate-pin: ALWAYS: `anthropics/claude-code-action` is tracked by a dedicated Renovate rule with a weekday update cadence while remaining full-SHA pinned to concrete release tags.
- skill-ref-sha-pin: ALWAYS: the verification host's `skill` source `ref` falls under the same full-SHA pinning discipline: a production caller SHA-pins it, and a floating ref is admitted only for a trusted-boundary preview caller carrying the documented `# BETA TESTER:` exception marker.
- no-secrets-in-run-body: NEVER: a secret or user-controlled input reaches a `run:` body via `${{ }}` interpolation — values flow through `with:` inputs or job-level `env:` only.
- sanitized-verification-environment: ALWAYS: a verification-host surface launches its verdict agent and skill with a process-level sanitized environment so their environment and credentials match a local run.
