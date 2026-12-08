# Security

PROVIDES the product's trust boundary — full-SHA pinning with Renovate-managed updates, least-privilege `permissions: {}` with explicit per-job grants, the collaborator-permission authorization gate, caller-workflow byte-match validation for caller-driven pull-request surfaces, the no-secrets-in-`run:` discipline, and verdict-skill environment containment on the verification host
SO THAT every reusable workflow and the surfaces built on it
CAN run only for authorized actors, against dependencies that cannot be redirected, with the narrowest permissions, and without leaking secrets

## Assertions

### Compliance

- ALWAYS: a surface whose behavior is driven by caller-supplied inputs — the review surface, and the verification host of [`spx/18-verification-host.adr.md`](spx/18-verification-host.adr.md) whose `skill`/`ref` inputs select the judgment code — runs a `validate-workflow` job that compares the caller workflow at the PR head to the default branch and skips with a notice when they differ, so a same-repo PR cannot redirect those inputs ([audit])
- ALWAYS: every `uses:` reference is pinned by full-length commit SHA with a trailing `# tag` or `# branch` comment that Renovate advances ([audit])
- ALWAYS: `anthropics/claude-code-action` is tracked by a dedicated Renovate rule with a weekday update cadence while remaining full-SHA pinned to concrete release tags, so trusted beta consumers on `outcomeeng/gh-actions@main` receive reviewed upstream fixes from this repository and production consumers receive them through pinned reusable-workflow update PRs ([audit])
- ALWAYS: the verification host's `skill` source `ref` — a `with:` input that selects the judgment code running with agent credentials — falls under the same full-SHA pinning discipline per [`spx/18-verification-host.adr.md`](spx/18-verification-host.adr.md): a production caller SHA-pins it, and a floating ref is admitted only for a trusted-boundary preview caller carrying the documented exception marker ([audit])
- NEVER: a secret or user-controlled input reaches a `run:` body via `${{ }}` interpolation — values flow through `with:` inputs or job-level `env:` only ([audit])
- ALWAYS: a verification-host surface launches its verdict agent and skill with the sanitized environment required by [`spx/18-verification-host.adr.md`](spx/18-verification-host.adr.md), so their environment and credentials match a local run ([audit])

### Audit: authorization

- collaborator-permission-gate: ALWAYS: every agent-invoking workflow's `authorize` job resolves the actor's permission via `repos/{owner}/{repo}/collaborators/{actor}/permission` and admits `admin`, `maintain`, or `write`, yielding a skipped (not failed) agent job for unauthorized actors, except where `product-tree-review.yml` additionally admits caller-named trusted bots under `authorize-trusted-bots`.

### Test.Compliance: authorization

- [authorize-trusted-bots](tests/test_authorize_trusted_bots.compliance.l1.py): ALWAYS: the `authorize` job of `product-tree-review.yml` runs a dedicated `Check trusted bot author` step ahead of `Check PR author permission` that admits a same-repository pull request (`head.repo.full_name == github.repository`) whose event login (`github.event.pull_request.user.login`) exactly matches a whitespace- or comma-separated entry in the caller-configured `trusted_bots` input (default empty, literal match with no glob or character-class expansion), leaves fork pull requests from bot authors, unnamed bots, and non-write actors skipped without failing, keeps `Check PR author permission` failing on non-404 collaborator API errors and agreeing across every workflow file that carries it, and keeps admitting `admin`, `maintain`, and `write` collaborators.
